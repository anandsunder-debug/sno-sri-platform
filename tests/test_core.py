import numpy as np
import pytest
from sno_sri.errors import ContractError
from sno_sri.sri_load import analyze_sri_load
from sno_sri.adaptive_blindness import graph_energy, edge_upgrade
from sno_sri.sno import evaluate_sno_frame
from sno_sri.evidence import create_receipt, verify_receipt

def test_sri_load_identity_and_bounds():
    out=analyze_sri_load([[0,.2],[.3,0]],[.4,.5],[.1,.2],alpha=.5)
    assert 0<=out["sri_load"]<=1
    assert len(out["per_service_harm_h"])==2
    assert out["authority"]=="VIEW_ONLY"

def test_sri_load_rejects_nan():
    with pytest.raises(ContractError):
        analyze_sri_load([[0,1],[1,0]],[.2,float("nan")],[.1,.2])

def test_partial_view_transformation():
    W=[[0,1,0],[1,0,1],[0,1,0]]
    out=graph_energy(W,visible_nodes=[0,1])
    assert out["sri_visible"]==pytest.approx(out["sri_full"]/out["coverage"])
    assert out["frame_overstatement_ratio"]==pytest.approx(1/out["coverage"])

def test_rank_one_update_matches_recompute_and_energy_does_not_increase():
    W=np.array([[0,1,0,0],[1,0,1,0],[0,1,0,1],[0,0,1,0]],float)
    out=edge_upgrade(W,0,1,.75,visible_nodes=[0,1,2])
    assert out["rank_one_max_abs_error"]<1e-9
    assert out["after"]["total_energy"]<=out["before"]["total_energy"]+1e-10

def test_sno_disjoint_calibration_and_exact_geometry():
    D=np.array([[0,1,2],[1,0,1],[2,1,0]],float)
    result=evaluate_sno_frame(D,2*D,[[0,1]],[[0,2],[1,2]],
      frame_declaration={"layer":"synthetic","metric":"euclidean"},observed_support_measure=8,
      declared_support_measure=10,stability_frame_distances=[2*D,2*D],
      topology_attestation={"adapter_id":"test","result_id":"r1","preserved":True,"source_result_sha256":"a"*64})
    assert result["alpha_locked"]==pytest.approx(.5)
    assert result["pse_v1"]==pytest.approx(0,abs=1e-12)
    assert result["ps_v1"]==pytest.approx(1)
    assert result["so_v1"]==pytest.approx(.8)

def test_sno_rejects_overlap():
    D=np.array([[0,1,2],[1,0,1],[2,1,0]],float)
    with pytest.raises(ContractError):
        evaluate_sno_frame(D,D,[[0,1]],[[0,1],[1,2]])

def test_evidence_receipt_digest():
    r=create_receipt({"metric":"SRIload","value":.8},evidence_stage="E1")
    assert verify_receipt(r)
    r["payload"]["value"]=.9
    assert not verify_receipt(r)

def test_directed_topology_preserves_direction():
    from sno_sri.topology import directed_adjacency
    result=directed_adjacency(["api","worker","db"],[
      {"caller":"api","callee":"worker","capacity":.8},
      {"caller":"worker","callee":"db","capacity":.6}])
    C=np.asarray(result["coupling"])
    assert C[0,1]==.8 and C[1,0]==0
    assert result["symmetrized"] is False

def test_fail_closed_gate_abstains_on_missing_evidence():
    from sno_sri.safety_gate import evaluate_gate
    result=evaluate_gate({"inputs_valid":True},margin_threshold=.1)
    assert result["decision"]=="ABSTAIN"
    assert result["actuation"]=="DISABLED"

def test_fail_closed_gate_never_enables_actuation():
    from sno_sri.safety_gate import evaluate_gate
    signals={"inputs_valid":True,"frame_valid":True,"coverage_known":True,
      "topology_attested":True,"load_case_valid":True,"stability_margin":.5}
    result=evaluate_gate(signals,margin_threshold=.1)
    assert result["decision"]=="PASS_ANALYSIS_ONLY"
    assert result["actuation"]=="DISABLED"

def test_sno_requires_frame_and_base_plus_perturbation():
    D=np.array([[0,1,2],[1,0,1],[2,1,0]],float)
    with pytest.raises(ContractError):
        evaluate_sno_frame(D,D,[],[[0,1],[1,2]],commensurate_units=True)
    with pytest.raises(ContractError):
        evaluate_sno_frame(D,D,[],[[0,1],[1,2]],commensurate_units=True,
          frame_declaration={"surface":"test"},stability_frame_distances=[D])
