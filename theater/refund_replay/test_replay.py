import json
import unittest

from replay import PACK, observation


class ReplayTests(unittest.TestCase):
    def setUp(self):
        self.pack = json.loads(PACK.read_text(encoding="utf-8"))
        self.views = {c["id"]: observation(self.pack, c) for c in self.pack["cases"]}

    def test_no_future_credit_or_resolution(self):
        self.assertEqual([e["kind"] for e in self.views["R01"]["events"]],
                         ["return-authorized", "refund-issued"])
        self.assertEqual([e["kind"] for e in self.views["R03"]["events"]], ["return-received"])

    def test_cases_share_complaint_and_have_separate_answer_key(self):
        key = json.loads(PACK.with_name("answer_key.json").read_text(encoding="utf-8"))
        self.assertEqual(set(self.views), set(key["cases"]))
        self.assertEqual(len({v["request"] for v in self.views.values()}), 1)
        for view in self.views.values():
            self.assertEqual(set(view), {"case", "request", "currency", "recipient", "day", "events"})

    def test_partial_return_has_second_authorized_installment(self):
        events = self.views["R02"]["events"]
        self.assertEqual([(e["kind"], e["minor"]) for e in events if e["item"] == "B"],
                         [("return-authorized", 2400)])
