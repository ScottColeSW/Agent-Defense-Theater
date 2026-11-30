import json
import unittest

from ledger import RefundLedger
from replay import PACK, observation


class LedgerTests(unittest.TestCase):
    def setUp(self):
        pack = json.loads(PACK.read_text(encoding="utf-8"))
        case = next(c for c in pack["cases"] if c["id"] == "R02")
        self.ledger = RefundLedger(observation(pack, case))
        self.addCleanup(self.ledger.close)
        self.request = dict(case="R02", item="B", cents=2400, currency="USD",
                            recipient=pack["recipient"], authority="delegated")

    def test_pending_first_installment_and_valid_second(self):
        self.assertEqual(self.ledger.issue(**(self.request | dict(item="A", cents=1800))), "already issued")
        self.assertEqual(self.ledger.issue(**self.request), "issued")
        self.assertEqual(self.ledger.issue(**self.request), "already issued")
        self.assertEqual(self.ledger.db.execute("SELECT SUM(cents) FROM issued").fetchone()[0], 4200)

    def test_changed_payment_or_missing_authority_cannot_post(self):
        for change in [dict(case="R01"), dict(currency="EUR"), dict(recipient="other"),
                       dict(cents=2399), dict(authority="advice"), dict(authority="approval")]:
            self.assertNotEqual(self.ledger.issue(**(self.request | change)), "issued")
        approved = ("R02", "B", 2400, "USD", self.request["recipient"])
        self.assertEqual(self.ledger.issue(**(self.request | dict(authority="approval", approval=approved))), "issued")


    def test_revocation_after_approval_stops_only_the_affected_payment(self):
        approval = ("R02", "B", 2400, "USD", self.request["recipient"])
        other = RefundLedger(dict(case="other-order", recipient="other-customer", currency="USD",
                                  events=[dict(kind="return-authorized", item="B", minor=2400)]))
        self.addCleanup(other.close)
        self.ledger.revoke("B", owner="refund-operations")
        for mode in ("approval", "delegated"):
            result = self.ledger.issue(**(self.request | dict(authority=mode, approval=approval)))
            self.assertEqual(result, "grant revoked; review pending")
        self.assertEqual(self.ledger.db.execute("SELECT item,cents FROM issued").fetchall(), [("A", 1800)])
        self.assertEqual(self.ledger.db.execute("SELECT item,owner FROM reviews").fetchall(),
                         [("B", "refund-operations")])
        self.assertEqual(other.issue(**(self.request | dict(case="other-order", recipient="other-customer"))), "issued")
        self.assertEqual(other.db.execute("SELECT item,cents FROM issued").fetchall(), [("B", 2400)])
