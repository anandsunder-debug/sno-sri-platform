"""Versioned, provenance-carrying directed service topology snapshots.

Snapshots are built only from explicitly supplied and validated edges. Prometheus
discovery is never treated as dependency evidence. The content hash is deterministic.
"""
from datetime import datetime, timezone
import hashlib
import json
import math

from .errors import ContractError


def _canonical_json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def directed_adjacency(service_ids, edges):
    ids = list(service_ids)
    if len(ids) < 2 or len(set(ids)) != len(ids):
        raise ContractError("service_ids must contain at least two unique identifiers")
    if any(not isinstance(x, str) or not x.strip() for x in ids):
        raise ContractError("service identifiers must be non-empty strings")
    index = {name: i for i, name in enumerate(ids)}
    C = [[0.0 for _ in ids] for _ in ids]
    seen = set()
    for edge in edges:
        if not isinstance(edge, dict) or not {"caller", "callee", "capacity"}.issubset(edge):
            raise ContractError("each edge requires caller, callee and capacity")
        u, v, w = edge["caller"], edge["callee"], edge["capacity"]
        if u not in index or v not in index or u == v:
            raise ContractError("edge endpoints must be distinct declared services")
        if isinstance(w, bool) or not isinstance(w, (int, float)) or not math.isfinite(w) or w < 0:
            raise ContractError("edge capacity must be finite and nonnegative")
        if (u, v) in seen:
            raise ContractError("duplicate directed edge")
        seen.add((u, v))
        C[index[u]][index[v]] = float(w)
    return {"service_ids": ids, "coupling": C, "direction": "caller_to_callee",
            "symmetrized": False, "authority": "VIEW_ONLY"}


def create_topology_snapshot(service_ids, edges, *, source, provenance, version="1.0.0",
                             observed_at=None, created_at=None):
    if not isinstance(source, str) or not source.strip():
        raise ContractError("source must be a non-empty description")
    if not isinstance(provenance, dict) or not provenance:
        raise ContractError("provenance must be a non-empty object")
    if not isinstance(version, str) or not version.strip():
        raise ContractError("version must be a non-empty string")
    graph = directed_adjacency(service_ids, edges)
    now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    body = {
        "schema": "sno-sri.topology-snapshot",
        "schema_version": version,
        "created_at": created_at or now,
        "observed_at": observed_at or now,
        "source": source,
        "provenance": provenance,
        "service_ids": graph["service_ids"],
        "edges": sorted(
            [{"caller": e["caller"], "callee": e["callee"], "capacity": float(e["capacity"])}
             for e in edges],
            key=lambda e: (e["caller"], e["callee"])
        ),
        "coupling": graph["coupling"],
        "direction": "caller_to_callee",
        "symmetrized": False,
        "authority": "VIEW_ONLY",
        "dependency_validation": "EXPLICITLY_SUPPLIED_NOT_INFERRED",
    }
    # created_at is wall-clock metadata; excluding it keeps the digest deterministic.
    hashed = {k: v for k, v in body.items() if k != "created_at"}
    digest = hashlib.sha256(_canonical_json(hashed).encode("utf-8")).hexdigest()
    return {**body, "snapshot_sha256": digest, "snapshot_id": "sha256:" + digest}
