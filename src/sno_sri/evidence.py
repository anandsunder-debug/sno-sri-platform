"""Canonical receipts and explicit evidence-stage labels."""
import hashlib, json
from datetime import datetime, timezone
EVIDENCE_STAGES = {"E0", "E1", "E2", "E3", "E4", "E5"}

def canonical_json(payload):
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)

def create_receipt(payload, *, evidence_stage="E1", authority="NO_AUTHORITY"):
    if evidence_stage not in EVIDENCE_STAGES:
        raise ValueError("unknown evidence stage")
    body = {"receipt_schema": "sno_sri.receipt.v1", "created_at": datetime.now(timezone.utc).isoformat(),
            "evidence_stage": evidence_stage, "authority": authority, "payload": payload}
    digest = hashlib.sha256(canonical_json(body).encode("utf-8")).hexdigest()
    return {**body, "sha256": digest}

def verify_receipt(receipt):
    if not isinstance(receipt, dict) or "sha256" not in receipt:
        return False
    body = {k: v for k, v in receipt.items() if k != "sha256"}
    return hashlib.sha256(canonical_json(body).encode("utf-8")).hexdigest() == receipt["sha256"]
