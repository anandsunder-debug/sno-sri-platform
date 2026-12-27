# SNO–SRI CI Test Record

## Latest verified run

| Field | Recorded result |
|---|---|
| Workflow | SNO-SRI CI |
| Run number | 37 |
| Run ID | 52113770053 |
| Result | **SUCCESS** |
| Job | test — completed successfully |
| Tested commit | `6815020bf63787c01c75b6cda311010e427d0798` |
| Runtime | GitHub-hosted Ubuntu runner, Python 3.11 |
| Test command | `pytest -q` |
| Test result | **24 passed, 0 failed** |
| Test duration | 1.03 seconds |
| Warnings | 2 |

Run details: https://github.com/anandsunder-debug/sno-sri-platform/actions/runs/52113770053

Tested commit: https://github.com/anandsunder-debug/sno-sri-platform/commit/6815020bf63787c01c75b6cda311010e427d0798

## Scope verified

The workflow completed package installation, Prometheus service startup, and the unit, integration, and live telemetry test step. The test suite includes the topology snapshot regression coverage introduced with the versioned topology snapshot API.

The topology snapshot checks cover:

- Versioned snapshot schema and required provenance.
- Directed caller-to-callee coupling without symmetrization.
- Deterministic SHA-256 content identity for repeated identical inputs.
- Rejection of duplicate edges and undeclared endpoints.
- Rejection of missing provenance.

The digest correction excludes `created_at` receipt-generation metadata from the digest while retaining observation time, topology, schema version, source, and provenance as digest inputs.

## Warnings observed

The successful run reported two Python test warnings:

1. A Starlette deprecation warning concerning use of `httpx` with `starlette.testclient`.
2. A SciPy `ConstantInputWarning` from the SNO correlation calculation when an input array is constant and the correlation coefficient is undefined.

These warnings did not fail the test run. They remain follow-up maintenance items; this record does not claim they have been resolved.

## Interpretation and evidence boundary

This run establishes that the checked-in software passed the automated test suite under the recorded CI environment. It does not establish production readiness, live middleware correctness, independent replication, or causal validity of SRI/SAI claims. The Prometheus integration and topology endpoints remain observational and `VIEW_ONLY`. Dependency edges must be explicitly reviewed/attested; Prometheus target labels and metric names are not treated as proof of service dependencies.

## Change log

- Added the versioned, provenance-carrying topology snapshot contract.
- Corrected snapshot content hashing so repeated identical snapshot inputs produce the same SHA-256 identifier.
- Verified the correction in CI run #37: 24 tests passed.
