# Prometheus and dashboard integration

## Configuration

Set the environment variable `PROMETHEUS_URL` to the Prometheus server base URL, for example:

```bash
export PROMETHEUS_URL=http://localhost:9090
uvicorn sno_sri.api:app --host 0.0.0.0 --port 8000
```

PowerShell:

```powershell
$env:PROMETHEUS_URL = "http://localhost:9090"
uvicorn sno_sri.api:app --host 0.0.0.0 --port 8000
```

The adapter calls Prometheus HTTP API `/api/v1/query?query=up`. It is read-only and currently imports target health samples only. It does not yet infer service coupling, local overload, propagated input, retry amplification, or loss. Those require explicit metric naming and a topology mapping contract before they can safely feed SRIload.

## Dashboard

Open `/dashboard` on the FastAPI server. It displays API health and the latest Prometheus target-health snapshot. If Prometheus is not configured or unreachable, the dashboard reports the observer as unavailable rather than fabricating values.

## Security and operations

- Keep Prometheus private; expose the dashboard only behind your normal authentication and network controls.
- Do not put credentials in source code or commit secrets.
- Restrict Prometheus query access and use a read-only account/proxy.
- The dashboard and adapter are observational only. They do not trigger alerts, remediation, or infrastructure changes.
