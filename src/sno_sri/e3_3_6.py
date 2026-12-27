"""E3.3 selective-risk and E3.6 comparative structural baselines.

Synthetic connected undirected graph experiments only. Full graph outcomes are
evaluator-only. No production telemetry or infrastructure actuation.
"""
import argparse
import hashlib
import json
import platform
import sys

import networkx as nx
import numpy as np

from .adaptive_blindness import graph_energy
from .benchmark import _graph, _sha
from .e3_1 import _dataset, _features, _fit_ensemble, _predict
from .errors import ContractError


def _ci(values, seed, draws=3000):
    x = np.asarray(values, dtype=float)
    rng = np.random.default_rng(seed)
    samples = rng.choice(x, size=(draws, len(x)), replace=True).mean(axis=1)
    return [float(np.quantile(samples, .025)), float(np.quantile(samples, .975))]


def _split_fit(groups, seed):
    order = np.random.default_rng(seed + 1701).permutation(len(groups))
    ncal = max(30, int(round(.2 * len(groups))))
    calibration = [groups[i] for i in order[:ncal]]
    training = [groups[i] for i in order[ncal:]]
    X = np.concatenate([g[0] for g in training])
    y = np.concatenate([g[1] for g in training])
    model = _fit_ensemble(X, y, seed + 2901)
    # One maximum residual per calibration graph: graph-level split conformal.
    residuals = []
    for gx, gy in calibration:
        pred, _ = _predict(model, gx)
        residuals.append(float(np.max(np.abs(gy - pred))))
    rank = min(len(residuals), int(np.ceil((len(residuals) + 1) * .95)))
    radius = float(np.sort(residuals)[rank - 1])
    return model, radius, len(training), len(calibration), residuals


def _outcome(W, visible, edge, budget, before=None):
    if edge is None:
        return 0.0
    before = before or graph_energy(W, visible_nodes=visible)
    changed = W.copy()
    u, v = edge
    changed[u, v] += budget
    changed[v, u] += budget
    after = graph_energy(changed, visible_nodes=visible)
    return float((before["total_energy"] - after["total_energy"]) / before["total_energy"])


