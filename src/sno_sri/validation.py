import numpy as np
from .errors import ContractError

def finite_array(value, *, ndim=None, name="array"):
    try:
        arr = np.asarray(value, dtype=float)
    except (TypeError, ValueError) as exc:
        raise ContractError(f"{name} must be numeric") from exc
    if ndim is not None and arr.ndim != ndim:
        raise ContractError(f"{name} must have {ndim} dimensions")
    if not np.all(np.isfinite(arr)):
        raise ContractError(f"{name} contains missing or nonfinite values; fail-closed")
    return arr

def square_matrix(value, *, name="matrix"):
    arr = finite_array(value, ndim=2, name=name)
    if arr.shape[0] != arr.shape[1] or arr.shape[0] < 2:
        raise ContractError(f"{name} must be square with dimension >= 2")
    return arr
