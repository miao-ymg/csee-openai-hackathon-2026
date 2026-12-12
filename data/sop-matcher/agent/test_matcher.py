import json
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

import matcher

COMMISSION = "insurance_commission_reconciliation"
INVOICE = "vendor_invoice_processing"


class DecisionTests(unittest.TestCase):
    def setUp(self):
        self.corpus = matcher.load_corpus()
        self.candidate = {
            "matched_sop": COMMISSION,
            "confidence": 80,
            "plan": ["Review the policy rows.", "Prepare the reconciliation sheet."],
        }

    def test_close_candidates_require_clarification(self):
        result = matcher.decide({
            **self.candidate,
            "alternative": {"sop_id": INVOICE, "confidence": 65},
        }, self.corpus)
        self.assertEqual(result["decision"], "ask")
        self.assertIsNone(result["matched_sop"])
        self.assertIsNone(result["plan"])
        self.assertEqual([item["sop_id"] for item in result["candidates"]], [COMMISSION, INVOICE])
        self.assertIn("Vendor Invoice Processing", result["clarification_question"])

    def test_question_without_two_workflows_stays_quiet(self):
        result = matcher.decide({"matched_sop": None, "clarification_question": "Do you have a statement?"}, self.corpus)
        self.assertEqual(result["decision"], "quiet")
        self.assertIsNone(result["clarification_question"])

    def test_weak_candidates_stay_quiet(self):
        result = matcher.decide({
            **self.candidate,
            "confidence": 45,
            "alternative": {"sop_id": INVOICE, "confidence": 35},
        }, self.corpus)
        self.assertEqual(result["decision"], "quiet")
        self.assertIsNone(result["plan"])

    def test_clear_sop_without_usable_plan_stays_quiet(self):
        for plan in (None, [], [" "], "Save"):
            with self.subTest(plan=plan):
                result = matcher.decide({**self.candidate, "plan": plan}, self.corpus)
                self.assertEqual(result["decision"], "quiet")
                self.assertEqual(result["recognized_sop"], COMMISSION)
                self.assertIsNone(result["matched_sop"])
                self.assertIsNone(result["plan"])

    def test_api_receives_business_input_and_uses_local_decision(self):
        client = Mock()
        create = client.chat.completions.create
        create.return_value = SimpleNamespace(choices=[
            SimpleNamespace(message=SimpleNamespace(content=json.dumps(self.candidate))),
        ])
        email = {"from": "carrier@example.test", "subject": "Commission", "body": "See report.", "attachment_summary": None}
        result = matcher.match_and_plan(email, client=client)
        payload = json.loads(create.call_args.kwargs["messages"][1]["content"])
        self.assertEqual(payload, {"sop_corpus": self.corpus, "live_item": email})
        self.assertEqual(result["decision"], "offer")
        self.assertEqual(result["matched_sop"], COMMISSION)
