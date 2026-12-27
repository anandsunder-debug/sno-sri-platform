# E3.3–E3.7 Validation Programme and Evidence Gates

## Scope and status

This programme separates synthetic benchmark evidence from external and operational validation. All synthetic runners are VIEW_ONLY: they do not call production systems or perform infrastructure changes.

| Gate | Purpose | Executable now? | Evidence required to pass |
|---|---|---|---|
| E3.3 | Calibration and selective risk | Yes, synthetic | Risk/coverage results, calibration diagnostics, cost sensitivity and review |
| E3.4 | Real infrastructure validation | No, data blocked | Anonymized dependency/telemetry dataset, data dictionary, provenance, incident/fault labels and pre-registered outcomes |
| E3.5 | Independent replication | No, independence blocked | Independent team or separately maintained implementation reproduces frozen protocol and reports deviations |
| E3.6 | Comparative graph baselines | Yes, synthetic | Matched-view comparison against established graph metrics; results by topology |
| E3.7 | Prospective operational trial | No, operational authorization blocked | Shadow-mode deployment, operator review, safety case, approved telemetry access and prospective outcome capture |

A successful local/CI execution is not a scientific pass by itself. Results remain pending review until artifacts, assumptions and limitations are inspected.

## E3.3 — Calibration and selective risk

### Question
Does the calibrated abstention policy reduce decision risk as recommendation coverage changes?

### Synthetic protocol
- Train on path, cycle and grid graph families.
- Split by complete graph into training and calibration sets; test uses a disjoint seed stream.
- Fit the E3.1 bootstrap ridge ensemble.
- Calibrate a simultaneous graph-level interval using the 95th percentile of each calibration graph's maximum absolute candidate residual.
- Evaluate multipliers 0, 0.5, 1, 1.5 and 2 on held-out graphs.
- Report simultaneous graph coverage, pooled candidate point coverage, recommendation coverage, false-positive rate, false-negative rate, composite decision risk and bootstrap intervals by topology.
- The full-graph outcome is evaluator-only.

### Operational interpretation boundary
The false-positive label is defined relative to a matched random candidate; the false-negative label is defined relative to the oracle-best candidate. These are benchmark-specific comparative labels, not incident probabilities. The composite risk is unweighted and is not a safety guarantee. Before operational use, cost weights must be elicited from operators and validated against actual intervention consequences.

## E3.6 — Comparative structural baselines

### Question
Does the intervention-selection policy add value relative to established graph measures when all candidate scores are computed from the same visible induced subgraph?

### Policies
- Random candidate.
- Maximum effective resistance.
- Maximum increase in algebraic connectivity under the same edge-weight budget.
- Maximum edge betweenness.
- Maximum endpoint-degree sum.
- Maximum local endpoint-energy proxy.
- Learned SRI adaptive policy with graph-level calibration and explicit abstention, trained on the path/cycle/grid training distribution and evaluated on the same held-out cases as the graph-metric baselines.

All structural scores are computed on the visible induced subgraph. The full-graph energy reduction is evaluator-only. Comparisons use matched graph, visible set and equal intervention budget, with paired bootstrap intervals reported separately for each graph family.

This is a synthetic baseline comparison, not proof of superiority over all resilience methods. The learned SRI policy is now included in the same E3.6 held-out cases; this direct comparison is necessary because an effective-resistance-only heuristic was strong in the initial baseline-only execution. E3.6 should be extended with graph families, directed/multilayer models and scale regimes before broad claims.

## E3.4 — Real infrastructure validation: blocked pending data

Required input package:
1. Anonymized time-bounded service dependency graph, including stable pseudonymous component IDs.
2. Edge semantics (call, queue, shared dependency, deployment or network relation), direction, timestamp and confidence/provenance.
3. Operational telemetry aligned to the graph window (latency, throughput, errors, saturation and availability).
4. Incident and controlled-fault records with start/end, affected services, severity and known confounders.
5. Change/intervention history and measurable outcomes.
6. Data dictionary, collection coverage, missingness and privacy approval.

Pre-registration must specify graph construction, time windows, failure labels, baselines, train/test split by time and service, leakage controls, primary outcomes and acceptance criteria. No production dataset is present in this repository execution; synthetic results must not be relabelled as real-world validation.

## E3.5 — Independent replication: blocked pending independent party

A replication package must freeze the protocol, commit SHA, dependency lock, random seeds, expected schemas, artifact hashes and exact commands. An independent team must run the package in a separately controlled environment, record software/hardware versions, reproduce the primary estimates and confidence intervals, and document deviations. A rerun by the same author using the same implementation is reproducibility, not independent replication.

## E3.7 — Prospective operational trial: blocked pending authorization

Minimum design:
1. Begin in shadow mode; recommendations are logged but never executed automatically.
2. Establish an operator-approved intervention catalogue and change-control process.
3. Define stop conditions, rollback, incident escalation and data-retention rules.
4. Capture recommendation, abstention, operator decision, intervention, outcome and counterfactual rationale in an immutable audit trail.
5. Compare prospective outcomes against a pre-specified baseline, accounting for workload and incident severity.
6. Require safety, security, privacy and operational approval before any actuation.

No trial is claimed or initiated by this code. Production action authority remains disabled.

## Reproducibility commands

```bash
python -m sno_sri.e3_3_6 --study both --train-repetitions 80 --test-repetitions 100 --seed 20261230
```

Outputs:
- `artifacts/e3.3-selective-risk-report.json`
- `artifacts/e3.6-comparative-baselines-report.json`

## Claim limits

The E3.3 and E3.6 runners use synthetic connected undirected graphs and the existing linear-diffusion graph-energy evaluator. They do not establish production validity, directed-service correctness, causal effects, intervention safety, independent replication or an operational SLO benefit.
