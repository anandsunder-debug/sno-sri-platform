"""E3.2 controlled ablation and topology/scale generalization study.

All results are synthetic, evaluator-scored, and VIEW_ONLY. Training is fixed
to E3.1's path/cycle/grid graph distribution. Evaluation includes held-out
random graph families and larger graph sizes. No production actuation.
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
from .e3_1 import _dataset, _fit_ensemble, _predict, _features
from .errors import ContractError

FEATURES = {
    "full": list(range(13)),
    "no_spectral": [i for i in range(13) if i not in (4, 5)],
    "no_resistance": [i for i in range(13) if i != 8],
    "local_only": [0, 1, 2, 3, 9, 10, 11, 12],
    "mean_only": list(range(13)),
    "no_abstention": list(range(13)),
}
VARIANTS = tuple(FEATURES)


def _graph_for_stratum(name, seed):
    """Generate a connected simple graph; deterministic per stratum/replicate."""
    if name.endswith("_24"):
        family, n = name.rsplit("_", 1)
        n = int(n)
    else:
        family, n = name, 16
    rng = np.random.default_rng(seed)
    if family in ("path", "cycle", "grid"):
        if n != 16:
            raise ContractError("in-distribution path/cycle/grid strata are fixed at 16 nodes")
        # Match E3.1 training exactly: fixed topology with independent
        # Uniform(0.5, 1.5) edge weights.
        return _graph(family, rng)[0]
    s = int(rng.integers(0, 2**31 - 1))
    if family == "path":
        graph = nx.path_graph(n)
    elif family == "cycle":
        graph = nx.cycle_graph(n)
    elif family == "grid":
        side = int(np.sqrt(n))
        if side * side != n:
            raise ContractError("grid stratum requires a square node count")
        graph = nx.convert_node_labels_to_integers(nx.grid_2d_graph(side, side))
    elif family == "erdos_renyi":
        graph = nx.gnp_random_graph(n, 0.22, seed=s)
        # Condition on connectedness by adding the minimum number of bridges
        # between disconnected components; preserve the sampled ER edges.
        bridge_rng = np.random.default_rng(s + 1)
        components = [sorted(part) for part in nx.connected_components(graph)]
        while len(components) > 1:
            left = components.pop(0)
            right = components.pop(0)
            graph.add_edge(left[int(bridge_rng.integers(len(left)))],
                           right[int(bridge_rng.integers(len(right)))])
            components = [sorted(part) for part in nx.connected_components(graph)]
    elif family == "watts_strogatz":
        graph = nx.connected_watts_strogatz_graph(n, 4, 0.25, tries=100, seed=s)
    elif family == "barabasi_albert":
        graph = nx.barabasi_albert_graph(n, 2, seed=s)
    else:
        raise ContractError(f"unknown evaluation stratum: {name}")
    # Keep the training edge-weight law fixed while changing only topology
    # and/or graph size: independent Uniform(0.5, 1.5) weights.
    W = nx.to_numpy_array(graph, nodelist=range(n), dtype=float)
    for u, v in zip(*np.triu_indices(n, 1)):
        if W[u, v] > 0:
            weight = float(rng.uniform(0.5, 1.5))
            W[u, v] = W[v, u] = weight
    return W


def _bootstrap_ci(values, seed, draws=2000):
    values = np.asarray(values, dtype=float)
    if len(values) == 0:
        return [None, None]
    rng = np.random.default_rng(seed)
    samples = rng.choice(values, size=(draws, len(values)), replace=True).mean(axis=1)
    return [float(np.quantile(samples, 0.025)), float(np.quantile(samples, 0.975))]


def _fit_variants(groups, seed):
    order = np.random.default_rng(seed + 17).permutation(len(groups))
    ncal = max(30, int(round(0.2 * len(groups))))
    cal = [groups[i] for i in order[:ncal]]
    train = [groups[i] for i in order[ncal:]]
    Xtrain = np.concatenate([g[0] for g in train])
    ytrain = np.concatenate([g[1] for g in train])
    fitted = {}
    for offset, name in enumerate(VARIANTS):
        cols = FEATURES[name]
        model = _fit_ensemble(Xtrain[:, cols], ytrain, seed + 29 + offset)
        residuals = []
        for gx, gy in cal:
            pred, _ = _predict(model, gx[:, cols])
            residuals.append(float(np.max(np.abs(gy - pred))))
        rank = min(len(residuals), int(np.ceil((len(residuals) + 1) * 0.95)))
        fitted[name] = {"model": model, "radius": float(np.sort(residuals)[rank - 1]),
                        "columns": cols}
    return fitted, len(train), len(cal)


def _decide(name, model_record, feats):
    cols = model_record["columns"]
    means, stds = _predict(model_record["model"], feats[:, cols])
    if name == "mean_only":
        stds = np.zeros_like(stds)
    if name == "no_abstention":
        idx = int(np.argmax(means))
        return idx, {"strategy": "targeted", "reason": "abstention_disabled",
                     "predicted_benefit": float(means[idx])}
    radius = model_record["radius"]
    lower = means - np.maximum(radius, 1.96 * stds)
    idx = int(np.argmax(lower))
    if lower[idx] <= 0:
        return None, {"strategy": "abstain", "reason": "lower_bound_below_zero",
                      "best_lower_bound": float(lower[idx])}
    return idx, {"strategy": "targeted", "lower_bound": float(lower[idx]),
                 "predicted_benefit": float(means[idx])}


def run_e3_2(*, train_repetitions=120, test_repetitions=80,
             budget=0.25, seed=20261229, visibility=0.6):
    if train_repetitions < 30 or test_repetitions < 30:
        raise ContractError("training and test repetitions must each be >= 30")
    if not np.isfinite(budget) or budget <= 0 or not 0 < visibility < 1:
        raise ContractError("budget must be positive and visibility must be in (0,1)")
    _, _, groups = _dataset(train_repetitions, seed, budget, visibility)
    fitted, ntrain, ncal = _fit_variants(groups, seed)
    strata = ["path", "cycle", "grid", "erdos_renyi", "watts_strogatz",
              "barabasi_albert", "erdos_renyi_24", "watts_strogatz_24",
              "barabasi_albert_24"]
    rows = []
    summaries = {}
    for stratum_index, stratum in enumerate(strata):
        stratum_rows = []
        for rep in range(test_repetitions):
            graph_seed = seed + 100003 * (stratum_index + 1) + rep
            W = _graph_for_stratum(stratum, graph_seed)
            n = W.shape[0]
            rng = np.random.default_rng(graph_seed + 1)
            nv = max(1, min(n - 1, int(round(n * visibility))))
            visible = sorted(rng.choice(n, size=nv, replace=False).tolist())
            visible_set = set(visible)
            edges = [(i, j) for i in range(n) for j in range(i + 1, n) if W[i, j] > 0]
            candidates = [e for e in edges if e[0] in visible_set and e[1] in visible_set]
            before = graph_energy(W, visible_nodes=visible)
            if not candidates:
                row = {"stratum": stratum, "replicate": rep, "node_count": n,
                       "visible_nodes": visible, "random": 0.0, "targeted": 0.0,
                       "variants": {v: {"outcome": 0.0, "abstained": True} for v in VARIANTS}}
                rows.append(row)
                stratum_rows.append(row)
                continue
            feats = np.asarray([_features(W, visible, e) for e in candidates])
            random_edge = candidates[int(rng.integers(0, len(candidates)))]
            targeted_edge = candidates[int(np.argmax(feats[:, 7]))]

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

            variant_results = {}
            for name in VARIANTS:
                idx, decision = _decide(name, fitted[name], feats)
                edge = None if idx is None else candidates[idx]
                variant_results[name] = {
                    "outcome": outcome(edge), "abstained": edge is None,
                    "decision": decision,
                    "edge": None if edge is None else list(edge),
                }
            row = {
                "stratum": stratum, "replicate": rep, "node_count": n,
                "visible_nodes": visible, "random": outcome(random_edge),
                "targeted": outcome(targeted_edge), "variants": variant_results,
            }
            rows.append(row)
            stratum_rows.append(row)
        summaries[stratum] = {}
        random_values = np.asarray([r["random"] for r in stratum_rows])
        for name in VARIANTS:
            vals = np.asarray([r["variants"][name]["outcome"] for r in stratum_rows])
            paired = vals - random_values
            summaries[stratum][name] = {
                "n": len(stratum_rows),
                "mean_reduction": float(vals.mean()),
                "mean_paired_minus_random": float(paired.mean()),
                "paired_bootstrap_95_ci": _bootstrap_ci(
                    paired, seed + stratum_index * 100 + VARIANTS.index(name)),
                "win_rate_vs_random": float(np.mean(paired > 0)),
                "abstention_rate": float(np.mean(
                    [r["variants"][name]["abstained"] for r in stratum_rows])),
            }
        full = np.asarray([r["variants"]["full"]["outcome"] for r in stratum_rows])
        summaries[stratum]["ablation_delta_vs_full"] = {
            name: {
                "mean": float(np.mean(np.asarray([r["variants"][name]["outcome"] for r in stratum_rows])
                                      - full)),
                "paired_bootstrap_95_ci": _bootstrap_ci(
                    np.asarray([r["variants"][name]["outcome"] for r in stratum_rows]) - full,
                    seed + 5000 + stratum_index * 100 + VARIANTS.index(name)),
            } for name in VARIANTS if name != "full"
        }

    protocol = {
        "protocol": "sno-sri.e3.2-controlled-ablation-generalization.v1",
        "training_distribution": ["path", "cycle", "grid"],
        "evaluation_strata": strata,
        "in_distribution": ["path", "cycle", "grid"],
        "topology_ood": ["erdos_renyi", "watts_strogatz", "barabasi_albert"],
        "scale_ood": ["erdos_renyi_24", "watts_strogatz_24", "barabasi_albert_24"],
        "training_repetitions_per_family": train_repetitions,
        "test_repetitions_per_stratum": test_repetitions,
        "training_seed": int(seed), "evaluation_seed_scheme": "seed + 100003*(stratum_index+1) + replicate",
        "budget": float(budget), "visibility_fraction": float(visibility),
        "feature_ablation_columns": FEATURES,
        "variants": list(VARIANTS),
        "controls": ["same held-out graph, visible set, random edge and budget across variants",
                     "graph-level train/calibration/test separation",
                     "evaluator-only full-graph energy"],
        "primary_outcome": "paired variant minus random relative full-energy reduction",
        "authority": "VIEW_ONLY",
    }
    payload = {"protocol": protocol, "rows": rows, "summaries": summaries}
    return {
        "schema": "sno-sri.e3.2-report.v1", **payload,
        "protocol_sha256": _sha(protocol), "results_sha256": _sha(rows),
        "report_sha256": _sha(payload), "training_graph_count": ntrain,
        "calibration_graph_count": ncal,
        "environment": {"python": sys.version.split()[0], "numpy": np.__version__,
                        "networkx": nx.__version__, "platform": platform.platform()},
        "status": "E3.2_SYNTHETIC_CONTROLLED_STUDY_PENDING_REVIEW",
        "claim_limit": "Synthetic connected undirected graph study only; no independent replication, causal mechanism, directed-service validity or production safety claim.",
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--train-repetitions", type=int, default=120)
    parser.add_argument("--test-repetitions", type=int, default=80)
    parser.add_argument("--seed", type=int, default=20261229)
    parser.add_argument("--output", default="artifacts/e3.2-ablation-generalization-report.json")
    args = parser.parse_args()
    report = run_e3_2(train_repetitions=args.train_repetitions,
                      test_repetitions=args.test_repetitions, seed=args.seed)
    from pathlib import Path
    path = Path(args.output)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n",
                    encoding="utf-8")
    print(json.dumps({"report": str(path), "status": report["status"],
                      "report_sha256": report["report_sha256"],
                      "strata": list(report["summaries"])}, indent=2))


if __name__ == "__main__":
    main()
