"""Phase A decision-level diagnostics for the frozen E3 candidate benchmark.

This module reconstructs the benchmark's RNG stream without changing the
original benchmark implementation or consuming draws in its execution path.
"""
import csv
import hashlib
import json
from pathlib import Path

import numpy as np

from .adaptive_blindness import graph_energy
from .benchmark import FAMILIES, _base_edges, _graph, run_e3_benchmark
from .reproducibility import NORMALIZATION_DECIMALS, normalized_sha256


BASELINE = {
    "commit": "7182d9839dd30896faa0e458155498532b151546",
    "run_id": "52117402859",
    "seed": 20261227,
    "repetitions_per_family": 30,
    "protocol_sha256": "d772f9c06f6a5ab3d59175938575202128c1cd4fd077be1312c8b71e8e0f7d3e",
    "dataset_sha256": "df44bbabea60a9892b2ae8b7b94d0c52d185d5cf14886672e89b7525667600f6",
    "results_sha256": "83f1146e20fa13c44188e74f47f77e5b5e6f343fbc2bb1501e7d42eb5a3814cf",
    "normalized_dataset_sha256": "ddf48764ebb9c41d4c42fc43ec53bdc6b185d41d6c7ce8b2e30416986d1e180c",
    "normalized_results_sha256": "1a18f406ea352c6ee6edfc2a5819d800d8a06a04e5fc537b8fe816433285c9ec",
    "normalization_decimals": 10,
}


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _sha(value):
    return hashlib.sha256(_canonical(value).encode("utf-8")).hexdigest()


def build_decision_traces(report):
    """Recreate original random stream and attach explainable decision traces."""
    seed = int(report["seed"])
    repetitions = int(report["protocol"]["repetitions_per_family"])
    budget = float(report["protocol"]["budget_per_intervention"])
    visibility_fraction = float(report["protocol"]["visibility_fraction"])
    root = np.random.SeedSequence(seed)
    family_sequences = root.spawn(len(FAMILIES))
    traces = []

    for family, family_seed in zip(FAMILIES, family_sequences):
        family_rng = np.random.default_rng(family_seed)
        for rep in range(repetitions):
            replicate_seed = int(family_rng.integers(0, 2**32 - 1))
            replicate_rng = np.random.default_rng(replicate_seed)
            W, edges = _graph(family, replicate_rng)
            n = W.shape[0]
            visible_count = max(1, min(n - 1, int(round(n * visibility_fraction))))
            visible = sorted(replicate_rng.choice(n, size=visible_count, replace=False).tolist())
            base = graph_energy(W, visible_nodes=visible)
            node_energy = np.asarray(base["node_energy"], dtype=float)
            visible_set = set(visible)
            scores = {
                tuple(edge): float(sum(node_energy[k] for k in edge if k in visible_set))
                for edge in edges
            }
            targeted = max(edges, key=lambda e: (scores[tuple(e)], -e[0], -e[1]))
            random_edge = edges[int(replicate_rng.integers(0, len(edges)))]
            original = report["rows"][len(traces)]
            if original["family"] != family or original["replicate"] != rep:
                raise ValueError("baseline row order does not match reconstructed RNG stream")
            if original["replicate_seed"] != replicate_seed or original["visible_nodes"] != visible:
                raise ValueError("reconstructed random stream does not match baseline replicate")
            if original["arms"]["targeted_equal_budget"]["edge"] != list(targeted):
                raise ValueError("reconstructed targeted edge does not match frozen benchmark")
            if original["arms"]["random_equal_budget"]["edge"] != list(random_edge):
                raise ValueError("reconstructed random edge does not match frozen benchmark")

            traces.append({
                "family": family,
                "replicate": rep,
                "replicate_seed": replicate_seed,
                "node_count": n,
                "visible_nodes": visible,
                "hidden_nodes": base["hidden_nodes"],
                "node_energy": [float(x) for x in node_energy],
                "eligible_edges": [[int(u), int(v)] for u, v in edges],
                "eligible_edge_count": len(edges),
                "edge_selection_scores": [
                    {"edge": [int(u), int(v)], "visible_endpoint_energy_score": scores[(u, v)]}
                    for u, v in edges
                ],
                "targeted_selected_edge": list(targeted),
                "targeted_selection_score": scores[tuple(targeted)],
                "random_selected_edge": list(random_edge),
                "intervention_budget_each": budget,
                "targeted_full_energy_reduction": original["arms"]["targeted_equal_budget"]["full_energy_reduction"],
                "random_full_energy_reduction": original["arms"]["random_equal_budget"]["full_energy_reduction"],
                "paired_target_minus_random": original["paired_target_minus_random_full_energy_reduction"],
                "targeted_visible_energy_reduction": original["arms"]["targeted_equal_budget"]["visible_energy_reduction"],
                "random_visible_energy_reduction": original["arms"]["random_equal_budget"]["visible_energy_reduction"],
                "base_global_energy": base["total_energy"],
                "authority": "VIEW_ONLY",
            })
    return traces


