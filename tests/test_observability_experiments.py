import os
import numpy as np
import pytest
from fastapi.testclient import TestClient
from sno_sri.api import app
from sno_sri.prometheus import parse_exposition, discover_targets, discover_metric_names
from sno_sri.experiments import run_matched_budget_experiment

def test_prometheus_parser_reads_samples_and_labels():
    data='# HELP up target health\nup{job="api",instance="a:9000"} 1\nup{job="worker"} 0\n'
    rows=parse_exposition(data)
    assert len(rows)==2
    assert rows[0]["labels"]["job"]=="api"
    assert rows[0]["value"]==1.0

def test_prometheus_parser_rejects_nonfinite():
    with pytest.raises(ValueError):
        parse_exposition('metric_name NaN\n')

def test_matched_budget_experiment_has_three_arms_and_equal_budget():
    W=[[0,1,0,0],[1,0,1,0],[0,1,0,1],[0,0,1,0]]
    result=run_matched_budget_experiment(W,visible_nodes=[0,1,2],budget=.25,repetitions=5,seed=21)
    assert set(result["summary"])=={"no_spend","targeted_equal_budget","random_equal_budget"}
    assert result["summary"]["targeted_equal_budget"]["n"]==5
    assert result["summary"]["random_equal_budget"]["n"]==5
    assert all(row["budget"] in (0.0,.25) for row in result["rows"])
    assert result["authority"]=="VIEW_ONLY"

def test_matched_budget_reproducible_for_same_seed():
    W=[[0,1,0],[1,0,1],[0,1,0]]
    a=run_matched_budget_experiment(W,visible_nodes=[0,1],repetitions=4,seed=3)
    b=run_matched_budget_experiment(W,visible_nodes=[0,1],repetitions=4,seed=3)
    assert [r["edge"] for r in a["rows"]]==[r["edge"] for r in b["rows"]]

def test_live_prometheus_telemetry_api():
    if not os.getenv("PROMETHEUS_URL"):
        pytest.skip("PROMETHEUS_URL is not configured")
    with TestClient(app) as client:
        response=client.get("/v1/telemetry/prometheus")
    assert response.status_code==200, response.text
    payload=response.json()
    assert payload["source"]=="prometheus_http_api"
    assert payload["query"]=="up"
    assert isinstance(payload["sample_count"],int)
    assert payload["sample_count"]==len(payload["samples"])
    assert payload["authority"]=="VIEW_ONLY"

def test_live_prometheus_custom_metric_query():
    if not os.getenv("PROMETHEUS_URL"):
        pytest.skip("PROMETHEUS_URL is not configured")
    with TestClient(app) as client:
        response=client.post("/v1/telemetry/prometheus/query",json={"queries":["up","prometheus_tsdb_head_samples_appended_total"]})
    assert response.status_code==200, response.text
    payload=response.json()
    assert len(payload["results"])==2
    assert payload["results"][0]["query"]=="up"
    assert payload["authority"]=="VIEW_ONLY"
    assert "NOT_INFERRED" in payload["sri_mapping"]

def test_sri_load_requires_explicit_vectors():
    with TestClient(app) as client:
        response=client.post("/v1/sri-load/analyze",json={"coupling":[[0,0],[0,0]],"local_overload":[0,0]})
    assert response.status_code==422

def test_prometheus_target_discovery_is_bounded_and_sanitized(monkeypatch):
    import sno_sri.prometheus as prom
    monkeypatch.setattr(prom, "_get_json", lambda *a, **k: {
        "activeTargets": [{
            "scrapePool": "tomcat", "scrapeUrl": "http://10.0.0.4:9404/metrics",
            "labels": {"job": "tomcat", "instance": "tomcat-1"},
            "discoveredLabels": {"__address__": "10.0.0.4:9404"},
            "health": "up", "lastScrape": "2026-12-27T10:00:00Z", "lastError": ""
        }],
        "droppedTargets": []
    })
    result = discover_targets("http://prometheus:9090")
    assert result["active_count"] == 1
    assert result["health_counts"] == {"up": 1}
    assert result["targets"][0]["scrape_pool"] == "tomcat"
    assert "scrape_url" not in result["targets"][0]
    assert result["authority"] == "VIEW_ONLY"

def test_prometheus_metric_name_discovery(monkeypatch):
    import sno_sri.prometheus as prom
    monkeypatch.setattr(prom, "_get_json", lambda *a, **k: {
        "values": ["http_requests_total", "up"]
    })
    result = discover_metric_names("http://prometheus:9090")
    assert result["metric_names"] == ["http_requests_total", "up"]
    assert result["metric_count"] == 2
    assert result["authority"] == "VIEW_ONLY"