def run_e3_3(*, train_repetitions=80, test_repetitions=100,
             budget=.25, seed=20261230, visibility=.6):
    """Evaluate graph-level interval calibration and risk/coverage behaviour."""
    if train_repetitions < 30 or test_repetitions < 30:
        raise ContractError("E3.3 requires at least 30 train and test repetitions per family")
    if budget <= 0 or not 0 < visibility < 1:
        raise ContractError("invalid budget or visibility")
    _, _, groups = _dataset(train_repetitions, seed, budget, visibility)
    model, radius, ntrain, ncal, cal_residuals = _split_fit(groups, seed)
    rows = []
    strata = {}
    multipliers = [0.0, .5, 1.0, 1.5, 2.0]
    for fi, family in enumerate(("path", "cycle", "grid")):
        fam = []
        rng = np.random.default_rng(seed + 100003 * (fi + 1))
        for rep in range(test_repetitions):
            W, edges = _graph(family, rng)
            n = W.shape[0]
            nv = max(1, min(n - 1, int(round(n * visibility))))
            visible = sorted(rng.choice(n, size=nv, replace=False).tolist())
            vis = set(visible)
            candidates = [e for e in edges if e[0] in vis and e[1] in vis]
            before = graph_energy(W, visible_nodes=visible)
            if not candidates:
                rows.append({"family": family, "replicate": rep, "n_candidates": 0,
                             "interval_covered": True, "selected": False,
                             "selected_outcome": 0., "random_outcome": 0.,
                             "best_oracle_outcome": 0., "variants": {}})
                fam.append(rows[-1])
                continue
            X = np.asarray([_features(W, visible, e) for e in candidates])
            y = np.asarray([_outcome(W, visible, e, budget, before) for e in candidates])
            means, stds = _predict(model, X)
            # Calibrated graph-level simultaneous interval.
            covered = bool(np.all(np.abs(y - means) <= radius))
            random_idx = int(rng.integers(len(candidates)))
            random_y = float(y[random_idx])
            best_idx = int(np.argmax(y))
            variants = {}
            for mult in multipliers:
                lower = means - np.maximum(mult * radius, 1.96 * stds)
                idx = int(np.argmax(lower))
                selected = bool(lower[idx] > 0)
                chosen = float(y[idx]) if selected else 0.
                fp = bool(selected and chosen <= random_y)
                fn = bool((not selected) and y[best_idx] > random_y)
                variants[str(mult)] = {
                    "selected": selected, "selected_index": idx if selected else None,
                    "lower_bound": float(lower[idx]), "outcome": chosen,
                    "false_positive_vs_random": fp, "false_negative_vs_oracle": fn,
                    "risk": float(fp or fn),
                }
            row = {
                "family": family, "replicate": rep, "n_candidates": len(candidates),
                "interval_covered": covered, "candidate_count_covered": int(np.sum(np.abs(y-means) <= radius)),
                "candidate_count": len(y), "selected": variants["1.0"]["selected"],
                "selected_outcome": variants["1.0"]["outcome"],
                "random_outcome": random_y, "best_oracle_outcome": float(y[best_idx]),
                "variants": variants,
            }
            rows.append(row)
            fam.append(row)
        strata[family] = {"n": len(fam)}
        strata[family]["simultaneous_graph_coverage"] = float(np.mean([r["interval_covered"] for r in fam]))
        strata[family]["mean_candidate_point_coverage"] = float(
            sum(r["candidate_count_covered"] for r in fam) /
            max(1, sum(r["candidate_count"] for r in fam)))
        strata[family]["risk_coverage"] = {}
        for mult in multipliers:
            v = [r["variants"][str(mult)] for r in fam]
            coverage = float(np.mean([x["selected"] for x in v]))
            risk = float(np.mean([x["risk"] for x in v]))
            strata[family]["risk_coverage"][str(mult)] = {
                "recommendation_coverage": coverage, "decision_risk": risk,
                "false_positive_rate": float(np.mean([x["false_positive_vs_random"] for x in v])),
                "false_negative_rate": float(np.mean([x["false_negative_vs_oracle"] for x in v])),
                "mean_selected_outcome": float(np.mean([x["outcome"] for x in v])),
                "risk_bootstrap_95_ci": _ci([x["risk"] for x in v], seed + fi*100 + int(mult*10)),
            }
    payload = {"protocol": {
        "id": "sno-sri.e3.3-calibration-selective-risk.v1",
        "training_families": ["path", "cycle", "grid"],
        "test_families": ["path", "cycle", "grid"],
        "train_repetitions_per_family": train_repetitions,
        "test_repetitions_per_family": test_repetitions,
        "split": "graph-level train/calibration/test; disjoint seed streams",
        "calibration": "95th percentile of graph-level maximum absolute residual",
        "multipliers": multipliers,
        "false_positive": "recommendation outcome <= matched random candidate outcome",
        "false_negative": "abstention when oracle-best candidate outcome exceeds matched random outcome",
        "risk": "unweighted per-case indicator of false-positive OR false-negative",
        "oracle_scope": "full graph outcomes evaluator-only; no oracle feature supplied to policy",
        "authority": "VIEW_ONLY",
    }, "rows": rows, "strata": strata}
    return {
        "schema": "sno-sri.e3.3-report.v1", **payload,
        "calibration_radius": radius, "training_graph_count": ntrain,
        "calibration_graph_count": ncal,
        "calibration_graph_max_residuals": cal_residuals,
        "protocol_sha256": _sha(payload["protocol"]),
        "results_sha256": _sha(rows), "report_sha256": _sha(payload),
        "environment": {"python": sys.version.split()[0], "numpy": np.__version__,
                        "networkx": nx.__version__, "platform": platform.platform()},
        "status": "E3.3_SYNTHETIC_SELECTIVE_RISK_EXECUTED_PENDING_REVIEW",
        "claim_limit": "Synthetic connected undirected graphs only; risk labels and costs are benchmark-specific, not operational safety guarantees.",
    }


def _visible_graph(W, visible):
    Wv = W[np.ix_(visible, visible)]
    G = nx.Graph()
    G.add_nodes_from(range(len(visible)))
    for i in range(len(visible)):
        for j in range(i + 1, len(visible)):
            if Wv[i, j] > 0:
                G.add_edge(i, j, weight=float(Wv[i, j]),
                           distance=float(1.0 / Wv[i, j]))
    return Wv, G


