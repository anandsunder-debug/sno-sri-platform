import pytest

from sno_sri.reproducibility import (
    compare_numeric_tree, normalize_floats, normalized_sha256,
)


def test_float_normalization_preserves_discrete_decisions():
    left = {"edge": [2, 3], "score": 0.1234567890123, "flag": True}
    right = {"edge": [2, 3], "score": 0.1234567890124, "flag": True}
    assert normalized_sha256(left) == normalized_sha256(right)
    assert normalize_floats(left)["edge"] == [2, 3]
    assert normalize_floats(left)["flag"] is True


def test_numeric_tree_uses_explicit_tolerance_and_exact_discrete_values():
    result = compare_numeric_tree(
        {"value": 1.0, "selection": [1, 4]},
        {"value": 1.0 + 1e-13, "selection": [1, 4]},
    )
    assert result["numeric_values_compared"] == 1
    assert result["max_absolute_error"] == pytest.approx(1e-13)
    with pytest.raises(AssertionError, match="discrete mismatch"):
        compare_numeric_tree({"selection": [1, 4]}, {"selection": [1, 5]})


def test_numeric_tree_rejects_values_outside_tolerance():
    with pytest.raises(AssertionError, match="numeric mismatch"):
        compare_numeric_tree({"value": 1.0}, {"value": 1.0 + 1e-8})
