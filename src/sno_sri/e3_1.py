"""E3.1 topology-aware adaptive intervention with graph-level conformal abstention.

Synthetic undirected graph benchmark only. Selection sees visible structure;
full-graph outcomes are evaluator-only. No production actuation is provided.
"""
import argparse
import hashlib
import json
import platform
import sys

import numpy as np

from .adaptive_blindness import graph_energy
from .errors import ContractError
from .benchmark import _base_edges, _graph, _canonical, _sha


def _features(W, visible, edge):
    """Features from the induced visible subgraph only; hidden-hidden edges are inaccessible."""
    visible = sorted(int(i) for i in visible)
    local = {node: i for i, node in enumerate(visible)}
    Wv = np.asarray(W)[np.ix_(visible, visible)]
    nv = len(visible)
    degree = (Wv > 0).sum(axis=1).astype(float)
    m = int(np.triu(Wv > 0, 1).sum())
    density = 2.0 * m / max(1, nv * (nv - 1))
    Lv = np.diag(Wv.sum(axis=1)) - Wv
    eig = np.linalg.eigvalsh(Lv)
    # Regularized visible-view Laplacian proxy remains defined for disconnected views.
    Lreg = Lv + np.eye(nv) * 1e-8
    Lpinv = np.linalg.pinv(Lreg, hermitian=True)
    local_energy = 0.5 * np.diag(Lpinv)
    u, v = edge
    if u not in local or v not in local:
        raise ContractError("candidate edge must have both endpoints visible")
    lu, lv = local[u], local[v]
    q = np.zeros(nv)
    q[lu], q[lv] = 1.0, -1.0
    resistance = float(q @ Lpinv @ q)
    endpoint_energy = float(local_energy[lu] + local_energy[lv])
    return np.asarray([
        1.0, float(degree.mean()), float(degree.std()), density,
        float(eig[1]) if nv > 1 else 0.0, float(eig[-1]),
        float(np.mean(local_energy)), endpoint_energy, resistance,
        float(Wv[lu, lv]), float(degree[lu] + degree[lv]),
        abs(lu-lv) / max(1, nv-1), float(nv / W.shape[0])
    ], dtype=float)

def _dataset(repetitions, seed, budget, visibility):
    rng = np.random.default_rng(seed)
    X, y, groups = [], [], []
    for family in ("path", "cycle", "grid"):
        for _ in range(repetitions):
            W, edges = _graph(family, rng)
            n = W.shape[0]
            nv = max(1, min(n-1, int(round(n * visibility))))
            visible = sorted(rng.choice(n, size=nv, replace=False).tolist())
            before = graph_energy(W, visible_nodes=visible)
            visible_set = set(visible)
            candidate_edges = [e for e in edges if e[0] in visible_set and e[1] in visible_set]
            if not candidate_edges:
                continue
            group_x, group_y = [], []
            for edge in candidate_edges:
                feat = _features(W, visible, edge)
                changed = W.copy()
                u, v = edge
                changed[u, v] += budget
                changed[v, u] += budget
                after = graph_energy(changed, visible_nodes=visible)
                group_x.append(feat)
                group_y.append(float((before["total_energy"] - after["total_energy"]) /
                                     before["total_energy"]))
            X.extend(group_x)
            y.extend(group_y)
            groups.append((np.asarray(group_x), np.asarray(group_y)))
    return np.asarray(X), np.asarray(y), groups


def _fit_ensemble(X, y, seed, members=9, ridge=1e-5):
    """Bootstrap ridge ensemble; training split is independent of evaluation."""
    mean = X.mean(axis=0)
    scale = X.std(axis=0)
    scale[scale < 1e-12] = 1.0
    Z = (X - mean) / scale
    Z[:, 0] = 1.0  # retain an explicit intercept after standardization
    rng = np.random.default_rng(seed)
    models = []
    for _ in range(members):
        idx = rng.integers(0, len(Z), size=len(Z))
        xb, yb = Z[idx], y[idx]
        penalty = np.eye(xb.shape[1]) * ridge
        penalty[0, 0] = 0.0
        coef = np.linalg.solve(xb.T @ xb + penalty, xb.T @ yb)
        models.append(coef)
    return {"mean": mean, "scale": scale, "models": np.asarray(models)}


def _predict(model, X):
    Z = (X - model["mean"]) / model["scale"]
    Z[:, 0] = 1.0
    pred = Z @ model["models"].T
    return pred.mean(axis=1), pred.std(axis=1, ddof=1)