def test_prometheus_discovery_endpoints(monkeypatch):
    import sno_sri.api as api
    monkeypatch.setenv("PROMETHEUS_URL", "http://prometheus:9090")
    monkeypatch.setattr(api, "discover_targets", lambda url: {
        "active_count": 2, "dropped_count": 0, "authority": "VIEW_ONLY"
    })
    monkeypatch.setattr(api, "discover_metric_names", lambda url: {
        "metric_count": 3, "metric_names": ["up"], "authority": "VIEW_ONLY"
    })
    with TestClient(app) as client:
        targets = client.get("/v1/telemetry/prometheus/targets")
        metrics = client.get("/v1/telemetry/prometheus/metrics")
    assert targets.status_code == 200
    assert targets.json()["active_count"] == 2
    assert metrics.status_code == 200
    assert metrics.json()["metric_count"] == 3

def test_topology_snapshot_is_versioned_provenance_carrying_and_deterministic():
    payload = {
        "service_ids": ["api", "orders", "db"],
        "edges": [
            {"caller": "api", "callee": "orders", "capacity": 0.8},
            {"caller": "orders", "callee": "db", "capacity": 0.6},
        ],
        "source": "architecture-review",
        "provenance": {"review_id": "ARCH-42", "reviewer": "platform-team"},
        "schema_version": "1.0.0",
        "observed_at": "2026-12-27T10:00:00Z",
    }
    with TestClient(app) as client:
        a = client.post("/v1/topology/snapshots", json=payload)
        b = client.post("/v1/topology/snapshots", json=payload)
    assert a.status_code == 200, a.text
    assert b.status_code == 200, b.text
    result = a.json()
    assert result["snapshot_sha256"] == b.json()["snapshot_sha256"]
    assert result["schema"] == "sno-sri.topology-snapshot"
    assert result["schema_version"] == "1.0.0"
    assert result["direction"] == "caller_to_callee"
    assert result["symmetrized"] is False
    assert result["dependency_validation"] == "EXPLICITLY_SUPPLIED_NOT_INFERRED"
    assert result["coupling"] == [[0.0, 0.8, 0.0], [0.0, 0.0, 0.6], [0.0, 0.0, 0.0]]
    assert len(result["snapshot_sha256"]) == 64
    assert result["authority"] == "VIEW_ONLY"


def test_topology_snapshot_rejects_duplicate_or_undeclared_edges():
    base = {"service_ids": ["api", "db"], "source": "review",
            "provenance": {"ticket": "T-1"}}
    with TestClient(app) as client:
        duplicate = client.post("/v1/topology/snapshots", json={
            **base, "edges": [
                {"caller": "api", "callee": "db", "capacity": 1},
                {"caller": "api", "callee": "db", "capacity": 2}]})
        unknown = client.post("/v1/topology/snapshots", json={
            **base, "edges": [{"caller": "api", "callee": "cache", "capacity": 1}]})
    assert duplicate.status_code == 422
    assert unknown.status_code == 422


def test_topology_snapshot_requires_provenance():
    with TestClient(app) as client:
        response = client.post("/v1/topology/snapshots", json={
            "service_ids": ["api", "db"],
            "edges": [{"caller": "api", "callee": "db", "capacity": 1}],
            "source": "manual-review", "provenance": {}})
    assert response.status_code == 422


def _complete_e3_package():
    digest = "a" * 64
    return {
        "benchmark_spec_sha256": digest, "dataset_sha256": digest,
        "workload_sha256": digest, "candidate_results_sha256": digest,
        "baseline_results_sha256": digest, "environment_sha256": digest,
        "metrics": ["full_energy_reduction", "coverage"],
        "benchmark_families": ["path", "cycle", "grid"],
        "repetitions": 30, "held_out_evaluation": True,
    }


def test_e3_gate_reports_complete_package_but_does_not_award_stage():
    with TestClient(app) as client:
        response = client.post("/v1/evidence/gate", json={
            "stage": "E3", "package": _complete_e3_package()})
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["package_complete"] is True
    assert result["stage_awarded"] is False
    assert result["external_review_required"] is True


