# Prometheus and dashboard integration

## Configuration

Set `PROMETHEUS_URL` to the Prometheus base URL:

```bash
export PROMETHEUS_URL=http://localhost:9090
uvicorn sno_sri.api:app --host 0.0.0.0 --port 8000
```

PowerShell:

```powershell
$env:PROMETHEUS_URL = "http://localhost:9090"
uvicorn sno_sri.api:app --host 0.0.0.0 --port 8000
```

## Querying real application telemetry

The adapter now supports arbitrary bounded instant-vector PromQL queries through:

```http
POST /v1/telemetry/prometheus/query
Content-Type: application/json

{"queries":["up","rate(http_requests_total[5m])","histogram_quantile(0.95, sum by (le,service) (rate(http_request_duration_seconds_bucket[5m])))"]}
```

These metric names are examples only. Use the names and labels actually exported by your services. The endpoint allows at most 20 queries per request, returns finite vector samples, and remains read-only. Configure Prometheus scrape jobs for the application exporters separately; this service does not discover or instrument middleware automatically.

Example Prometheus scrape job (adapt target and port to your environment):

```yaml
scrape_configs:
  - job_name: "application"
    static_configs:
      - targets: ["application-host:9464"]
```

For Java/Tomcat, IBM ITX, EKS or other middleware, configure the appropriate existing exporter/instrumentation and expose its metrics endpoint to Prometheus. Do not assume a metric name or label set until verified in Prometheus.

## SRIload mapping boundary

Prometheus observations do not uniquely determine the SRIload inputs. The current directed model requires:
- `coupling`: an explicitly measured/attested directed service-coupling matrix;
- `local_overload`: an explicitly defined per-service vector in [0,1];
- `propagated_input`: an explicitly defined nonnegative per-service input vector.

Submit those explicitly to `POST /v1/sri-load/analyze`. The platform intentionally does not derive coupling, overload, or propagated input from latency, request rate, errors, retries, or loss. In particular, no retry-factor/loss-to-propagated-input rule is supplied by the current model. A versioned mapping specification, units, aggregation windows, missing-data policy, and topology provenance must be agreed before automation or implicit mapping.

## Dashboard and security

Open `/dashboard` on the FastAPI server. It shows API health and target status. Keep Prometheus private, restrict query access, and put the dashboard behind normal authentication/network controls. All endpoints are observational; no remediation or actuation is performed.
