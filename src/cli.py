"""Command line interface for claimed rule rejection evidence."""

import argparse
import json
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from src.core import evaluate_batch, evaluate_evidence, summarize


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Evaluate whether rejection evidence proves a claimed rule."
    )
    parser.add_argument("--input", required=True, help="Path to an input JSON file")
    parser.add_argument("--json", action="store_true", help="Print the full result as JSON")
    args = parser.parse_args(argv)

    with open(args.input, "r", encoding="utf-8") as input_file:
        payload = json.load(input_file)

    if isinstance(payload, list):
        result = evaluate_batch(payload)
    elif isinstance(payload, dict) and "claim" in payload and "evidence" in payload:
        result = evaluate_evidence(payload["claim"], payload["evidence"])
    else:
        parser.error("input must be an item object or a list of item objects")

    if args.json:
        print(json.dumps(result))
    else:
        print(summarize(result))
        if "results" in result:
            reasons = [
                reason
                for item_result in result["results"]
                for reason in item_result["reasons"]
            ]
        else:
            reasons = result["reasons"]
        for reason in reasons:
            print(f"reason={reason}")

    verdict = result["verdict"]
    if verdict in ("proven", "all_proven"):
        return 0
    if verdict in (
        "not_rejected",
        "false_pass_wrong_reason",
        "evidence_incomplete",
        "untrusted_timestamp",
        "has_false_pass",
        "has_unproven",
    ):
        return 1
    if verdict in ("inconclusive", "missing_fired_rule"):
        return 2
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
