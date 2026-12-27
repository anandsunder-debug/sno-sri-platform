# Architecture-to-code mapping

| Architecture block | v0.1 implementation | State |
|---|---|---|
| Inputs / AI and software workload | typed API payloads; topology.directed_adjacency | initial boundary; no live scrape |
| Observer frame / interaction map | sno.evaluate_sno_frame with declared frame metadata | core formal-v1 distance metrics |
| Neural geometry checker | PSEv1, PSv1, SOv1 factors, LGDv1, LGDisc_v1 | core primitives; external topology attestation required |
| Stress and resilience tester | sri_load.analyze_sri_load | directed planned-load model |
| Adaptive-blindness analysis | adaptive_blindness.graph_energy, edge_upgrade | symmetric theorem model only |
| Fail-closed safety gate | safety_gate.evaluate_gate | analysis-only; actuation disabled |
| Auto-tuning calibration | SNO calibration scale helper | offline/disjoint support only; no online auto-tuning |
| Auto-fix and steering | intentionally absent | requires a separately versioned and authorized intervention contract |
| Safety-margin guard | exact sigma_min(I-J) returned by SRIload; external threshold gate | no universal threshold supplied by source |
| Evidence and audit | evidence.create_receipt | canonical SHA-256 integrity receipt, not a digital signature |
| Prometheus / Grafana / OpenTelemetry | API contract is ready to receive derived data | next integration stage; not yet connected |

## Four feedback loops

1. Fail-safe stop/refusal: missing, nonfinite, out-of-contract or failed inputs produce errors/ABSTAIN/REFUSE.
2. Auto-tuning calibration: scale fitting is explicit and requires disjoint calibration pairs. No automatic online recalibration is enabled.
3. Auto-fix and steering: not implemented; reroute/steer actions are withheld pending evidence and authorization.
4. Safety-margin guard: returns a read-only assessment against an externally supplied threshold; no threshold is invented.

## Source distinctions preserved

- The SRIload model is directed and load-aware. It is not silently symmetrized.
- Adaptive-blindness proofs use a connected undirected weighted graph and linear diffusion. Those theorems are only implemented in that domain.
- SNO formal-v1 scores are frame-relative. SO_v1 is undefined unless all four factors are supplied; topology attestation is external.
- SNO E1 software conformance does not promote empirical claims to E2+.
