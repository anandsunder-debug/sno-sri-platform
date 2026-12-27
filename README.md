# SNO–SRI Platform — research implementation v0.1.0

A first executable foundation based on the supplied unified architecture and papers:

- **SRIload (directed load case):** directed coupling matrix, propagated load, per-service harm, aggregate SRIload and smallest-singular-value stability margin.
- **Adaptive blindness (symmetric graph model):** Laplacian pseudoinverse node energies, visible-energy coverage, partial-view SRI, exact single-edge rank-one update and coverage-change criterion.
- **SNO formal-v1 primitives:** declared observer frame, disjoint calibration/evaluation pair supports, PSEv1/PSv1, LGDv1, LGDiscv1, and multiplicative SOv1 with fail-closed missing-component behavior.
- **Evidence/governance:** canonical JSON SHA-256 receipts, explicit evidence stage, read-only analysis API, and abstention when mandatory evidence is absent.

## Important mathematical boundaries

The directed SRIload calculation and symmetric Laplacian adaptive-blindness theorem are **different models**. The latter's monotonicity and rank-one proofs do not transfer to directed, nonlinear, overloaded or time-varying systems. SNO is a frame-relative measurement contract, not a proof of latent truth or intervention safety. The platform defaults to `VIEW_ONLY`; it does not perform production changes.

The SRIload model specifies `J_ij = alpha * min(1, C_ij)`, `g = (I - J^T)^-1 e`, `h_k = min(1,g_k)b_k`, `SRIload = 1 - mean(h)`, and `SRI_sigma = sigma_min(I-J)`. The source diagram mentions overload, retry factor and loss `q` but does not fully specify the mapping from those fields to `e`. This implementation therefore requires an explicit external `e` vector and does not silently invent that mapping. The `retry_factor` and `loss_q` can be carried as metadata until a versioned load contract defines their operational use.

## Quick start

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# Linux/macOS: source .venv/bin/activate
pip install -e '.[test]'
pytest -q
uvicorn sno_sri.api:app --reload
```

Open `http://127.0.0.1:8000/docs` for the read-only API.

## Demo

```bash
python examples/run_demo.py
```

## Initial API

- `GET /health`
- `POST /v1/sri-load/analyze`
- `POST /v1/adaptive-blindness/analyze`
- `POST /v1/adaptive-blindness/upgrade`
- `POST /v1/evidence/receipt`

All numeric arrays are validated for shape, finiteness and domain. Missing or invalid required inputs raise a contract error; no imputation or complete-case deletion is performed.

## Roadmap

1. Add ingestion adapters (Prometheus/OpenTelemetry) with explicit missingness and sampling metadata.
2. Add topology snapshots and immutable frame/metric contracts.
3. Add matched destructive controls, random-spending controls, split/seed firewalls and replayable experiment manifests.
4. Add dashboard and alerting surfaces as view-only observers.
5. Only after independent validation, specify a separately authorized intervention contract. No automatic steering is included in v0.1.

## Evidence status

This repository is an initial reference implementation. Its tests can establish software conformance for implemented functions (E1); synthetic demos are bounded internal demonstrations (E2). It does not establish E3 benchmark validity, E4 independent replication, or E5 causal mechanism.


## Prometheus CI regression coverage

GitHub Actions runs a Prometheus service container and exercises the live HTTP API, custom instant-vector queries, and parser regression fixtures on every main-branch push and pull request.


## CI test record

The latest verified CI result is recorded in [`docs/test-results.md`](docs/test-results.md): run #37 completed successfully with 24 passed tests and 2 non-failing warnings. See the [GitHub Actions run](https://github.com/anandsunder-debug/sno-sri-platform/actions/runs/52113770053) for the execution record.


## E3–E5 evidence advancement

The repository now defines benchmark-validation (E3), independent-replication (E4), and causal-mechanism (E5) protocols in [`docs/evidence_ladder.md`](docs/evidence_ladder.md). A fail-closed completeness checker is exposed at `POST /v1/evidence/gate`. It never awards an evidence stage: complete submissions remain pending external scientific review. Current empirical status remains E1 software conformance and E2 synthetic internal demonstrations; E3–E5 are not yet established.


## E3 candidate benchmark

A reproducible three-family synthetic benchmark is available through `POST /v1/benchmarks/e3/run` or `python examples/run_e3_benchmark.py`. CI runs 30 replicates per family and uploads the JSON report as the `e3-benchmark-report` artifact. The benchmark compares no-spend, visibility-aware targeted equal-budget, and random equal-budget arms, reporting paired differences and bootstrap intervals. This is a synthetic candidate benchmark pending review, not an E3 validation claim; see [`docs/evidence_ladder.md`](docs/evidence_ladder.md).
