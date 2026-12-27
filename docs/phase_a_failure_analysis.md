# Phase A — Baseline Reproduction and Failure Diagnosis

## Status

This document defines the Phase A diagnostic procedure. Results are populated
by the Phase A CI artifact; no completion claim is made until all completion
criteria pass.

## Frozen reference

- Repository: `anandsunder-debug/sno-sri-platform`
- Baseline commit: `7182d9839dd30896faa0e458155498532b151546`
- CI run: `52117402859`
- Seed: `20261227`
- Graph families: path, cycle, 4x4 grid
- Repetitions: 30 per family (90 total)
- Intervention budget: 0.25
- Visibility fraction: 0.6
- Primary outcome: paired targeted minus random full-energy reduction

The original `src/sno_sri/benchmark.py` and original E3 candidate benchmark
semantics are intentionally left unchanged.

## Reproduction and instrumentation

`src/sno_sri/phase_a_diagnostics.py` calls the frozen benchmark, recreates
its family and replicate random-number streams, and verifies that each
reconstructed replicate seed, visible-node set, targeted edge and random edge
match the original benchmark output. A mismatch fails closed.

For each replicate, the trace records the eligible edge set, visible and
hidden nodes, node energies, visible-endpoint selection score for every
eligible edge, selected targeted and random edges, equal intervention budget,
and paired global-energy outcomes. The trace reconstruction does not add
random draws to the original benchmark path.

## Diagnostic questions

1. Does visible-endpoint energy scoring favor edges that are locally salient
   but weakly aligned with the full-graph energy objective?
2. How do selected-edge positions differ between path, cycle and grid graphs?
3. How sensitive are choices to the sampled visible-node set?
4. Do edge-selection scores explain the observed targeted-versus-random
   outcome differences?
5. Are targeted and random intervention budgets identical in every replicate?

## Initial reference results (Run #53)

| Family | Mean paired target − random | 95% bootstrap interval | Targeted win rate |
|---|---:|---:|---:|
| Path | -0.1010899 | [-0.1815980, -0.0169554] | 0.30 |
| Cycle | 0.0371785 | [-0.0048551, 0.0802683] | 0.6667 |
| Grid | -0.0010103 | [-0.0076620, 0.0062343] | 0.40 |

These are the original Run #53 results, not newly reproduced results. The
Phase A report must separately state whether the new reproduction hashes
match the frozen reference.

## Interpretation constraints

- A successful reproduction establishes computational repeatability of this
  synthetic benchmark, not E3 validation.
- The visible-endpoint score is a heuristic; it is not a proven estimator of
  global marginal energy reduction.
- A path-graph failure diagnosis must cite individual decision traces and
  objective changes, not just aggregate means.
- The current benchmark's `held_out_evaluation=true` field is metadata only.
  No actual held-out partition is implemented by Phase A.
- No production telemetry, directed dependencies, operational workload,
  causal intervention or production actuation is included.

## Phase A completion gate

Phase A is complete only when:
1. Baseline source, commit, artifact and configuration are preserved.
2. All 90 runs are reproduced and frozen protocol, dataset and result hashes
   match the Run #53 reference.
3. All 90 decision traces are reconstructed and validated against the
   original selected edges, replicate seeds and visible-node sets.
4. Targeted and random budgets match in every replicate.
5. Path failure is explained using trace-level examples; cycle and grid are
   also analyzed.
6. Existing tests, Phase A tests and deterministic rerun checks pass.
7. A final report records hashes, deviations, limitations and recommendations.

Any failed or unverified item leaves Phase A incomplete. No evidence stage is
awarded by this engineering gate.


## Numerical reproducibility investigation and resolution

Run #61 confirmed that the protocol hash, replicate seeds, visible-node sets,
and selected edges remain stable, while raw dataset and result hashes differ.
Artifact-level comparison of Run #53 and Run #61 found identical rows after
recursive rounding of finite floating-point values to 10 decimal places.
The observed maximum absolute difference was approximately 1.315e-13; the
differences were confined to numerical outputs for cycle and grid families.
This is consistent with low-order floating-point variation in spectral
linear-algebra operations (pseudoinverse/eigendecomposition), not a changed
random stream or changed discrete experiment decisions.

The correction does not rewrite the frozen benchmark or its historical hashes.
Phase A now records both raw hashes and normalized-equivalence hashes:
- Raw protocol, dataset and result hashes remain visible and immutable.
- Protocol hash must match exactly.
- Replicate seeds, visibility sets, selected edges, row order and budget
  declarations are checked exactly by decision-trace reconstruction.
- Finite float leaves in dataset/results are recursively rounded to 10
  decimal places for the separate normalized SHA-256 comparison.
- The normalized reference hashes are pinned to the archived Run #53 artifact.

The 10-decimal normalization is a declared equivalence convention, not a
claim that all numerical outputs are physically accurate to that precision.
The raw values are retained in the report and trace artifacts. The original
benchmark implementation and benchmark semantics remain unchanged.

A normalized hash match is computational reproducibility under this
normalization convention. It does not award E3, establish a held-out set,
provide independent replication, or validate causal mechanisms.