def _comparator_scores(Wv, G, budget):
    n = len(Wv)
    L = np.diag(Wv.sum(axis=1)) - Wv
    Lp = np.linalg.pinv(L + np.eye(n) * 1e-8, hermitian=True)
    degree = dict(G.degree())
    bet = nx.edge_betweenness_centrality(G, weight="distance", normalized=True)
    candidates = [(i, j) for i in range(n) for j in range(i+1, n) if Wv[i,j] > 0]
    scores = {name: [] for name in ("effective_resistance", "algebraic_connectivity",
                                     "edge_betweenness", "endpoint_degree", "local_energy")}
    base_lam = float(np.linalg.eigvalsh(L)[1])
    for i, j in candidates:
        q = np.zeros(n); q[i] = 1.; q[j] = -1.
        resistance = float(q @ Lp @ q)
        L2 = L + budget * np.outer(q, q)
        lam_gain = float(np.linalg.eigvalsh(L2)[1] - base_lam)
        scores["effective_resistance"].append(resistance)
        scores["algebraic_connectivity"].append(lam_gain)
        scores["edge_betweenness"].append(float(bet.get((i,j), bet.get((j,i), 0.))))
        scores["endpoint_degree"].append(float(degree[i] + degree[j]))
        scores["local_energy"].append(float(Lp[i,i] + Lp[j,j]))
    return candidates, scores