def choose_adaptive_action(means, stds, calibration_radius, threshold=0.0,
                           confidence_k=1.96):
    """Select only if a conservative calibrated lower bound clears threshold."""
    means = np.asarray(means, dtype=float)
    stds = np.asarray(stds, dtype=float)
    if means.ndim != 1 or stds.shape != means.shape or len(means) == 0:
        return {"strategy": "abstain", "index": None, "reason": "no_candidates"}
    if not np.all(np.isfinite(means)) or not np.all(np.isfinite(stds)):
        return {"strategy": "abstain", "index": None, "reason": "invalid_prediction"}
    if np.any(stds < 0) or not np.isfinite(calibration_radius) or calibration_radius < 0:
        raise ContractError("uncertainty and calibration radius must be finite and nonnegative")
    radius = np.maximum(float(calibration_radius), confidence_k * stds)
    lower = means - radius
    idx = int(np.argmax(lower))
    if lower[idx] <= threshold:
        return {"strategy": "abstain", "index": None,
                "reason": "lower_bound_below_threshold",
                "best_lower_bound": float(lower[idx])}
    return {"strategy": "targeted", "index": idx,
            "predicted_benefit": float(means[idx]),
            "uncertainty": float(stds[idx]),
            "lower_bound": float(lower[idx])}


