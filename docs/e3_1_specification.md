# E3.1 — Topology-aware adaptive intervention with confidence-based abstention

## Status
Implementation candidate. Synthetic undirected graph evaluation only. No production actuation.

## Baseline preservation
The E3 v1 benchmark implementation and historical report hashes are unchanged. Frozen baseline main commit: `6d07acd4a4b8a1ccbc9fe7ee49728915b079f1b1`; successful CI run #71: `52122404442`. Archived baseline artifact digests: E3 report `sha256:f8f699028bf53299230c67088580de697e445b715bd042322d6f86577181af1e`; Phase A diagnostics `sha256:5900035dd53fe6005b1ec9cd6ece5a33248d89aa408db4027da9d921a187b6af`. E3.1 lives in a separate module and is developed on `research/e3-1-adaptive-abstention`.

## Policy comparison
Four policies are evaluated on the same held-out graph instances: no spend, random equal-budget, frozen E3 visible-endpoint targeted heuristic, and adaptive abstaining selection.

## Information boundary
Training and calibration use graph instances generated from a training seed stream. Evaluation uses a separate seed stream. The split is by whole graph, not by edge. Candidate features use only the visible node set and visible graph structure. Full graph energy is accessed only by the evaluator to calculate outcomes.

## Predictor and uncertainty
A bootstrap ridge ensemble predicts candidate-edge full-energy reduction from structural and candidate features. Calibration uses the 95th percentile of graph-level maximum absolute residuals on a disjoint calibration set. Candidate lower bounds subtract the larger of the calibrated radius and 1.96 ensemble standard deviations. The controller abstains unless the best lower bound exceeds the configured threshold.

This is a conservative empirical selection rule, not a guarantee of 95% conditional coverage or a safety certificate. Calibration assumptions and coverage must be evaluated on held-out data.

## Primary outcome
Paired adaptive minus random full-energy reduction, reported by topology with a paired percentile-bootstrap interval. Also report frozen-targeted performance, adaptive win rate and abstention rate.

## Proposed execution
```bash
python -m sno_sri.e3_1 --train-repetitions 120 --test-repetitions 200 --seed 20261228
```

The 120/200 configuration produces 360 development graphs (288 model-training and 72 graph-level calibration graphs) plus 600 held-out evaluation graphs. CI smoke tests use 30 training and 30 test graphs per family.

## Limitations
The graph families are synthetic, undirected, and fixed at 16 nodes. The energy outcome is defined by the existing linear-diffusion Laplacian model. This experiment does not establish production generalization, independent replication, causal mechanism, directed-service applicability, or production actuation safety.
