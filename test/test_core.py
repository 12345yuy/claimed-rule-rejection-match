import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from src.core import evaluate_batch, evaluate_evidence, summarize


def valid_claim(**updates):
    claim = {"rule_id": "rule-a", "expected_fields": ["subject", "action"]}
    claim.update(updates)
    return claim


def valid_evidence(**updates):
    evidence = {
        "fired_rule_id": "rule-a",
        "outcome": "rejected",
        "fields": {"subject": "example", "action": "read"},
        "timestamp_source": "self_stamped",
    }
    evidence.update(updates)
    return evidence


class EvaluateEvidenceTests(unittest.TestCase):
    def test_proven(self):
        self.assertEqual(evaluate_evidence(valid_claim(), valid_evidence())["verdict"], "proven")

    def test_missing_claim_rule_id_is_inconclusive(self):
        result = evaluate_evidence({"expected_fields": []}, valid_evidence())
        self.assertEqual(result["verdict"], "inconclusive")

    def test_empty_claim_rule_id_is_inconclusive(self):
        result = evaluate_evidence(valid_claim(rule_id=""), valid_evidence())
        self.assertEqual(result["verdict"], "inconclusive")

    def test_not_rejected(self):
        result = evaluate_evidence(valid_claim(), valid_evidence(outcome="accepted"))
        self.assertEqual(result["verdict"], "not_rejected")

    def test_not_rejected_outranks_wrong_reason(self):
        result = evaluate_evidence(
            valid_claim(),
            valid_evidence(outcome="accepted", fired_rule_id="rule-b"),
        )
        self.assertEqual(result["verdict"], "not_rejected")

    def test_missing_fired_rule_id(self):
        result = evaluate_evidence(valid_claim(), valid_evidence(fired_rule_id=""))
        self.assertEqual(result["verdict"], "missing_fired_rule")

    def test_wrong_fired_rule(self):
        result = evaluate_evidence(valid_claim(), valid_evidence(fired_rule_id="rule-b"))
        self.assertEqual(result["verdict"], "false_pass_wrong_reason")

    def test_wrong_reason_outranks_incomplete_fields(self):
        result = evaluate_evidence(
            valid_claim(),
            valid_evidence(fired_rule_id="rule-b", fields={}),
        )
        self.assertEqual(result["verdict"], "false_pass_wrong_reason")

    def test_missing_fields_keep_claim_order(self):
        result = evaluate_evidence(
            valid_claim(expected_fields=["action", "subject", "extra"]),
            valid_evidence(fields={"subject": "example"}),
        )
        self.assertEqual(result["verdict"], "evidence_incomplete")
        self.assertEqual(result["missing_fields"], ["action", "extra"])

    def test_empty_string_field_is_missing(self):
        result = evaluate_evidence(
            valid_claim(expected_fields=["subject"]),
            valid_evidence(fields={"subject": ""}),
        )
        self.assertEqual(result["verdict"], "evidence_incomplete")
        self.assertEqual(result["missing_fields"], ["subject"])

    def test_none_field_is_missing(self):
        result = evaluate_evidence(
            valid_claim(expected_fields=["subject"]),
            valid_evidence(fields={"subject": None}),
        )
        self.assertEqual(result["missing_fields"], ["subject"])

    def test_external_receipt_timestamp_is_untrusted(self):
        result = evaluate_evidence(
            valid_claim(),
            valid_evidence(timestamp_source="external_receipt"),
        )
        self.assertEqual(result["verdict"], "untrusted_timestamp")

    def test_empty_expected_fields_are_allowed(self):
        result = evaluate_evidence(
            valid_claim(expected_fields=[]),
            valid_evidence(fields={}),
        )
        self.assertEqual(result["verdict"], "proven")


class BatchAndSummaryTests(unittest.TestCase):
    def item(self, claim=None, evidence=None):
        return {
            "claim": claim or valid_claim(),
            "evidence": evidence or valid_evidence(),
        }

    def test_batch_all_proven(self):
        result = evaluate_batch([self.item(), self.item()])
        self.assertEqual(result["verdict"], "all_proven")
        self.assertEqual(result["proven"], 2)
        self.assertEqual(result["counts"], {"proven": 2})

    def test_batch_false_pass_outranks_other_unproven(self):
        result = evaluate_batch(
            [
                self.item(evidence=valid_evidence(fired_rule_id="rule-b")),
                self.item(evidence=valid_evidence(outcome="accepted")),
            ]
        )
        self.assertEqual(result["verdict"], "has_false_pass")

    def test_batch_has_unproven(self):
        result = evaluate_batch(
            [self.item(), self.item(evidence=valid_evidence(timestamp_source="external_receipt"))]
        )
        self.assertEqual(result["verdict"], "has_unproven")

    def test_empty_batch_is_inconclusive(self):
        result = evaluate_batch([])
        self.assertEqual(result["verdict"], "inconclusive")
        self.assertEqual(result["total"], 0)

    def test_summarize_single(self):
        self.assertEqual(summarize(evaluate_evidence(valid_claim(), valid_evidence())), "verdict=proven")

    def test_summarize_batch(self):
        result = evaluate_batch([self.item()])
        self.assertEqual(summarize(result), "verdict=all_proven proven=1/1")


class CliTests(unittest.TestCase):
    def run_cli(self, payload):
        with tempfile.TemporaryDirectory() as temp_dir:
            input_path = Path(temp_dir) / "input.json"
            input_path.write_text(json.dumps(payload), encoding="utf-8")
            return subprocess.run(
                [
                    sys.executable,
                    str(_REPO_ROOT / "src" / "cli.py"),
                    "--input",
                    str(input_path),
                ],
                cwd=_REPO_ROOT,
                text=True,
                capture_output=True,
                check=False,
            )

    def test_cli_proven_exit_code(self):
        process = self.run_cli({"claim": valid_claim(), "evidence": valid_evidence()})
        self.assertEqual(process.returncode, 0)

    def test_cli_false_pass_exit_code(self):
        process = self.run_cli(
            {
                "claim": valid_claim(),
                "evidence": valid_evidence(fired_rule_id="rule-b"),
            }
        )
        self.assertEqual(process.returncode, 1)

    def test_cli_inconclusive_exit_code(self):
        process = self.run_cli(
            {"claim": {"rule_id": "", "expected_fields": []}, "evidence": valid_evidence()}
        )
        self.assertEqual(process.returncode, 2)


if __name__ == "__main__":
    unittest.main()