def run_e3_1_benchmark(*, train_repetitions=120, test_repetitions=200,
                       budget=0.25, seed=20261228, visibility=0.6,
                       threshold=0.0):
    if train_repetitions < 30 or test_repetitions < 30:
        raise ContractError("training and test repetitions must each be >= 30")
    if not np.isfinite(budget) or budget <= 0:
        raise ContractError("budget must be positive and finite")
    if not 0 < visibility < 1:
        raise ContractError("visibility must be between zero and one")

    X, y, groups = _dataset(train_repetitions, seed, budget, visibility)
    # Split by whole graph, never by edge, to avoid graph-level leakage.
    rng = np.random.default_rng(seed + 17)
    order = rng.permutation(len(groups))
    ncal = max(30, int(round(0.2 * len(groups))))
    cal_groups = [groups[i] for i in order[:ncal]]
    train_groups = [groups[i] for i in order[ncal:]]
    Xtrain = np.concatenate([g[0] for g in train_groups])
    ytrain = np.concatenate([g[1] for g in train_groups])
    model = _fit_ensemble(Xtrain, ytrain, seed + 29)
    # Graph-level max residuals provide a conservative split-conformal radius.
    residuals = []
    for gx, gy in cal_groups:
        pm, _ = _predict(model, gx)
        residuals.append(float(np.max(np.abs(gy - pm))))
    rank = min(len(residuals), int(np.ceil((len(residuals)+1) * 0.95)))
    calibration_radius = float(np.sort(residuals)[rank-1])

    test_rng = np.random.default_rng(seed + 101)
    rows = []
    family_summaries = {}
    for family in ("path", "cycle", "grid"):
        fam = []
        for rep in range(test_repetitions):
            W, edges = _graph(family, test_rng)
            n = W.shape[0]
            nv = max(1, min(n-1, int(round(n * visibility))))
            visible = sorted(test_rng.choice(n, size=nv, replace=False).tolist())
            before = graph_energy(W, visible_nodes=visible)
            node_energy = np.asarray(before["node_energy"])
            visible_set = set(visible)
            candidate_edges = [e for e in edges if e[0] in visible_set and e[1] in visible_set]
            if not candidate_edges:
                decision = {"strategy": "abstain", "index": None, "reason": "no_visible_edges"}
                vals = {"no_spend": 0.0, "random": 0.0, "targeted": 0.0, "adaptive": 0.0}
                rows.append({"family": family, "replicate": rep, "visible_nodes": visible,
                             "budget": float(budget), "random_edge": None, "targeted_edge": None,
                             "adaptive_edge": None, "decision": decision, "outcomes": vals})
                fam.append(rows[-1])
                continue
            feats = np.asarray([_features(W, visible, e) for e in candidate_edges])
            targeted = candidate_edges[int(np.argmax(feats[:, 7]))]
            random_edge = candidate_edges[int(test_rng.integers(0, len(candidate_edges)))]
            means, stds = _predict(model, feats)
            decision = choose_adaptive_action(means, stds, calibration_radius, threshold)
            adaptive_edge = candidate_edges[decision["index"]] if decision["index"] is not None else None

            def outcome(edge):
                if edge is None:
                    return 0.0
                changed = W.copy()
                u, v = edge
                changed[u, v] += budget
                changed[v, u] += budget
                after = graph_energy(changed, visible_nodes=visible)
                return float((before["total_energy"] - after["total_energy"]) /
                             before["total_energy"])

            vals = {
                "no_spend": 0.0,
                "random": outcome(random_edge),
                "targeted": outcome(targeted),
                "adaptive": outcome(adaptive_edge)
            }
            row = {
                "family": family, "replicate": rep,
                "visible_nodes": visible, "budget": float(budget),
                "random_edge": list(random_edge), "targeted_edge": list(targeted),
                "adaptive_edge": None if adaptive_edge is None else list(adaptive_edge),
                "decision": decision, "outcomes": vals
            }
            rows.append(row)
            fam.append(row)
        paired = np.asarray([r["outcomes"]["adaptive"] - r["outcomes"]["random"]
                             for r in fam], dtype=float)
        boot_rng = np.random.default_rng(seed + {"path": 1, "cycle": 2, "grid": 3}[family])
        samples = boot_rng.choice(paired, size=(2000, len(paired)), replace=True).mean(axis=1)
        family_summaries[family] = {
            "n": len(fam),
            "mean_adaptive_reduction": float(np.mean([r["outcomes"]["adaptive"] for r in fam])),
            "mean_targeted_reduction": float(np.mean([r["outcomes"]["targeted"] for r in fam])),
            "mean_random_reduction": float(np.mean([r["outcomes"]["random"] for r in fam])),
            "mean_paired_adaptive_minus_random": float(paired.mean()),
            "paired_bootstrap_95_ci": [float(np.quantile(samples, .025)),
                                       float(np.quantile(samples, .975))],
            "adaptive_win_rate": float(np.mean(paired > 0)),
            "abstention_rate": float(np.mean([r["adaptive_edge"] is None for r in fam]))
        }
    protocol = {
        "protocol": "sno-sri.e3.1-benchmark.v1",
        "families": ["path", "cycle", "grid"],
        "train_graphs_per_family": train_repetitions,
        "test_graphs_per_family": test_repetitions,
        "test_cases": 3 * test_repetitions,
        "policies": ["no_spend", "random", "visible_endpoint_targeted", "adaptive_abstaining"],
        "budget": float(budget), "visibility_fraction": float(visibility),
        "training_seed": int(seed), "test_seed": int(seed + 101),
        "split": "graph-level train/calibration/test; disjoint seeds",
        "information_boundary": "candidate edges and features restricted to edges with both endpoints visible; full graph energy evaluator-only",
        "calibration": "95th percentile of graph-level maximum absolute calibration residual",
        "primary_outcome": "paired adaptive minus random full-energy reduction",
        "authority": "VIEW_ONLY"
    }
    payload = {"protocol": protocol, "rows": rows, "family_summaries": family_summaries}
    return {
        "schema": "sno-sri.e3.1-report.v1",
        **payload,
        "protocol_sha256": _sha(protocol),
        "results_sha256": _sha(rows),
        "report_sha256": _sha(payload),
        "calibration_radius": calibration_radius,
        "training_graph_count": len(train_groups),
        "calibration_graph_count": len(cal_groups),
        "environment": {"python": sys.version.split()[0], "numpy": np.__version__,
                        "platform": platform.platform()},
        "status": "E3.1_SYNTHETIC_CANDIDATE_PENDING_REVIEW",
        "claim_limit": "Synthetic undirected graph benchmark only; no external validity, independent replication, causal mechanism, or production safety claim."
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--train-repetitions", type=int, default=120)
    parser.add_argument("--test-repetitions", type=int, default=200)
    parser.add_argument("--seed", type=int, default=20261228)
    parser.add_argument("--output", default="artifacts/e3.1-benchmark-report.json")
    args = parser.parse_args()
    report = run_e3_1_benchmark(train_repetitions=args.train_repetitions,
                                test_repetitions=args.test_repetitions, seed=args.seed)
    from pathlib import Path
    path = Path(args.output)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2, sort_keys=True, allow_nan=False)+"\n",
                    encoding="utf-8")
    print(json.dumps({"report": str(path), "status": report["status"],
                      "report_sha256": report["report_sha256"],
                      "family_summaries": report["family_summaries"]}, indent=2))


if __name__ == "__main__":
    main()
