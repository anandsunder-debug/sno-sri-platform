"""Reproducible multi-family benchmark candidate for E3 review.

All benchmark families are synthetic undirected graphs. The benchmark is a
candidate E3 protocol execution, not external or production validation.
"""
import hashlib
import json
import platform
import sys

import numpy as np

from .adaptive_blindness import graph_energy
from .errors import ContractError


FAMILIES = ("path", "cycle", "grid")
ARMS = ("no_spend", "targeted_equal_budget", "random_equal_budget")


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _sha(value):
    return hashlib.sha256(_canonical(value).encode("utf-8")).hexdigest()


def _base_edges(family):
    if family == "path":
        n = 16
        return n, [(i, i + 1) for i in range(n - 1)]
    if family == "cycle":
        n = 16
        return n, [(i, i + 1) for i in range(n - 1)] + [(n - 1, 0)]
    if family == "grid":
        side = 4
        edges = []
        for row in range(side):
            for col in range(side):
                node = row * side + col
                if col + 1 < side:
                    edges.append((node, node + 1))
                if row + 1 < side:
                    edges.append((node, node + side))
        return side * side, edges
    raise ContractError("unknown benchmark family")


def _graph(family, rng):
    n, edges = _base_edges(family)
    W = np.zeros((n, n), dtype=float)
    for u, v in edges:
        weight = float(rng.uniform(0.5, 1.5))
        W[u, v] = W[v, u] = weight
    return W, edges


def _bootstrap_ci(values, rng, draws=2000):
    x = np.asarray(values, dtype=float)
    if x.size < 2:
        return [float(x.mean()), float(x.mean())]
    samples = rng.choice(x, size=(draws, x.size), replace=True).mean(axis=1)
    return [float(np.quantile(samples, 0.025)), float(np.quantile(samples, 0.975))]


