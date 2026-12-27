import numpy as np

from sno_sri.phase_a_diagnostics import build_decision_traces
from sno_sri.benchmark import run_e3_benchmark
from sno_sri.reproducibility import normalized_sha256
from sno_sri.phase_a_diagnostics import BASELINE


def test_phase_a_traces_reconstruct_frozen_benchmark_decisions():
    report = run_e3_benchmark(repetitions=30, seed=20261227)
    traces = build_decision_traces(report)
    assert len(traces) == 90
    assert [r["family"] for r in traces].count("path") == 30
    assert [r["family"] for r in traces].count("cycle") == 30
    assert [r["family"] for r in traces].count("grid") == 30
    for row in traces:
        assert row["targeted_selected_edge"] in row["eligible_edges"]
        assert row["random_selected_edge"] in row["eligible_edges"]
        assert row["intervention_budget_each"] == 0.25
        assert np.isfinite(row["targeted_selection_score"])
        assert np.isfinite(row["paired_target_minus_random"])


def test_phase_a_reconstruction_is_deterministic():
    report = run_e3_benchmark(repetitions=30, seed=20261227)
    first = build_decision_traces(report)
    second = build_decision_traces(report)
    assert first == second



def test_normalized_hashes_match_archived_run53_baseline():
    report = run_e3_benchmark(repetitions=30, seed=20261227)
    dataset_payload = [
        {"family": row["family"], "replicate": row["replicate"],
         "visible_nodes": row["visible_nodes"], "arms": row["arms"]}
        for row in report["rows"]
    ]
    assert report["protocol_sha256"] == BASELINE["protocol_sha256"]
    assert normalized_sha256(
        dataset_payload, BASELINE["normalization_decimals"]
    ) == BASELINE["normalized_dataset_sha256"]
    assert normalized_sha256(
        report["rows"], BASELINE["normalization_decimals"]
    ) == BASELINE["normalized_results_sha256"]
