import numpy as np

from sno_sri.e3_3_6 import _visible_graph, run_e3_6
from sno_sri.e3_3_6 import run_e3_3


def test_e3_3_small_reproducible_report():
    a = run_e3_3(train_repetitions=30, test_repetitions=30, seed=20261230)
    b = run_e3_3(train_repetitions=30, test_repetitions=30, seed=20261230)
    assert a["report_sha256"] == b["report_sha256"]
    assert a["schema"] == "sno-sri.e3.3-report.v1"
    assert set(a["strata"]) == {"path", "cycle", "grid"}
    for row in a["rows"]:
        assert row["interval_covered"] in (True, False)
        assert set(row["variants"]) == {"0.0", "0.5", "1.0", "1.5", "2.0"}


def test_e3_6_comparator_is_view_limited_and_reproducible():
    W = np.array([[0., 1., 0.], [1., 0., 1.], [0., 1., 0.]])
    Wv, G = _visible_graph(W, [0, 1, 2])
    assert Wv.shape == (3, 3)
    assert G.number_of_edges() == 2
    a = run_e3_6(test_repetitions=30, seed=20261236)
    b = run_e3_6(test_repetitions=30, seed=20261236)
    assert a["report_sha256"] == b["report_sha256"]
    assert a["training_graph_count"] == 192
    assert a["calibration_graph_count"] == 48
    assert "sri_adaptive_abstaining" in a["protocol"]["policies"]
    assert set(a["strata"]) == {
        "path", "cycle", "grid", "erdos_renyi", "watts_strogatz", "barabasi_albert"
    }
    for family in a["strata"].values():
        assert "effective_resistance" in family
        assert "algebraic_connectivity" in family
        assert "edge_betweenness" in family
        assert "pairwise_comparisons" in family
        assert "sri_adaptive_abstaining_minus_effective_resistance" in family["pairwise_comparisons"]
