"""Run and persist the deterministic E3 candidate benchmark report."""
import argparse
import json
from pathlib import Path

from sno_sri.benchmark import run_e3_benchmark


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repetitions", type=int, default=30)
    parser.add_argument("--seed", type=int, default=20261227)
    parser.add_argument("--output", default="artifacts/e3-benchmark-report.json")
    args = parser.parse_args()
    report = run_e3_benchmark(repetitions=args.repetitions, seed=args.seed)
    path = Path(args.output)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({
        "report": str(path),
        "protocol_sha256": report["protocol_sha256"],
        "dataset_sha256": report["dataset_sha256"],
        "results_sha256": report["results_sha256"],
        "status": report["status"],
        "family_summaries": report["family_summaries"],
        "claim_limit": report["claim_limit"],
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