def run_e3_6(*, train_repetitions=80, test_repetitions=150, budget=.25, seed=20261236, visibility=.6):
    """Compare learned adaptive selection with established graph-metric heuristics."""
    if train_repetitions < 30 or test_repetitions < 30 or budget <= 0 or not 0 < visibility < 1:
        raise ContractError("invalid E3.6 repetitions, budget or visibility")
    _, _, training_groups = _dataset(train_repetitions, seed, budget, visibility)
    adaptive_model, adaptive_radius, ntrain, ncal, _ = _split_fit(training_groups, seed)
    policies = ("random", "effective_resistance", "algebraic_connectivity",
                "edge_betweenness", "endpoint_degree", "local_energy",
                "sri_adaptive_abstaining")
    rows, strata = [], {}
    for fi, family in enumerate(("path", "cycle", "grid", "erdos_renyi",
                                 "watts_strogatz", "barabasi_albert")):
        fam = []
        rng = np.random.default_rng(seed + 100003 * (fi + 1))
        for rep in range(test_repetitions):
            if family in ("path", "cycle", "grid"):
                W, _ = _graph(family, rng)
            else:
                n = 16
                s = int(rng.integers(0, 2**31-1))
                if family == "erdos_renyi":
                    G0 = nx.gnp_random_graph(n, .22, seed=s)
                    comps = [sorted(c) for c in nx.connected_components(G0)]
                    while len(comps) > 1:
                        a, b = comps.pop(0), comps.pop(0)
                        G0.add_edge(a[0], b[0])
                        comps = [sorted(c) for c in nx.connected_components(G0)]
                elif family == "watts_strogatz":
                    G0 = nx.connected_watts_strogatz_graph(n, 4, .25, tries=100, seed=s)
                else:
                    G0 = nx.barabasi_albert_graph(n, 2, seed=s)
                W = nx.to_numpy_array(G0, nodelist=range(n), dtype=float)
                for i,j in zip(*np.triu_indices(n,1)):
                    if W[i,j] > 0:
                        w = float(rng.uniform(.5,1.5)); W[i,j] = W[j,i] = w
            n = W.shape[0]
            nv = max(1, min(n-1, int(round(n*visibility))))
            visible = sorted(rng.choice(n, size=nv, replace=False).tolist())
            Wv, Gv = _visible_graph(W, visible)
            if Gv.number_of_edges() == 0:
                continue
            candidates, scores = _comparator_scores(Wv, Gv, budget)
            random_choice = int(rng.integers(len(candidates)))
            selected = {"random": random_choice}
            for policy in policies[1:-1]:
                selected[policy] = int(np.argmax(scores[policy]))
            original_edges = [(visible[i], visible[j]) for i, j in candidates]
            Xcand = np.asarray([_features(W, visible, edge) for edge in original_edges])
            pred_mean, pred_std = _predict(adaptive_model, Xcand)
            adaptive_lcb = pred_mean - np.maximum(adaptive_radius, 1.96 * pred_std)
            adaptive_idx = int(np.argmax(adaptive_lcb))
            adaptive_selected = bool(adaptive_lcb[adaptive_idx] > 0)
            selected["sri_adaptive_abstaining"] = adaptive_idx if adaptive_selected else None
            before = graph_energy(W, visible_nodes=visible)
            outcomes = {}
            for policy, idx in selected.items():
                if idx is None:
                    outcomes[policy] = {"edge": None, "abstained": True,
                                        "relative_full_energy_reduction": 0.0}
                    continue
                u, v = candidates[idx]
                edge = (visible[u], visible[v])
                outcomes[policy] = {
                    "edge": [int(edge[0]), int(edge[1])], "abstained": False,
                    "relative_full_energy_reduction": _outcome(W, visible, edge, budget, before)
                }
            row = {"family": family, "replicate": rep, "visible_nodes": visible,
                   "candidate_count": len(candidates), "outcomes": outcomes}
            rows.append(row); fam.append(row)
        strata[family] = {}
        for policy in policies:
            vals = np.asarray([r["outcomes"][policy]["relative_full_energy_reduction"] for r in fam])
            rand = np.asarray([r["outcomes"]["random"]["relative_full_energy_reduction"] for r in fam])
            paired = vals-rand
            strata[family][policy] = {
                "n": len(fam), "mean_reduction": float(vals.mean()),
                "mean_paired_minus_random": float(paired.mean()),
                "paired_bootstrap_95_ci": _ci(paired, seed+fi*100+policies.index(policy)),
                "win_rate_vs_random": float(np.mean(paired>0)),
            }
        strata[family]["pairwise_comparisons"] = {}
        for i, policy_a in enumerate(policies):
            for policy_b in policies[i+1:]:
                va = np.asarray([r["outcomes"][policy_a]["relative_full_energy_reduction"] for r in fam])
                vb = np.asarray([r["outcomes"][policy_b]["relative_full_energy_reduction"] for r in fam])
                if policy_b == "sri_adaptive_abstaining":
                    delta = vb - va
                    key = f"{policy_b}_minus_{policy_a}"
                else:
                    delta = va - vb
                    key = f"{policy_a}_minus_{policy_b}"
                strata[family]["pairwise_comparisons"][key] = {
                    "mean_paired_difference": float(delta.mean()),
                    "paired_bootstrap_95_ci": _ci(delta, seed+fi*1000+i*31+policies.index(policy_b)),
                    "win_rate": float(np.mean(delta>0)),
                }
    payload = {"protocol": {
        "id": "sno-sri.e3.6-comparative-graph-baselines.v1",
        "families": ["path", "cycle", "grid", "erdos_renyi", "watts_strogatz", "barabasi_albert"],
        "nodes": 16, "train_repetitions_per_family": train_repetitions,
        "training_graph_count": ntrain, "calibration_graph_count": ncal,
        "calibration_radius": adaptive_radius, "training_seed": int(seed),
        "test_repetitions_per_family": test_repetitions,
        "policies": list(policies), "budget": budget, "visibility_fraction": visibility,
        "information_boundary": "all comparator scores computed only on induced visible subgraph",
        "outcome": "evaluator-only relative full-graph energy reduction",
        "confidence_interval": "paired percentile bootstrap 95%",
        "authority": "VIEW_ONLY",
    }, "rows": rows, "strata": strata}
    return {
        "schema": "sno-sri.e3.6-report.v1", **payload,
        "training_graph_count": ntrain, "calibration_graph_count": ncal,
        "calibration_radius": adaptive_radius,
        "protocol_sha256": _sha(payload["protocol"]),
        "results_sha256": _sha(rows), "report_sha256": _sha(payload),
        "environment": {"python": sys.version.split()[0], "numpy": np.__version__,
                        "networkx": nx.__version__, "platform": platform.platform()},
        "status": "E3.6_SYNTHETIC_COMPARATIVE_STUDY_EXECUTED_PENDING_REVIEW",
        "claim_limit": "Synthetic connected undirected graph comparison only; no real-system or causal claim.",
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--study", choices=("e3.3", "e3.6", "both"), default="both")
    parser.add_argument("--train-repetitions", type=int, default=80)
    parser.add_argument("--test-repetitions", type=int, default=100)
    parser.add_argument("--seed", type=int, default=20261230)
    parser.add_argument("--output-dir", default="artifacts")
    args = parser.parse_args()
    from pathlib import Path
    out = Path(args.output_dir); out.mkdir(parents=True, exist_ok=True)
    reports = []
    if args.study in ("e3.3", "both"):
        r = run_e3_3(train_repetitions=args.train_repetitions,
                     test_repetitions=args.test_repetitions, seed=args.seed)
        (out / "e3.3-selective-risk-report.json").write_text(
            json.dumps(r, indent=2, sort_keys=True, allow_nan=False)+"\n", encoding="utf-8")
        reports.append({"study": "E3.3", "status": r["status"], "sha256": r["report_sha256"]})
    if args.study in ("e3.6", "both"):
        r = run_e3_6(train_repetitions=args.train_repetitions,
                     test_repetitions=args.test_repetitions, seed=args.seed+6)
        (out / "e3.6-comparative-baselines-report.json").write_text(
            json.dumps(r, indent=2, sort_keys=True, allow_nan=False)+"\n", encoding="utf-8")
        reports.append({"study": "E3.6", "status": r["status"], "sha256": r["report_sha256"]})
    print(json.dumps(reports, indent=2))


if __name__ == "__main__":
    main()
