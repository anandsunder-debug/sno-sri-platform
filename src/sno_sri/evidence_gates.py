"""Evidence-stage readiness checks.

These checks validate package completeness, not scientific truth. Passing a gate
never awards an evidence stage; independent review and domain validation remain
mandatory.
"""
from .errors import ContractError

REQUIRED = {
    "E3": {
        "benchmark_spec_sha256", "dataset_sha256", "workload_sha256",
        "candidate_results_sha256", "baseline_results_sha256", "environment_sha256",
        "metrics", "benchmark_families", "repetitions", "held_out_evaluation",
    },
    "E4": {
        "benchmark_spec_sha256", "dataset_sha256", "workload_sha256",
        "candidate_results_sha256", "baseline_results_sha256", "environment_sha256",
        "metrics", "benchmark_families", "repetitions", "held_out_evaluation",
        "independent_implementer", "independent_code_sha256",
        "independent_dataset_sha256", "independent_report_sha256",
        "same_hypothesis", "independently_collected_data",
    },
    "E5": {
        "benchmark_spec_sha256", "dataset_sha256", "workload_sha256",
        "candidate_results_sha256", "baseline_results_sha256", "environment_sha256",
        "metrics", "benchmark_families", "repetitions", "held_out_evaluation",
        "independent_implementer", "independent_code_sha256",
        "independent_dataset_sha256", "independent_report_sha256",
        "same_hypothesis", "independently_collected_data",
        "preregistration_sha256", "randomized_assignment", "treatment_control_defined",
        "primary_outcome_predefined", "manipulation_check", "negative_controls",
        "falsification_tests", "causal_estimand", "confounding_strategy", "evaluation_scope",
    },
}
HASH_FIELDS = {
    "benchmark_spec_sha256", "dataset_sha256", "workload_sha256",
    "candidate_results_sha256", "baseline_results_sha256", "environment_sha256",
    "independent_code_sha256", "independent_dataset_sha256",
    "independent_report_sha256", "preregistration_sha256",
}


def evaluate_evidence_gate(stage, package):
    if stage not in REQUIRED:
        raise ContractError("stage must be E3, E4 or E5")
    if not isinstance(package, dict):
        raise ContractError("package must be an object")
    missing = sorted(k for k in REQUIRED[stage] if k not in package or package[k] is None or package[k] == "")
    invalid = []
    for key in HASH_FIELDS.intersection(package):
        value = package[key]
        if not isinstance(value, str) or len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
            invalid.append(key)
    if "metrics" in package and (not isinstance(package["metrics"], list) or not package["metrics"]):
        invalid.append("metrics")
    if "benchmark_families" in package:
        if not isinstance(package["benchmark_families"], list) or len(set(package["benchmark_families"])) < 3:
            invalid.append("benchmark_families")
    if "repetitions" in package and (isinstance(package["repetitions"], bool) or not isinstance(package["repetitions"], int) or package["repetitions"] < 30):
        invalid.append("repetitions")
    for key in ("held_out_evaluation", "same_hypothesis", "independently_collected_data",
                "randomized_assignment", "treatment_control_defined", "primary_outcome_predefined",
                "manipulation_check", "negative_controls", "falsification_tests"):
        if key in package and package[key] is not True:
            invalid.append(key)
    if stage == "E4" or stage == "E5":
        original = package.get("original_implementer")
        independent = package.get("independent_implementer")
        if original and independent and original.strip().casefold() == independent.strip().casefold():
            invalid.append("independent_implementer")
    if stage == "E5" and package.get("evaluation_scope") not in {"synthetic", "isolated_testbed"}:
        invalid.append("evaluation_scope")
    if stage == "E5" and package.get("production_actuation") is True:
        invalid.append("production_actuation")
    missing = sorted(set(missing))
    invalid = sorted(set(invalid))
    complete = not missing and not invalid
    return {
        "schema": "sno-sri.evidence-gate.v1",
        "requested_stage": stage,
        "package_complete": complete,
        "status": "SUBMISSION_COMPLETE_PENDING_EXTERNAL_REVIEW" if complete else "INCOMPLETE",
        "missing_fields": missing,
        "invalid_fields": invalid,
        "stage_awarded": False,
        "external_review_required": True,
        "authority": "NO_AUTHORITY",
        "claim_limit": "This gate checks declared package completeness only; it does not verify evidence authenticity, scientific validity, causal identification, or independent review.",
    }
