"""Tolerance-aware numerical reproducibility helpers for frozen benchmark reports.

Raw SHA-256 hashes remain immutable provenance identifiers. The normalized
hash is a separate equivalence check that rounds finite floating-point leaves
to a documented decimal precision; discrete fields are never normalized.
"""
import hashlib
import json
import math

NORMALIZATION_DECIMALS = 10
ABS_TOL = 5e-13
REL_TOL = 1e-12


def canonical_json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def sha256_json(value):
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def normalize_floats(value, decimals=NORMALIZATION_DECIMALS):
    """Round finite floats recursively; preserve integers, booleans and strings."""
    if isinstance(value, bool) or value is None:
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("non-finite numerical value in reproducibility payload")
        rounded = round(value, decimals)
        return 0.0 if rounded == 0 else rounded
    if isinstance(value, list):
        return [normalize_floats(item, decimals) for item in value]
    if isinstance(value, tuple):
        return [normalize_floats(item, decimals) for item in value]
    if isinstance(value, dict):
        return {key: normalize_floats(item, decimals) for key, item in value.items()}
    return value


def normalized_sha256(value, decimals=NORMALIZATION_DECIMALS):
    return sha256_json(normalize_floats(value, decimals))


def compare_numeric_tree(reference, candidate, *, abs_tol=ABS_TOL, rel_tol=REL_TOL):
    """Compare trees exactly except finite numeric leaves, returning max error."""
    max_abs = 0.0
    compared = 0

    def walk(a, b, path):
        nonlocal max_abs, compared
        if isinstance(a, bool) or isinstance(b, bool):
            if type(a) is not type(b) or a != b:
                raise AssertionError(f"discrete mismatch at {path}: {a!r} != {b!r}")
            return
        if isinstance(a, (int, float)) and isinstance(b, (int, float)):
            if isinstance(a, int) and isinstance(b, int):
                if a != b:
                    raise AssertionError(f"discrete mismatch at {path}: {a} != {b}")
                return
            af, bf = float(a), float(b)
            if not math.isfinite(af) or not math.isfinite(bf):
                raise AssertionError(f"non-finite value at {path}")
            error = abs(af - bf)
            max_abs = max(max_abs, error)
            compared += 1
            if not math.isclose(af, bf, rel_tol=rel_tol, abs_tol=abs_tol):
                raise AssertionError(
                    f"numeric mismatch at {path}: {af!r} != {bf!r} "
                    f"(abs_error={error:.3e})"
                )
            return
        if isinstance(a, dict) and isinstance(b, dict):
            if a.keys() != b.keys():
                raise AssertionError(f"key mismatch at {path}")
            for key in a:
                walk(a[key], b[key], f"{path}.{key}")
            return
        if isinstance(a, list) and isinstance(b, list):
            if len(a) != len(b):
                raise AssertionError(f"length mismatch at {path}")
            for index, (left, right) in enumerate(zip(a, b)):
                walk(left, right, f"{path}[{index}]")
            return
        if type(a) is not type(b) or a != b:
            raise AssertionError(f"value mismatch at {path}: {a!r} != {b!r}")

    walk(reference, candidate, "$")
    return {"numeric_values_compared": compared, "max_absolute_error": max_abs,
            "abs_tol": abs_tol, "rel_tol": rel_tol}
