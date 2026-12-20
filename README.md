# claimed-rule-rejection-match

This small, shell-only Python project checks whether rejection evidence supports the guard rule it claims to verify. A rejection counts as proven only when the evidence says the claimed rule itself fired, the evidence carries every claimed field, and the timestamp was stamped by the generating script itself rather than passed in as an external receipt.

## Where the idea comes from

An evidence generator once reported a guard fix as verified because its negative test was rejected. The rejection came from an unrelated whitelist block, and the claimed rule's own code had not even been written yet. The settled rules are: acceptance output must name the exact rule that fired; evidence must match the claim field for field; and the generating script must stamp the timestamp while reading the live source, never accept a receipt passed in from outside. This describes only the shape of that experience; it includes no real names or data.

## Design notes

Pure functions live in `src/core.py`; IO lives only in `src/cli.py`. The functions are `evaluate_evidence`, `evaluate_batch`, and `summarize`.

A claim is `{"rule_id": str, "expected_fields": [str]}`. Evidence is `{"fired_rule_id": str, "outcome": "rejected"|"accepted", "fields": {...}, "timestamp_source": "self_stamped"|"external_receipt"|"missing"}`.

Single verdicts, in priority order: `inconclusive` (no claimed rule id), `not_rejected` (the negative case was let through), `missing_fired_rule`, `false_pass_wrong_reason` (rejected, but by a different rule than claimed), `evidence_incomplete` (a claimed field is absent or empty), `untrusted_timestamp` (timestamp not self-stamped), and finally `proven`. Batch verdicts: `all_proven`, `has_false_pass` (any wrong-reason rejection, outranks everything), `has_unproven`, and `inconclusive` for an empty batch.

This differs from a generic evidence-completeness checker: the question is not "is evidence present?" but "did the claimed rule cause this rejection?" Shell only: it runs no tests and collects no evidence itself.

## Usage

`evidence.json` holds one `{"claim": ..., "evidence": ...}` object or a list of them. Invented example -- the second item was rejected by the wrong rule, so the batch is a false pass:

```json
[
  {"claim": {"rule_id": "rule-a", "expected_fields": ["case_id"]},
   "evidence": {"fired_rule_id": "rule-a", "outcome": "rejected",
                "fields": {"case_id": "example-a"}, "timestamp_source": "self_stamped"}},
  {"claim": {"rule_id": "rule-b", "expected_fields": ["case_id"]},
   "evidence": {"fired_rule_id": "rule-a", "outcome": "rejected",
                "fields": {"case_id": "example-b"}, "timestamp_source": "self_stamped"}}
]
```

```sh
python3 src/cli.py --input evidence.json --json
```

Exit codes: `0` proven/all_proven, `1` not_rejected / false_pass_wrong_reason / evidence_incomplete / untrusted_timestamp / has_false_pass / has_unproven, `2` inconclusive / missing_fired_rule.

## Tests

```sh
python3 -m unittest discover -s test -v
```

## License

MIT.
