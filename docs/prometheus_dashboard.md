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

## Read-only discovery endpoints

The platform exposes two additional inventory endpoints:

- `GET /v1/telemetry/prometheus/targets` — lists active and dropped scrape targets, scrape-pool names, target labels, health, last-scrape time and last error. The scrape URL is reduced to its host to avoid returning full paths or credentials.
- `GET /v1/telemetry/prometheus/metrics` — lists metric names reported by Prometheus.

These endpoints are discovery aids, not service-topology inference. Target labels and metric names do not establish dependency direction, units, ownership, or semantic meaning. Validate those separately before creating a topology snapshot or any SRIload inputs. Both endpoints are read-only and bounded; they do not change Prometheus configuration or scrape targets.

Example calls:

```bash
curl http://127.0.0.1:8000/v1/telemetry/prometheus/targets
curl http://127.0.0.1:8000/v1/telemetry/prometheus/metrics
```

## SRIload mapping boundary

Prometheus observations do not uniquely determine the SRIload inputs. The current directed model requires:
- `coupling`: an explicitly measured/attested directed service-coupling matrix;
- `local_overload`: an explicitly defined per-service vector in [0,1];
- `propagated_input`: an explicitly defined nonnegative per-service input vector.

Submit those explicitly to `POST /v1/sri-load/analyze`. The platform intentionally does not derive coupling, overload, or propagated input from latency, request rate, errors, retries, or loss. In particular, no retry-factor/loss-to-propagated-input rule is supplied by the current model. A versioned mapping specification, units, aggregation windows, missing-data policy, and topology provenance must be agreed before automation or implicit mapping.

## Dashboard and security

Open `/dashboard` on the FastAPI server. It shows API health and target status. Keep Prometheus private, restrict query access, and put the dashboard behind normal authentication/network controls. All endpoints are observational; no remediation or actuation is performed.

## Versioned topology snapshots

Submit an explicitly reviewed topology to create a deterministic, content-addressed snapshot:

```http
POST /v1/topology/snapshots
Content-Type: application/json

{
  "service_ids": ["api", "orders", "db"],
  "edges": [
    {"caller": "api", "callee": "orders", "capacity": 0.8},
    {"caller": "orders", "callee": "db", "capacity": 0.6}
  ],
  "source": "architecture-review",
  "provenance": {"review_id": "ARCH-42", "reviewer": "platform-team"},
  "schema_version": "1.0.0",
  "observed_at": "2026-12-27T10:00:00Z"
}
```

The response contains the directed coupling matrix, sorted edge list, schema version,
source/provenance, observation and creation timestamps, and a SHA-256 content digest
(`snapshot_sha256`, `snapshot_id`). The digest is computed over canonical JSON
excluding the digest fields, so identical inputs and timestamps yield the same digest.
Caller-to-callee direction is retained; edges are never symmetrized.

Every edge must reference declared services and carry a finite nonnegative capacity.
Duplicate edges, self-edges, missing provenance and invalid service identifiers are
rejected. This endpoint creates a receipt in its response; it does not persist a
snapshot registry or retrieve prior snapshots. Store the returned JSON in your
controlled versioned artifact store if durable history is required.

Prometheus target and metric discovery are not accepted as proof of dependency
direction. Populate edges only from an explicitly reviewed/attested source. The
endpoint remains `VIEW_ONLY`; it does not trigger SRIload analysis or production
changes.


Snapshot digest note: `created_at` is receipt-generation metadata and is excluded from the SHA-256 content digest. `observed_at`, topology, schema version, source and provenance remain digest inputs. This allows identical observations and provenance to reproduce the same content identifier while retaining each response's own creation timestamp.