def test_e3_gate_fails_closed_for_missing_and_invalid_benchmark_fields():
    package = _complete_e3_package()
    package["benchmark_families"] = ["path"]
    package["repetitions"] = 5
    package["dataset_sha256"] = "not-a-hash"
    with TestClient(app) as client:
        response = client.post("/v1/evidence/gate", json={
            "stage": "E3", "package": package})
    result = response.json()
    assert response.status_code == 200
    assert result["package_complete"] is False
    assert {"benchmark_families", "repetitions", "dataset_sha256"}.issubset(
        set(result["invalid_fields"]))


def test_e4_gate_rejects_same_original_and_independent_implementer():
    package = _complete_e3_package()
    digest = "b" * 64
    package.update({
        "independent_implementer": "Researcher A",
        "original_implementer": "researcher a",
        "independent_code_sha256": digest,
        "independent_dataset_sha256": digest,
        "independent_report_sha256": digest,
        "same_hypothesis": True,
        "independently_collected_data": True,
    })
    with TestClient(app) as client:
        response = client.post("/v1/evidence/gate", json={
            "stage": "E4", "package": package})
    assert response.status_code == 200
    assert "independent_implementer" in response.json()["invalid_fields"]
    assert response.json()["stage_awarded"] is False


def test_e5_gate_rejects_production_scope_and_actuation():
    package = _complete_e3_package()
    digest = "c" * 64
    package.update({
        "independent_implementer": "Independent Lab",
        "original_implementer": "Original Team",
        "independent_code_sha256": digest,
        "independent_dataset_sha256": digest,
        "independent_report_sha256": digest,
        "same_hypothesis": True,
        "independently_collected_data": True,
        "preregistration_sha256": digest,
        "randomized_assignment": True,
        "treatment_control_defined": True,
        "primary_outcome_predefined": True,
        "manipulation_check": True,
        "negative_controls": True,
        "falsification_tests": True,
        "causal_estimand": "difference in mean outcome under assigned treatment",
        "confounding_strategy": "randomization plus predeclared sensitivity analysis",
        "evaluation_scope": "production",
        "production_actuation": True,
    })
    with TestClient(app) as client:
        response = client.post("/v1/evidence/gate", json={
            "stage": "E5", "package": package})
    assert response.status_code == 200
    result = response.json()
    assert result["package_complete"] is False
    assert "evaluation_scope" in result["invalid_fields"]
    assert "production_actuation" in result["invalid_fields"]
    assert result["stage_awarded"] is False


def test_e3_benchmark_runs_three_families_with_paired_equal_budget_controls():
    from sno_sri.benchmark import run_e3_benchmark
    result = run_e3_benchmark(repetitions=30, seed=44, bootstrap_draws=500)
    assert result["protocol"]["families"] == ["path", "cycle", "grid"]
    assert len(result["rows"]) == 90
    assert set(result["family_summaries"]) == {"path", "cycle", "grid"}
    for row in result["rows"]:
        arms = row["arms"]
        assert arms["no_spend"]["budget"] == 0.0
        assert arms["targeted_equal_budget"]["budget"] == 0.25
        assert arms["random_equal_budget"]["budget"] == 0.25
        assert arms["no_spend"]["full_energy_reduction"] == pytest.approx(0.0)
    assert result["status"] == "BENCHMARK_EXECUTED_PENDING_REVIEW"
    assert result["authority"] == "VIEW_ONLY"


def test_e3_benchmark_is_reproducible_for_fixed_seed():
    from sno_sri.benchmark import run_e3_benchmark
    a = run_e3_benchmark(repetitions=30, seed=91, bootstrap_draws=500)
    b = run_e3_benchmark(repetitions=30, seed=91, bootstrap_draws=500)
    assert a["protocol_sha256"] == b["protocol_sha256"]
    assert a["dataset_sha256"] == b["dataset_sha256"]
    assert a["results_sha256"] == b["results_sha256"]


def test_e3_benchmark_rejects_underpowered_repetition_floor():
    from sno_sri.benchmark import run_e3_benchmark
    from sno_sri.errors import ContractError
    with pytest.raises(ContractError):
        run_e3_benchmark(repetitions=29)


def test_e3_benchmark_api_returns_report_and_rejects_small_repetition_count():
    with TestClient(app) as client:
        ok = client.post("/v1/benchmarks/e3/run", json={
            "repetitions": 30, "seed": 17, "bootstrap_draws": 500})
        bad = client.post("/v1/benchmarks/e3/run", json={"repetitions": 5})
    assert ok.status_code == 200, ok.text
    assert ok.json()["status"] == "BENCHMARK_EXECUTED_PENDING_REVIEW"
    assert len(ok.json()["rows"]) == 90
    assert bad.status_code == 422
