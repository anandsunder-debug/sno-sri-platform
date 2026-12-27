# E3–E5 evidence advancement protocol

## Purpose and status

This protocol defines the evidence package required before the SNO–SRI research programme can claim benchmark validation (E3), independent replication (E4), or causal mechanism validation (E5).

The current repository has E1 software-conformance evidence and E2 synthetic internal demonstrations. The evidence-gate API is a completeness checker only. A complete package is marked `SUBMISSION_COMPLETE_PENDING_EXTERNAL_REVIEW`; no API response awards an evidence stage.

## E3 — benchmark validation

### Research question

Does the predeclared visibility-aware edge-selection rule outperform no-spend and random equal-budget baselines on held-out graph families under a fixed intervention budget?

### Required design

- Freeze the hypothesis, model version, algorithm, benchmark families, workload generation, metrics, exclusion rules and analysis before running the held-out evaluation.
- Include at least three structurally distinct graph families. The current gate uses three families and 30 repetitions as minimum package-completeness checks; these are administrative floors, not a statistical power justification.
- Include no-spend and random equal-budget baselines alongside the candidate policy.
- Hold total intervention budget, eligible-edge set, graph size, visibility fraction and workload constant within matched comparisons.
- Report per-run outcomes, distributions, effect sizes, uncertainty intervals, missingness, failures and all seeds.
- Include ablations and sensitivity analysis for graph size, topology, visibility fraction, noise, and budget.
- Keep a final held-out set out of tuning and model selection.
- Preregister primary and secondary metrics, stopping rules and multiplicity handling.

### Required artifacts

Benchmark specification, dataset/workload hashes, candidate and baseline result hashes, environment manifest, metrics, benchmark-family identifiers, repetition count and held-out declaration.

### Interpretation

E3 requires benchmark results, not merely successful unit tests or a complete metadata package. The benchmark must be independently reviewed for construct validity, baseline fairness, workload representativeness, statistical power and leakage.


## Executable E3 candidate benchmark

The repository now includes `src/sno_sri/benchmark.py`, exposed through
`POST /v1/benchmarks/e3/run` and runnable in CI with:

```bash
python examples/run_e3_benchmark.py --repetitions 30 --seed 20261227
```

The current candidate benchmark evaluates three 16-node synthetic connected,
undirected graph families: path, cycle and 4x4 grid. Each replicate samples
positive edge weights from Uniform(0.5, 1.5), samples a visible-node subset,
and compares three arms on the same generated graph:

1. No-spend control.
2. Visibility-aware targeted edge upgrade.
3. Random equal-budget edge upgrade.

The primary outcome is the paired difference in full-graph energy reduction
(targeted minus random). The report also records visible-energy reduction,
coverage change, algebraic-connectivity change, recovery-time-constant change,
per-replicate seeds, edge selections, budget, protocol hash, dataset hash,
result hash and execution environment. A paired percentile-bootstrap 95%
interval is reported per family. The benchmark is deterministic for a fixed
seed and protocol.

CI now executes 30 replicates per family and uploads
`e3-benchmark-report.json` as the `e3-benchmark-report` artifact for 90 days.
The report is a synthetic benchmark artifact and remains
`BENCHMARK_EXECUTED_PENDING_REVIEW`.

### Limits of this benchmark

The current graph families are deliberately simple synthetic structures. The
benchmark does not include service workloads, queueing, directed coupling,
nonlinear overload, time-varying failures, operational intervention costs or
real middleware telemetry. The targeted policy is a visible-node-energy
heuristic, not a validated SNO controller. Therefore, this benchmark is an
executable candidate toward E3, not proof that E3 has been achieved. A reviewer
must assess construct validity, baseline fairness, benchmark diversity,
statistical power, held-out design and domain relevance. Independent external
benchmark families and operationally meaningful workload traces remain future
requirements.

## E4 — independent replication

E4 asks whether a separate team can reproduce the stated scientific finding, not merely rerun the original code.

### Required design