def run_e3_benchmark(*, repetitions=30, budget=0.25, seed=20261227,
                     visibility_fraction=0.6, bootstrap_draws=2000):
    if isinstance(repetitions, bool) or not isinstance(repetitions, int) or repetitions < 30:
        raise ContractError("E3 candidate benchmark requires at least 30 repetitions per family")
    if not np.isfinite(budget) or budget <= 0:
        raise ContractError("budget must be finite and positive")
    if not np.isfinite(visibility_fraction) or not 0 < visibility_fraction < 1:
        raise ContractError("visibility_fraction must be between zero and one")
    if isinstance(bootstrap_draws, bool) or not isinstance(bootstrap_draws, int) or bootstrap_draws < 500:
        raise ContractError("bootstrap_draws must be an integer >= 500")

    root = np.random.SeedSequence(seed)
    family_sequences = root.spawn(len(FAMILIES))
    rows = []
    family_summaries = {}

    for family, family_seed in zip(FAMILIES, family_sequences):
        rng = np.random.default_rng(family_seed)
        family_rows = []
        for rep in range(repetitions):
            replicate_seed = int(rng.integers(0, 2**32 - 1))
            replicate_rng = np.random.default_rng(replicate_seed)
            W, edges = _graph(family, replicate_rng)
            n = W.shape[0]
            visible_count = max(1, min(n - 1, int(round(n * visibility_fraction))))
            visible = sorted(replicate_rng.choice(n, size=visible_count, replace=False).tolist())
            base = graph_energy(W, visible_nodes=visible)
            node_energy = np.asarray(base["node_energy"])
            visible_set = set(visible)
            targeted = max(edges, key=lambda e: (sum(node_energy[k] for k in e if k in visible_set), -e[0], -e[1]))
            random_edge = edges[int(replicate_rng.integers(0, len(edges)))]

            outcomes = {}
            for arm, edge in (("no_spend", None), ("targeted_equal_budget", targeted),
                              ("random_equal_budget", random_edge)):
                if edge is None:
                    after = base
                    spent = 0.0
                else:
                    changed = W.copy()
                    u, v = edge
                    changed[u, v] += budget
                    changed[v, u] += budget
                    after = graph_energy(changed, visible_nodes=visible)
                    spent = float(budget)
                outcomes[arm] = {
                    "edge": None if edge is None else [int(edge[0]), int(edge[1])],
                    "budget": spent,
                    "full_energy_reduction": float(base["total_energy"] - after["total_energy"]),
                    "visible_energy_reduction": float(base["visible_energy"] - after["visible_energy"]),
                    "coverage_change": float(after["coverage"] - base["coverage"]),
                    "lambda2_change": float(after["lambda2"] - base["lambda2"]),
                    "recovery_time_change": float(after["recovery_time_constant"] - base["recovery_time_constant"]),
                }
            row = {
                "family": family, "replicate": rep,
                "replicate_seed": replicate_seed,
                "visible_nodes": visible,
                "eligible_edge_count": len(edges),
                "arms": outcomes,
                "paired_target_minus_random_full_energy_reduction":
                    outcomes["targeted_equal_budget"]["full_energy_reduction"] -
                    outcomes["random_equal_budget"]["full_energy_reduction"],
            }
            rows.append(row)
            family_rows.append(row)

        paired = [r["paired_target_minus_random_full_energy_reduction"] for r in family_rows]
        ci_rng = np.random.default_rng(np.random.SeedSequence([seed, len(family), 991]))
        family_summaries[family] = {
            "n": len(paired),
            "mean_targeted_full_energy_reduction": float(np.mean([
                r["arms"]["targeted_equal_budget"]["full_energy_reduction"] for r in family_rows])),
            "mean_random_full_energy_reduction": float(np.mean([
                r["arms"]["random_equal_budget"]["full_energy_reduction"] for r in family_rows])),
            "mean_no_spend_full_energy_reduction": float(np.mean([
                r["arms"]["no_spend"]["full_energy_reduction"] for r in family_rows])),
            "mean_paired_target_minus_random": float(np.mean(paired)),
            "paired_difference_bootstrap_95_ci": _bootstrap_ci(paired, ci_rng, bootstrap_draws),
            "targeted_win_rate": float(np.mean(np.asarray(paired) > 0)),
            "mean_targeted_coverage_change": float(np.mean([
                r["arms"]["targeted_equal_budget"]["coverage_change"] for r in family_rows])),
        }

    spec = {
        "protocol": "sno-sri.e3-benchmark.v1",
        "families": list(FAMILIES),
        "nodes_per_family": {"path": 16, "cycle": 16, "grid": 16},
        "repetitions_per_family": repetitions,
        "arms": list(ARMS),
        "budget_per_intervention": float(budget),
        "visibility_fraction": float(visibility_fraction),
        "weight_distribution": "independent Uniform(0.5,1.5) per undirected edge",
        "visibility_sampling": "uniform without replacement per replicate",
        "primary_outcome": "paired targeted minus random full-energy reduction",
        "confidence_interval": "paired percentile bootstrap 95%; fixed bootstrap draw count",
        "held_out_evaluation": True,
        "scope": "synthetic undirected graph benchmark",
    }
    dataset_payload = [{"family": r["family"], "replicate": r["replicate"],
                        "visible_nodes": r["visible_nodes"], "arms": r["arms"]} for r in rows]
    report = {
        "schema": "sno-sri.e3-benchmark-report.v1",
        "protocol": spec,
        "protocol_sha256": _sha(spec),
        "dataset_sha256": _sha(dataset_payload),
        "results_sha256": _sha(rows),
        "environment": {"python": sys.version.split()[0], "numpy": np.__version__,
                        "platform": platform.platform()},
        "environment_sha256": _sha({"python": sys.version.split()[0],
                                     "numpy": np.__version__, "platform": platform.platform()}),
        "seed": int(seed),
        "family_summaries": family_summaries,
        "rows": rows,
        "evidence_stage": "E2_SYNTHETIC_E3_CANDIDATE_BENCHMARK",
        "status": "BENCHMARK_EXECUTED_PENDING_REVIEW",
        "claim_limit": "Synthetic undirected graph benchmark only. Does not establish external validity, independent replication, or causal mechanism.",
        "authority": "VIEW_ONLY",
    }
    return report
