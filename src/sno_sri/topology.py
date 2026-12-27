"""Directed service topology primitives. Call direction is never symmetrized."""
from .errors import ContractError
import numpy as np

def directed_adjacency(service_ids, edges):
    ids = list(service_ids)
    if len(ids) < 2 or len(set(ids)) != len(ids):
        raise ContractError("service_ids must contain at least two unique identifiers")
    index = {name: i for i, name in enumerate(ids)}
    C = np.zeros((len(ids), len(ids)), dtype=float)
    for edge in edges:
        if not isinstance(edge, dict) or not {"caller", "callee", "capacity"}.issubset(edge):
            raise ContractError("each edge requires caller, callee and capacity")
        u, v, w = edge["caller"], edge["callee"], edge["capacity"]
        if u not in index or v not in index or u == v:
            raise ContractError("edge endpoints must be distinct declared services")
        if not np.isfinite(w) or w < 0:
            raise ContractError("edge capacity must be finite and nonnegative")
        if C[index[u], index[v]] != 0:
            raise ContractError("duplicate directed edge")
        C[index[u], index[v]] = float(w)
    return {"service_ids": ids, "coupling": C.tolist(), "direction": "caller_to_callee",
            "symmetrized": False, "authority": "VIEW_ONLY"}
