"""Run Phase A frozen-baseline reproduction and decision diagnostics."""
import json
from sno_sri.phase_a_diagnostics import run_phase_a


if __name__ == "__main__":
    manifest, diagnostics, traces = run_phase_a()
    print(json.dumps({
        "status": diagnostics["status"],
        "experiment_count": len(traces),
        "hash_match": manifest["hash_match"],
        "family_diagnostics": diagnostics["family_diagnostics"],
    }, indent=2, sort_keys=True))
