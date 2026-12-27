"""Matched-budget controlled experiments for adaptive-blindness hypotheses.

The simulator is synthetic. Results are descriptive and are not causal or production evidence.
"""
import numpy as np
from .adaptive_blindness import graph_energy, edge_upgrade
from .errors import ContractError

def run_matched_budget_experiment(weights, *, visible_nodes, budget=0.5, repetitions=100, seed=7):
    W=np.asarray(weights,dtype=float)
    if W.ndim!=2 or W.shape[0]!=W.shape[1] or not np.all(np.isfinite(W)):
        raise ContractError("weights must be a finite square matrix")
    if not np.isfinite(budget) or budget<=0: raise ContractError("budget must be positive and finite")
    if repetitions<1: raise ContractError("repetitions must be >= 1")
    n=W.shape[0]
    edges=[(i,j) for i in range(n) for j in range(i+1,n) if W[i,j]>0]
    if len(edges)<2: raise ContractError("at least two existing undirected edges required")
    base=graph_energy(W,visible_nodes=visible_nodes)
    rng=np.random.default_rng(seed)
    rows=[]
    # SNO-visible proxy: allocate the fixed budget to the edge with largest
    # visible endpoint energy sum. This is an explicit experimental policy,
    # not a validated SNO controller.
    node_e=np.asarray(base["node_energy"])
    visible=set(base["visible_nodes"])
    targeted=max(edges,key=lambda e:sum(node_e[k] for k in e if k in visible))
    for rep in range(repetitions):
        random_edge=edges[int(rng.integers(0,len(edges)))]
        for arm,edge in (("no_spend",None),("targeted_equal_budget",targeted),("random_equal_budget",random_edge)):
            if edge is None:
                after=base
            else:
                W2=W.copy(); i,j=edge; W2[i,j]+=budget; W2[j,i]+=budget
                after=graph_energy(W2,visible_nodes=visible_nodes)
            rows.append({"replicate":rep,"arm":arm,"edge":None if edge is None else list(edge),
              "budget":0.0 if edge is None else float(budget),
              "total_energy":after["total_energy"],"visible_energy":after["visible_energy"],
              "coverage":after["coverage"],"full_energy_reduction":base["total_energy"]-after["total_energy"],
              "visible_energy_reduction":base["visible_energy"]-after["visible_energy"]})
    summary={}
    for arm in ("no_spend","targeted_equal_budget","random_equal_budget"):
        a=[r for r in rows if r["arm"]==arm]
        vals=np.asarray([r["full_energy_reduction"] for r in a])
        summary[arm]={"n":len(a),"mean_full_energy_reduction":float(vals.mean()),
          "sd_full_energy_reduction":float(vals.std(ddof=1)) if len(vals)>1 else 0.0,
          "mean_coverage":float(np.mean([r["coverage"] for r in a]))}
    return {"schema_version":"matched_budget_experiment.v1","seed":int(seed),"repetitions":int(repetitions),
      "budget_per_intervention":float(budget),"base":base,"targeted_edge":list(targeted),
      "summary":summary,"rows":rows,"evidence_stage":"E2_SYNTHETIC_INTERNAL_DEMO",
      "claim_limit":"Synthetic matched-budget comparison only; no causal or external-validity claim.",
      "authority":"VIEW_ONLY"}