def _summarize(traces):
    result = {}
    for family in FAMILIES:
        rows = [r for r in traces if r["family"] == family]
        paired = np.asarray([r["paired_target_minus_random"] for r in rows], dtype=float)
        scores = np.asarray([r["targeted_selection_score"] for r in rows], dtype=float)
        result[family] = {
            "n": len(rows),
            "mean_paired_target_minus_random": float(paired.mean()),
            "targeted_win_rate": float(np.mean(paired > 0)),
            "targeted_wins": int(np.sum(paired > 0)),
            "ties": int(np.sum(paired == 0)),
            "random_wins": int(np.sum(paired < 0)),
            "mean_targeted_selection_score": float(scores.mean()),
            "mean_targeted_global_energy_reduction": float(np.mean([r["targeted_full_energy_reduction"] for r in rows])),
            "mean_random_global_energy_reduction": float(np.mean([r["random_full_energy_reduction"] for r in rows])),
            "targeted_budget_mean": float(np.mean([r["intervention_budget_each"] for r in rows])),
            "random_budget_mean": float(np.mean([r["intervention_budget_each"] for r in rows])),
        }
    return result


def run_phase_a(output_dir="artifacts/phase-a"):
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    report = run_e3_benchmark(repetitions=30, seed=BASELINE["seed"])
    traces = build_decision_traces(report)

    hashes = {
        "protocol_sha256": report["protocol_sha256"],
        "dataset_sha256": report["dataset_sha256"],
        "results_sha256": report["results_sha256"],
    }
    dataset_payload = [
        {"family": r["family"], "replicate": r["replicate"],
         "visible_nodes": r["visible_nodes"], "arms": r["arms"]}
        for r in report["rows"]
    ]
    normalized_hashes = {
        "normalized_dataset_sha256": normalized_sha256(
            dataset_payload, BASELINE["normalization_decimals"]),
        "normalized_results_sha256": normalized_sha256(
            report["rows"], BASELINE["normalization_decimals"]),
    }
    raw_hash_match = all(hashes[k] == BASELINE[k] for k in hashes)
    normalized_hash_match = all(
        normalized_hashes[k] == BASELINE[k] for k in normalized_hashes
    )
    hash_match = (hashes["protocol_sha256"] == BASELINE["protocol_sha256"]
                  and normalized_hash_match)
    manifest = {
        "baseline": BASELINE,
        "reproduced_raw": hashes,
        "reproduced_normalized": normalized_hashes,
        "raw_hash_match": raw_hash_match,
        "normalized_hash_match": normalized_hash_match,
        "normalization": {
            "method": "recursive decimal rounding of finite float leaves",
            "decimals": NORMALIZATION_DECIMALS,
            "raw_hashes_preserved": True,
            "discrete_decisions_checked_exactly": True,
        },
        "hash_match": hash_match,
        "environment": report["environment"],
        "environment_sha256": report["environment_sha256"],
        "experiment_count": len(traces),
        "trace_sha256": _sha(traces),
        "original_benchmark_source_unchanged_by_design": True,
        "authority": "VIEW_ONLY",
    }
    summary = _summarize(traces)
    diagnostics = {
        "schema": "sno-sri.phase-a-diagnostics.v1",
        "status": "BASELINE_NUMERICALLY_REPRODUCED" if hash_match else "BASELINE_REPRODUCTION_MISMATCH",
        "completion": {
            "baseline_hash_match": hash_match,\n            "raw_hash_match": raw_hash_match,\n            "normalized_hash_match": normalized_hash_match,
            "experiment_count": len(traces),
            "expected_experiment_count": 90,
            "decision_trace_count": len(traces),
            "all_decisions_reconstructed": True,
            "targeted_random_budget_parity": all(
                r["intervention_budget_each"] == 0.25 for r in traces
            ),
            "held_out_evaluation_verified": False,
            "external_review_complete": False,
        },
        "family_diagnostics": summary,
        "interpretation_limit": (
            "Decision traces explain the implemented synthetic heuristic only. "
            "They do not establish causal mechanism, external validity, or production performance."
        ),
        "authority": "VIEW_ONLY",
    }

    (out / "baseline_manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (out / "reproduction_report.json").write_text(json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
    (out / "decision_traces.jsonl").write_text("".join(_canonical(r) + "\n" for r in traces), encoding="utf-8")
    with (out / "replicate_results.csv").open("w", newline="", encoding="utf-8") as handle:
        fields = ["family", "replicate", "replicate_seed", "targeted_selected_edge",
                  "random_selected_edge", "targeted_selection_score", "targeted_full_energy_reduction",
                  "random_full_energy_reduction", "paired_target_minus_random", "intervention_budget_each"]
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for r in traces:
            writer.writerow({key: (json.dumps(r[key]) if key in ("targeted_selected_edge", "random_selected_edge") else r[key]) for key in fields})
    (out / "phase_a_diagnostics.json").write_text(json.dumps(diagnostics, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    if len(traces) != 90:
        raise AssertionError(f"expected 90 decision traces, got {len(traces)}")
    if not hash_match:
        raise AssertionError(f"baseline hash mismatch: {hashes}")
    return manifest, diagnostics, traces


if __name__ == "__main__":
    run_phase_a()
