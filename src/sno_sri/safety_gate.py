"""Fail-closed analysis gate. It never authorizes or performs production actuation."""
import math
REQUIRED = ("inputs_valid", "frame_valid", "coverage_known", "topology_attested", "load_case_valid", "stability_margin")

def evaluate_gate(signals, *, margin_threshold):
    missing = [key for key in REQUIRED if key not in signals or signals[key] is None]
    if missing or margin_threshold is None or not math.isfinite(float(margin_threshold)):
        return {"decision": "ABSTAIN", "reason": "missing_required_evidence",
                "missing": missing + ([] if margin_threshold is not None else ["margin_threshold"]),
                "authority": "NO_AUTHORITY", "actuation": "DISABLED"}
    if not all(signals[k] is True for k in ("inputs_valid", "frame_valid", "coverage_known", "topology_attested", "load_case_valid")):
        return {"decision": "REFUSE", "reason": "one_or_more_contract_checks_failed",
                "authority": "NO_AUTHORITY", "actuation": "DISABLED"}
    margin = float(signals["stability_margin"])
    if not math.isfinite(margin) or margin <= float(margin_threshold):
        return {"decision": "REFUSE", "reason": "stability_margin_at_or_below_external_threshold",
                "authority": "NO_AUTHORITY", "actuation": "DISABLED"}
    return {"decision": "PASS_ANALYSIS_ONLY", "reason": "declared_checks_passed",
            "authority": "VIEW_ONLY", "actuation": "DISABLED",
            "note": "Passing this gate is not production authorization or a safety certificate."}