- Identify an independent implementer who did not author the original implementation.
- Provide a stable protocol, equations, data dictionary, workload-generation specification, dependency lock/environment and expected output schema.
- Require independent implementation or a sufficiently independent execution path, plus separately collected/generated data.
- Freeze the hypothesis and primary analysis; disclose deviations.
- Compare effect direction, magnitude and uncertainty against predeclared equivalence/tolerance criteria.
- Preserve all failures and deviations; do not select only successful seeds or environments.

### Required artifacts

Independent implementer identity/attestation, independent code hash, independently collected dataset hash, replication report hash, same-hypothesis declaration and data-collection declaration.

A second run of the same source code by the original team is computational reproduction, not independent replication.

## E5 — causal mechanism validation

E5 requires evidence that the proposed mechanism, not a correlated proxy or confounder, causes the measured outcome under a clearly bounded intervention.

### Required design

- State a causal estimand and primary outcome before data collection.
- Use randomized assignment at the correct unit (for example, graph, cluster or run) where feasible; document allocation concealment and interference/carry-over risks.
- Define treatment, control, sham/placebo and manipulation checks.
- Include negative controls and predeclared falsification tests.
- Specify confounding assumptions, measurement validity, missing-data handling, stopping rules and sensitivity analyses.
- Measure both intended mechanism variables and downstream outcomes; test whether the proposed mediator changes as predicted.
- Use synthetic experiments or an isolated testbed. Production actuation is explicitly out of scope for this research gate.
- Have an independent group audit the protocol and analysis before any causal claim.

### Required artifacts

Preregistration hash, randomized-assignment declaration, treatment/control definitions, primary outcome, manipulation check, negative controls, falsification tests, causal estimand, confounding strategy and evaluation-scope declaration.

Passing the software gate does not validate randomization, exclusion restrictions, measurement assumptions, causal identification or mechanism mediation. Those require expert review and actual data.

## Evidence gate API

`POST /v1/evidence/gate`

Example:

```json
{
  "stage": "E3",
  "package": {
    "benchmark_spec_sha256": "<64-char-lowercase-sha256>",
    "dataset_sha256": "<64-char-lowercase-sha256>",
    "workload_sha256": "<64-char-lowercase-sha256>",
    "candidate_results_sha256": "<64-char-lowercase-sha256>",
    "baseline_results_sha256": "<64-char-lowercase-sha256>",
    "environment_sha256": "<64-char-lowercase-sha256>",
    "metrics": ["full_energy_reduction", "coverage"],
    "benchmark_families": ["path", "cycle", "grid"],
    "repetitions": 30,
    "held_out_evaluation": true
  }
}
```

The API reports missing/invalid fields and whether the submission is structurally complete. It never sets `stage_awarded=true`. For E4/E5, the package must additionally include the fields described above. E5 is limited to `synthetic` or `isolated_testbed`; production actuation is rejected.

## Current engineering status

| Capability | Status |
|---|---|
| E1 automated software conformance | Demonstrated by CI |
| E2 synthetic internal demonstrations | Implemented; limited |
| E3 benchmark runner | Implemented; CI execution and artifact review pending |
| E3 package completeness gate | Implemented |
| E4 independent replication protocol | Specified; no independent replication yet |
| E4 package completeness gate | Implemented |
| E5 causal protocol | Specified; no causal experiment completed |
| E5 package completeness gate | Implemented |
| Production actuation | Not implemented / not authorized |

## Reproducibility and reporting requirements

Every experiment report must identify source commit, protocol version, input and output hashes, random seeds, dependency/environment versions, hardware/OS where relevant, exact commands, raw per-run results and all deviations. Retain intermediate outputs when stochastic or nondeterministic steps cannot be reconstructed.

The protocol follows established reproducibility guidance emphasizing complete data, methods and computational-environment disclosure, and distinguishes repeating an analysis on the same data from replication on newly obtained data.

## References

- National Academies, *Reproducibility and Replicability in Science* (2019), computational reproducibility recommendations: https://www.ncbi.nlm.nih.gov/books/NBK547542/
- National Academies, definitions of reproducibility and replicability: https://www.ncbi.nlm.nih.gov/books/NBK547531/
- ACM SIGSOFT Empirical Standards, replication guidance: https://www2.sigsoft.org/EmpiricalStandards/docs/standards
- Nature Methods, reproducibility standards for computational research: https://www.nature.com/articles/s41592-021-01256-7
