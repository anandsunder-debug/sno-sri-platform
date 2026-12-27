"""SNO formal-v1 distance and observer-frame metrics."""
import numpy as np
from scipy.stats import spearmanr
from .errors import ContractError
from .validation import finite_array

def _pairs(pairs,n,name):
    arr=np.asarray(pairs,dtype=int)
    if arr.ndim!=2 or arr.shape[1]!=2 or len(arr)==0: raise ContractError(f"{name} must be a nonempty list of index pairs")
    if np.any(arr<0) or np.any(arr>=n) or np.any(arr[:,0]==arr[:,1]): raise ContractError(f"{name} contains invalid pair indices")
    canonical=[tuple(sorted(map(int,p))) for p in arr]
    if len(set(canonical))!=len(canonical): raise ContractError(f"{name} contains duplicate unordered pairs")
    return canonical

def _distances(matrix,pairs,name):
    D=finite_array(matrix,ndim=2,name=name)
    if D.shape[0]!=D.shape[1]: raise ContractError(f"{name} must be square")
    if not np.allclose(D,D.T,atol=1e-10) or np.any(D<0): raise ContractError(f"{name} must be symmetric and nonnegative")
    if not np.allclose(np.diag(D),0.0,atol=1e-10): raise ContractError(f"{name} diagonal must be zero")
    return np.asarray([D[i,j] for i,j in pairs],dtype=float),D

def calibrate_scale(intrinsic_distances,frame_distances,calibration_pairs):
    dm,_=_distances(intrinsic_distances,calibration_pairs,"intrinsic_distances")
    df,_=_distances(frame_distances,calibration_pairs,"frame_distances")
    denom=float(df@df)
    if denom<=0: raise ContractError("calibration frame distances have zero squared norm")
    alpha=float((dm@df)/denom)
    if not np.isfinite(alpha) or alpha<=0: raise ContractError("calibrated scale must be finite and positive")
    return alpha

def evaluate_sno_frame(intrinsic_distances,frame_distances,calibration_pairs,evaluation_pairs,*,alpha=None,
    commensurate_units=False,frame_declaration=None,local_radius=None,guidance_vectors=None,
    observed_support_measure=None,declared_support_measure=None,stability_frame_distances=None,topology_attestation=None):
    if not isinstance(frame_declaration,dict) or not frame_declaration: raise ContractError("a nonempty observer-frame declaration is required")
    n=np.asarray(intrinsic_distances).shape[0]
    cp=_pairs(calibration_pairs,n,"calibration_pairs") if calibration_pairs else []
    ep=_pairs(evaluation_pairs,n,"evaluation_pairs")
    if set(cp)&set(ep): raise ContractError("calibration and evaluation pair supports must be disjoint")
    dm,_=_distances(intrinsic_distances,ep,"intrinsic_distances")
    df,_=_distances(frame_distances,ep,"frame_distances")
    if commensurate_units:
        if cp or alpha not in (None,1,1.0): raise ContractError("commensurate units require alpha=1 and empty calibration support")
        locked_alpha=1.0
    elif alpha is None:
        if not cp: raise ContractError("disjoint calibration support or explicit locked alpha is required")
        locked_alpha=calibrate_scale(intrinsic_distances,frame_distances,cp)
    else:
        locked_alpha=float(alpha)
        if not np.isfinite(locked_alpha) or locked_alpha<=0: raise ContractError("alpha must be finite and positive")
    positive=dm[dm>0]
    if positive.size==0: raise ContractError("evaluation support requires at least one positive intrinsic distance")
    med=float(np.median(positive)); eps=max(1e-12*med,float(np.spacing(med)))
    rel=np.abs(dm-locked_alpha*df)/(dm+eps)
    pse=float(np.mean(rel)); ps=float(1.0-np.clip(pse,0.0,1.0))
    rho=spearmanr(dm,locked_alpha*df).statistic
    if not np.isfinite(rho): raise ContractError("metric fidelity is undefined for constant/rank-degenerate distances")
    metric_fidelity=float(max(0.0,rho)); lgd=None
    if local_radius is not None:
        if not np.isfinite(local_radius) or local_radius<0: raise ContractError("local_radius must be finite and nonnegative")
        mask=dm<=local_radius
        if not np.any(mask): raise ContractError("local support is empty")
        lgd=float(np.mean(rel[mask]))
    lgdisc=None
    if guidance_vectors is not None:
        V=finite_array(guidance_vectors,ndim=2,name="guidance_vectors")
        if V.shape[0]<2 or np.any(np.linalg.norm(V,axis=1)<=0): raise ContractError("LGDisc requires K>=2 nonzero guidance vectors")
        U=V/np.linalg.norm(V,axis=1,keepdims=True)
        lgdisc=float(np.clip(1.0-np.linalg.norm(U.mean(axis=0))**2,0.0,1.0))
    coverage=None
    if observed_support_measure is not None or declared_support_measure is not None:
        if observed_support_measure is None or declared_support_measure is None: raise ContractError("both observed and declared support measures are required")
        if declared_support_measure<=0 or not (0<=observed_support_measure<=declared_support_measure): raise ContractError("invalid support measures")
        coverage=float(observed_support_measure/declared_support_measure)
    stability=None
    if stability_frame_distances is not None:
        if len(stability_frame_distances)<2: raise ContractError("stability requires the base frame and at least one perturbation frame")
        scores=[]
        for idx,item in enumerate(stability_frame_distances):
            dqi,_=_distances(item,ep,f"stability_frame_distances[{idx}]")
            if idx==0 and not np.allclose(dqi,df,rtol=0.0,atol=1e-12): raise ContractError("stability support must begin with the exact base frame distances")
            scores.append(float(1.0-np.clip(np.mean(np.abs(dm-locked_alpha*dqi)/(dm+eps)),0,1)))
        stability=float(min(scores))
    topology=None
    if topology_attestation is not None:
        if not isinstance(topology_attestation,dict) or not all(k in topology_attestation for k in ("adapter_id","result_id","preserved","source_result_sha256")):
            raise ContractError("topology attestation must bind adapter_id, result_id, preserved and source_result_sha256")
        digest=str(topology_attestation["source_result_sha256"])
        if len(digest)!=64 or any(ch not in "0123456789abcdefABCDEF" for ch in digest): raise ContractError("topology attestation requires a hexadecimal SHA-256 digest")
        topology=1.0 if topology_attestation["preserved"] is True else 0.0
    components={"metric_fidelity":metric_fidelity,"coverage":coverage,"stability":stability,"topology_preservation":topology}
    so=float(np.prod(list(components.values()))) if all(v is not None for v in components.values()) else None
    return {"schema_version":"sno.formal_metrics.v1","frame_declaration":frame_declaration,
      "alpha_locked":locked_alpha,"calibration_pair_count":len(cp),"evaluation_pair_count":len(ep),
      "calibration_evaluation_overlap":0,"epsilon":eps,"pse_v1":pse,"ps_v1":ps,
      "metric_fidelity":metric_fidelity,"lgd_v1":lgd,"lgdisc_v1":lgdisc,
      "so_v1_components":components,"so_v1":so,
      "status":"DEFINED" if so is not None else "PARTIAL_METRICS_SO_UNDEFINED",
      "authority":"VIEW_ONLY","interpretation_limit":"Frame-relative measurement only; not latent truth, topology, mechanism, intervention validity or safety."}
