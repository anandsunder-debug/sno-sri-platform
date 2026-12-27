"""Exact graph-energy and partial-view calculations for symmetric networks."""
import numpy as np
from .errors import ContractError
from .validation import finite_array

def _laplacian(weights):
    W = finite_array(weights, ndim=2, name="weights")
    if W.shape[0] != W.shape[1] or W.shape[0] < 2:
        raise ContractError("weights must be square with dimension >= 2")
    if np.any(W < 0) or not np.allclose(W, W.T, atol=1e-12):
        raise ContractError("adaptive-blindness theorem requires symmetric nonnegative weights")
    if not np.allclose(np.diag(W), 0.0, atol=1e-12):
        raise ContractError("self-loop weights are not part of this contract")
    L = np.diag(W.sum(axis=1)) - W
    if np.linalg.matrix_rank(L, tol=1e-10) != W.shape[0]-1:
        raise ContractError("weights must describe a connected graph")
    return W,L

def graph_energy(weights, *, sigma=1.0, visible_nodes=None, stability_factor=1.0):
    W,L=_laplacian(weights)
    if not np.isfinite(sigma) or sigma<=0: raise ContractError("sigma must be finite and positive")
    if not np.isfinite(stability_factor) or stability_factor<=0: raise ContractError("stability_factor must be finite and positive")
    Lp=np.linalg.pinv(L,hermitian=True)
    node_energy=(sigma**2/2.0)*np.diag(Lp)
    total=float(node_energy.sum())
    if total<=0: raise ContractError("total energy must be positive")
    visible=list(range(W.shape[0])) if visible_nodes is None else sorted(set(int(i) for i in visible_nodes))
    if not visible or visible[0]<0 or visible[-1]>=W.shape[0]: raise ContractError("visible_nodes must be a nonempty valid node set")
    hidden=sorted(set(range(W.shape[0]))-set(visible))
    visible_energy=float(node_energy[visible].sum()); coverage=visible_energy/total
    sri=float(stability_factor/total); sri_view=float(stability_factor/visible_energy)
    eig=np.linalg.eigvalsh(L); lambda2=float(eig[1])
    return {"schema_version":"adaptive_blindness.v1","node_energy":node_energy.tolist(),
      "total_energy":total,"visible_nodes":visible,"hidden_nodes":hidden,
      "visible_energy":visible_energy,"coverage":float(coverage),"sri_full":sri,
      "sri_visible":sri_view,"frame_overstatement_ratio":float(sri_view/sri),
      "lambda2":lambda2,"recovery_time_constant":float(1.0/lambda2),
      "authority":"VIEW_ONLY","model_scope":"connected undirected weighted graph; linear diffusion; isotropic zero-mean shock"}

def edge_upgrade(weights,a,b,delta,*,sigma=1.0,visible_nodes=None):
    W,L=_laplacian(weights); n=W.shape[0]
    if not (0<=int(a)<n and 0<=int(b)<n and int(a)!=int(b)): raise ContractError("edge endpoints must be distinct valid node indices")
    if not np.isfinite(delta) or delta<=0: raise ContractError("delta must be finite and positive")
    q=np.zeros(n); q[int(a)]=1.0; q[int(b)]=-1.0
    Lp=np.linalg.pinv(L,hermitian=True); d=Lp@q
    r=float(q@Lp@q); theta=float(delta/(1.0+delta*r))
    before=graph_energy(W,sigma=sigma,visible_nodes=visible_nodes)
    W2=W.copy(); W2[int(a),int(b)]+=delta; W2[int(b),int(a)]+=delta
    after=graph_energy(W2,sigma=sigma,visible_nodes=visible_nodes)
    predicted_node_energy=np.asarray(before["node_energy"])-(sigma**2/2.0)*theta*d**2
    predicted=np.maximum(predicted_node_energy,0.0)
    V=before["visible_nodes"]; H=before["hidden_nodes"]
    left=float(np.sum(d[V]**2)/np.sum(np.diag(Lp)[V]))
    right=float(np.sum(d[H]**2)/np.sum(np.diag(Lp)[H])) if H else None
    return {"before":before,"after":after,"delta":float(delta),"effective_resistance":r,
      "theta":theta,"rank_one_predicted_node_energy":predicted.tolist(),
      "rank_one_max_abs_error":float(np.max(np.abs(predicted-np.asarray(after["node_energy"])))),
      "coverage_change_criterion_left":left,"coverage_change_criterion_right":right,
      "predicted_coverage_falls":bool(H and left>right),
      "observed_coverage_falls":bool(after["coverage"]<before["coverage"]),"authority":"VIEW_ONLY"}
