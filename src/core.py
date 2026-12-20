"""Pure evaluation functions for claimed rule rejection evidence."""


def evaluate_evidence(claim: dict, evidence: dict) -> dict:
    """Evaluate whether evidence proves that the claimed rule rejected a case."""
    claim = claim if isinstance(claim, dict) else {}
    evidence = evidence if isinstance(evidence, dict) else {}

    rule_id = claim.get("rule_id")
    if not isinstance(rule_id, str):
        rule_id = ""

    fired_rule_id = evidence.get("fired_rule_id")
    if not isinstance(fired_rule_id, str):
        fired_rule_id = ""

    expected_fields = claim.get("expected_fields", [])
    if not isinstance(expected_fields, list):
        expected_fields = []

    fields = evidence.get("fields")
    if not isinstance(fields, dict):
        fields = {}

    missing_fields = [
        field
        for field in expected_fields
        if not isinstance(field, str) or field not in fields or fields[field] is None or fields[field] == ""
    ]

    verdict = None
    reason = None

    if not rule_id:
        verdict = "inconclusive"
        reason = "missing_claim_rule_id"
    elif evidence.get("outcome") != "rejected":
        verdict = "not_rejected"
        reason = "outcome_not_rejected"
    elif not fired_rule_id:
        verdict = "missing_fired_rule"
        reason = "missing_fired_rule_id"
    elif fired_rule_id != rule_id:
        verdict = "false_pass_wrong_reason"
        reason = "fired_rule_does_not_match_claim"
    elif missing_fields:
        verdict = "evidence_incomplete"
        reason = "expected_fields_missing"
    elif evidence.get("timestamp_source") != "self_stamped":
        verdict = "untrusted_timestamp"
        reason = "timestamp_not_self_stamped"
    else:
        verdict = "proven"

    return {
        "verdict": verdict,
        "rule_id": rule_id,
        "fired_rule_id": fired_rule_id,
        "missing_fields": missing_fields,
        "reasons": [reason] if reason else [],
    }


def evaluate_batch(items: list[dict]) -> dict:
    """Evaluate evidence items and summarize their verdicts."""
    results = []
    counts = {}
    proven = 0

    for item in items:
        item = item if isinstance(item, dict) else {}
        result = evaluate_evidence(item.get("claim", {}), item.get("evidence", {}))
        results.append(result)
        counts[result["verdict"]] = counts.get(result["verdict"], 0) + 1
        if result["verdict"] == "proven":
            proven += 1

    total = len(results)
    if total == 0:
        verdict = "inconclusive"
    elif counts.get("false_pass_wrong_reason", 0):
        verdict = "has_false_pass"
    elif proven == total:
        verdict = "all_proven"
    else:
        verdict = "has_unproven"

    return {
        "verdict": verdict,
        "total": total,
        "proven": proven,
        "counts": counts,
        "results": results,
    }


def summarize(result: dict) -> str:
    """Return a concise summary for a single or batch evaluation."""
    if "total" in result and "proven" in result:
        return f"verdict={result['verdict']} proven={result['proven']}/{result['total']}"
    return f"verdict={result['verdict']}"
