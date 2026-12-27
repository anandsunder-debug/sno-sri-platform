import numpy as np
import pytest

from sno_sri.e3_1 import choose_adaptive_action, run_e3_1_benchmark, _features


def test_abstains_when_lower_bound_is_not_positive():
    result = choose_adaptive_action([0.02, 0.01], [0.02, 0.03], 0.05)
    assert result["strategy"] == "abstain"
    assert result["index"] is None


def test_selects_only_candidate_with_positive_conservative_bound():
    result = choose_adaptive_action([0.20, 0.08], [0.01, 0.01], 0.02)
    assert result["strategy"] == "targeted"
    assert result["index"] == 0
    assert result["lower_bound"] > 0


def test_invalid_prediction_fails_closed():
    result = choose_adaptive_action([float("nan")], [0.1], 0.01)
    assert result["strategy"] == "abstain"


def test_e3_1_small_reproducible_smoke():
    a = run_e3_1_benchmark(train_repetitions=30, test_repetitions=30, seed=20261228)
    b = run_e3_1_benchmark(train_repetitions=30, test_repetitions=30, seed=20261228)
    assert a["protocol_sha256"] == b["protocol_sha256"]
    assert a["results_sha256"] == b["results_sha256"]
    assert sum(v["n"] for v in a["family_summaries"].values()) == 90
    assert set(a["family_summaries"]) == {"path", "cycle", "grid"}
    assert all(0 <= v["abstention_rate"] <= 1 for v in a["family_summaries"].values())

def test_hidden_hidden_edge_cannot_change_observed_features():
    W = np.array([[0, 1, 0, 0],
                  [1, 0, 1, 0],
                  [0, 1, 0, 1],
                  [0, 0, 1, 0]], dtype=float)
    changed = W.copy()
    changed[2, 3] = changed[3, 2] = 9.0
    visible = [0, 1]
    a = _features(W, visible, (0, 1))
    b = _features(changed, visible, (0, 1))
    assert np.array_equal(a, b)


def test_hidden_endpoint_candidate_is_rejected():
    W = np.array([[0, 1, 0],
                  [1, 0, 1],
                  [0, 1, 0]], dtype=float)
    with pytest.raises(Exception, match="both endpoints visible"):
        _features(W, [0, 1], (1, 2))
