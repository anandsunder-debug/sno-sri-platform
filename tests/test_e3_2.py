import numpy as np

from sno_sri.e3_2 import FEATURES, VARIANTS, _decide, _graph_for_stratum


def test_ablation_matrix_is_explicit_and_complete():
    assert set(VARIANTS) == set(FEATURES)
    assert FEATURES["no_spectral"] == [i for i in range(13) if i not in (4, 5)]
    assert FEATURES["no_resistance"] == [i for i in range(13) if i != 8]
    assert FEATURES["local_only"] == [0, 1, 2, 3, 9, 10, 11, 12]


def test_generalization_graph_generators_are_connected_and_repeatable():
    for name in ("path", "cycle", "grid", "erdos_renyi", "watts_strogatz", "barabasi_albert",
                 "erdos_renyi_24", "watts_strogatz_24", "barabasi_albert_24"):
        a = _graph_for_stratum(name, 20261229)
        b = _graph_for_stratum(name, 20261229)
        assert a.shape == b.shape
        assert np.array_equal(a, b)
        assert np.allclose(a, a.T)
        edge_weights = a[np.triu_indices(a.shape[0], 1)]
        edge_weights = edge_weights[edge_weights > 0]
        assert np.all((edge_weights >= 0.5) & (edge_weights <= 1.5))
        assert np.linalg.matrix_rank(np.diag(a.sum(axis=1)) - a) == a.shape[0] - 1


def test_no_abstention_variant_always_selects_a_candidate():
    model = {"columns": FEATURES["no_abstention"],
             "model": {"mean": np.zeros(13), "scale": np.ones(13),
                       "models": np.zeros((9, 13))},
             "radius": 1e6}
    idx, decision = _decide("no_abstention", model, np.ones((3, 13)))
    assert idx == 0
    assert decision["reason"] == "abstention_disabled"
