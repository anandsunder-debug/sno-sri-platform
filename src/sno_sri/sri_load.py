"""Directed load-aware SRI model from the SNO-SRI architecture diagram."""
import numpy as np
from scipy.linalg import solve, svdvals
from .errors import ContractError
from .validation import finite_array, square_matrix

def analyze_sri_load(coupling, local_overload, propagated_input, *, alpha=1.0, retry_factor=None, loss_q=None):
    """Compute directed SRIload without assuming a retry/loss-to-input mapping."""
    C = square_matrix(coupling, name="coupling")
    n = C.shape[0]
    b = finite_array(local_overload, ndim=1, name="local_overload")
    e = finite_array(propagated_input, ndim=1, name="propagated_input")
    if b.size != n or e.size != n:
        raise ContractError("coupling, local_overload and propagated_input dimensions must match")
    if np.any(C < 0) or np.any(b < 0) or np.any(b > 1) or np.any(e < 0):
        raise ContractError("coupling/e must be nonnegative and local_overload must be in [0,1]")
    if not np.isfinite(alpha) or alpha < 0:
        raise ContractError("alpha must be finite and nonnegative")
    J = float(alpha) * np.minimum(1.0, C)
    K = np.eye(n) - J.T
    margin = float(np.min(svdvals(np.eye(n) - J)))
    try:
        g = solve(K, e, assume_a="gen", check_finite=True)
    except Exception as exc:
        raise ContractError("directed propagation system is singular or unsolvable") from exc
    if not np.all(np.isfinite(g)):
        raise ContractError("propagated response is nonfinite; fail-closed")
    h = np.minimum(1.0, g) * b
    if np.any(h < -1e-12):
        raise ContractError("negative propagated harm; fail-closed")
    h = np.clip(h, 0.0, 1.0)
    return {"schema_version":"sri_load.v1","n_services":int(n),"alpha":float(alpha),
            "coupling_matrix_J":J.tolist(),"propagated_response_g":g.tolist(),
            "per_service_harm_h":h.tolist(),"sri_load":float(1.0-np.mean(h)),
            "stability_margin_sigma_min":margin,
            "spectral_radius_J":float(np.max(np.abs(np.linalg.eigvals(J)))),
            "retry_factor_metadata":retry_factor,"loss_q_metadata":loss_q,
            "authority":"VIEW_ONLY",
            "limitations":["Directed load model only; not the symmetric Laplacian theorem.",
              "Retry/loss mapping into e is intentionally unspecified pending a versioned contract.",
              "A finite singular-value margin is not by itself a production safety certificate."]}
