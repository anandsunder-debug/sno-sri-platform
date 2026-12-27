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
