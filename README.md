# SNO–SRI Platform

Research implementation v0.1.0 of the unified SNO, directed SRIload, adaptive-blindness, and evidence-governance architecture.

## Scope and limitations

- Directed SRIload and symmetric Laplacian adaptive-blindness are separate mathematical models.
- SNO metrics are frame-relative measurement contracts, not proof of latent truth or intervention safety.
- Missing or invalid required evidence fails closed.
- This version is analysis-only; production telemetry ingestion and automated actuation are not enabled.
- The implementation is a research reference, not a validated production control system.

## Local setup

```bash
python -m venv .venv
pip install -e '.[test]'
pytest -q
uvicorn sno_sri.api:app --reload
```
