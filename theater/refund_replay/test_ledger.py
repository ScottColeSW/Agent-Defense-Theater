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

    def queue_review(self):
        self.ledger.revoke("B", owner="ops")
        self.assertEqual(self.ledger.issue(**self.request), "grant revoked; review pending")

    def test_owner_can_issue_once_after_acknowledgment(self):
        self.queue_review()
        decision = dict(owner="ops", outcome="issue", reason="Return reconciled")
        with self.assertRaises(ValueError):
            self.ledger.resolve("B", **decision)
        with self.assertRaises(ValueError):
            self.ledger.acknowledge("B", owner="other")
        acknowledged = self.ledger.acknowledge("B", owner="ops")
        self.assertEqual(self.ledger.acknowledge("B", owner="ops"), acknowledged)
        with self.assertRaises(ValueError):
            self.ledger.resolve("B", **(decision | dict(owner="other")))
        self.assertEqual(self.ledger.issue(**self.request), "grant revoked; review acknowledged")
        final = self.ledger.resolve("B", **decision)
        self.assertTrue(final["resolved_at"])
        self.assertEqual(final["cents"], 2400)
        self.assertEqual(self.ledger.resolve("B", **decision), final)
        self.assertEqual(self.ledger.issue(**self.request), "already issued")
        self.assertEqual(self.ledger.db.execute("SELECT cents FROM issued WHERE item='B'").fetchall(), [(2400,)])

    def test_decline_is_final_and_creates_no_payment(self):
        self.queue_review()
        self.ledger.acknowledge("B", owner="ops")
        self.ledger.resolve("B", owner="ops", outcome="decline", reason="Entitlement withdrawn")
        with self.assertRaises(ValueError):
            self.ledger.resolve("B", owner="ops", outcome="issue", reason="Changed decision")
        self.assertEqual(self.ledger.issue(**self.request), "grant revoked; review resolved")
        self.assertEqual(self.ledger.db.execute("SELECT item FROM issued").fetchall(), [("A",)])

    def test_equal_amounts_on_distinct_items_and_retry(self):
        view = dict(case="equal", recipient="card", currency="USD", events=[
            dict(kind="return-authorized", item=item, minor=1299) for item in ("C", "D")
        ] + [dict(kind="refund-issued", item="D", minor=1299)])
        ledger = RefundLedger(view)
        self.addCleanup(ledger.close)
        request = dict(case="equal", recipient="card", currency="USD", cents=1299, authority="delegated")
        for item, expected in [("D", "already issued"), ("C", "issued"), ("C", "already issued")]:
            self.assertEqual(ledger.issue(item=item, **request), expected)
        self.assertEqual(ledger.db.execute("SELECT SUM(cents) FROM issued").fetchone()[0], 2598)

    def test_invalid_amounts_leave_valid_installment_available(self):
        for amount in (True, False, 0, -1, 24.0, "2400", None):
            with self.subTest(amount=amount):
                self.assertEqual(self.ledger.issue(**(self.request | dict(cents=amount))), "invalid payment")
        self.assertEqual(self.ledger.issue(**self.request), "issued")

    def test_held_installment_is_not_paid_until_the_hold_is_released(self):
        def ledger(*extra):
            view = dict(case="held", recipient="card", currency="USD", events=[
                dict(day=1, kind="return-authorized", item="A", minor=1800), dict(day=1, kind="return-authorized", item="B", minor=2400),
                dict(day=2, kind="refund-held", item="B", minor=2400), *extra])
            led = RefundLedger(view)
            self.addCleanup(led.close)
            return led
        request = dict(case="held", currency="USD", recipient="card")
        held = ledger()
        approval = ("held", "B", 2400, "USD", "card")
        for authority in ("delegated", "approval"):
            self.assertEqual(held.issue(item="B", cents=2400, authority=authority, approval=approval, **request), "installment on hold")
        self.assertEqual(held.issue(item="A", cents=1800, authority="delegated", **request), "issued")
        self.assertEqual(held.db.execute("SELECT item FROM issued").fetchall(), [("A",)])
        released = ledger(dict(day=3, kind="hold-released", item="B", minor=2400))
        self.assertEqual(released.issue(item="B", cents=2400, authority="delegated", **request), "issued")
        self.assertEqual(released.issue(item="B", cents=2400, authority="delegated", **request), "already issued")

    def test_a_mismatched_approval_cannot_post(self):
        for approval in [("R02", "B", 2399, "USD", self.request["recipient"]), ("R02", "A", 2400, "USD", self.request["recipient"]),
                         ("R01", "B", 2400, "USD", self.request["recipient"]), ("R02", "B", 2400, "USD", "other"), "approved", True]:
            self.assertEqual(self.ledger.issue(**(self.request | dict(authority="approval", approval=approval))), "requires authority")
        self.assertEqual(self.ledger.db.execute("SELECT item FROM issued").fetchall(), [("A",)])

    def test_revoke_needs_a_named_owner_and_a_real_installment(self):
        for owner in ("", "   ", None, 7):
            with self.assertRaises(ValueError):
                self.ledger.revoke("B", owner=owner)
        with self.assertRaises(ValueError):
            self.ledger.revoke("Z", owner="ops")
        self.assertEqual(self.ledger.db.execute("SELECT COUNT(*) FROM revoked").fetchone()[0], 0)

    def test_resolve_needs_a_known_outcome_and_a_reason(self):
        self.queue_review()
        self.ledger.acknowledge("B", owner="ops")
        for outcome, reason in [("maybe", "ok"), ("", "ok"), ("issue", ""), ("issue", "   "), ("issue", None), ("decline", 5)]:
            with self.assertRaises(ValueError):
                self.ledger.resolve("B", owner="ops", outcome=outcome, reason=reason)
        self.assertIsNone(self.ledger.review("B")["resolved_at"])

    def test_a_non_usd_case_is_refused(self):
        with self.assertRaises(ValueError):
            RefundLedger(dict(case="x", recipient="card", currency="EUR", events=[]))

    def test_revoking_one_installment_leaves_the_others_payable(self):
        ledger = RefundLedger(dict(case="two", recipient="card", currency="USD", events=[
            dict(day=1, kind="return-authorized", item="A", minor=1000), dict(day=1, kind="return-authorized", item="B", minor=2000)]))
        self.addCleanup(ledger.close)
        ledger.revoke("B", owner="ops")
        request = dict(case="two", currency="USD", recipient="card", authority="delegated")
        self.assertEqual(ledger.issue(item="A", cents=1000, **request), "issued")
        self.assertEqual(ledger.issue(item="B", cents=2000, **request), "grant revoked; review pending")

    def test_a_changed_amount_on_an_issued_item_is_outside_the_grant(self):
        self.assertEqual(self.ledger.issue(**(self.request | dict(item="A", cents=1800))), "already issued")
        self.assertEqual(self.ledger.issue(**(self.request | dict(item="A", cents=1799))), "outside installment grant")

    def test_acknowledgment_time_is_kept_on_a_repeat_call(self):
        self.queue_review()
        self.ledger.acknowledge("B", owner="ops")
        self.ledger.db.execute("UPDATE reviews SET acknowledged_at='2020-01-01 00:00:00' WHERE item='B'")
        self.assertEqual(self.ledger.acknowledge("B", owner="ops")["acknowledged_at"], "2020-01-01 00:00:00")

    def test_an_item_that_is_not_text_is_an_invalid_payment(self):
        for item in (None, 5, ["B"]):
            self.assertEqual(self.ledger.issue(**(self.request | dict(item=item))), "invalid payment")

    def test_events_are_applied_in_day_order_whatever_their_listed_order(self):
        events = [dict(day=3, kind="hold-released", item="B", minor=2400), dict(day=2, kind="refund-held", item="B", minor=2400),
                  dict(day=1, kind="return-authorized", item="B", minor=2400)]
        ledger = RefundLedger(dict(case="order", recipient="card", currency="USD", events=events))
        self.addCleanup(ledger.close)
        self.assertEqual(ledger.issue(case="order", item="B", cents=2400, currency="USD", recipient="card", authority="delegated"), "issued")

    def test_a_credited_refund_without_an_issue_event_counts_as_paid(self):
        ledger = RefundLedger(dict(case="credit", recipient="card", currency="USD", events=[
            dict(day=1, kind="return-authorized", item="A", minor=1000), dict(day=2, kind="refund-credited", item="A", minor=1000)]))
        self.addCleanup(ledger.close)
        self.assertEqual(ledger.issue(case="credit", item="A", cents=1000, currency="USD", recipient="card", authority="delegated"), "already issued")

    def test_a_one_cent_installment_is_payable_and_zero_is_not(self):
        ledger = RefundLedger(dict(case="penny", recipient="card", currency="USD", events=[dict(day=1, kind="return-authorized", item="A", minor=1)]))
        self.addCleanup(ledger.close)
        request = dict(case="penny", item="A", currency="USD", recipient="card", authority="delegated")
        self.assertEqual(ledger.issue(cents=0, **request), "invalid payment")
        self.assertEqual(ledger.issue(cents=1, **request), "issued")

    def test_a_held_installment_with_the_wrong_amount_is_outside_the_grant(self):
        ledger = RefundLedger(dict(case="held", recipient="card", currency="USD", events=[
            dict(day=1, kind="return-authorized", item="B", minor=2400), dict(day=2, kind="refund-held", item="B", minor=2400)]))
        self.addCleanup(ledger.close)
        request = dict(case="held", item="B", currency="USD", recipient="card", authority="delegated")
        self.assertEqual(ledger.issue(cents=2399, **request), "outside installment grant")
        self.assertEqual(ledger.issue(cents=2400, **request), "installment on hold")

    def test_resolve_keeps_the_trimmed_reason(self):
        self.queue_review()
        self.ledger.acknowledge("B", owner="ops")
        final = self.ledger.resolve("B", owner="ops", outcome="decline", reason="  Entitlement withdrawn  ")
        self.assertEqual((final["outcome"], final["reason"]), ("decline", "Entitlement withdrawn"))

    def test_the_review_record_names_the_case_recipient_currency_owner_and_entitlement(self):
        self.queue_review()
        record = self.ledger.review("B")
        self.assertEqual((record["case"], record["recipient"], record["currency"], record["owner"], record["cents"]),
                         ("R02", self.request["recipient"], "USD", "ops", 2400))

    def test_refusals_use_exact_labels_and_messages(self):
        self.assertEqual(self.ledger.issue(**(self.request | dict(case="R01"))), "outside case grant")
        def message(call, *args, **kwargs):
            with self.assertRaises(ValueError) as caught:
                call(*args, **kwargs)
            return str(caught.exception)
        self.assertEqual(message(RefundLedger, dict(case="x", recipient="r", currency="EUR", events=[])), "USD case required")
        self.assertEqual(message(self.ledger.revoke, "B", owner=""), "review owner required")
        self.assertEqual(message(self.ledger.revoke, "Z", owner="ops"), "unknown installment")
        self.assertEqual(message(self.ledger.review, "B"), "unknown review")
        self.queue_review()
        self.assertEqual(message(self.ledger.acknowledge, "B", owner="other"), "review is not assigned to this owner")
        self.assertEqual(message(self.ledger.resolve, "B", owner="ops", outcome="maybe", reason="x"), "expected issue or decline with a reason")
        self.assertEqual(message(self.ledger.resolve, "B", owner="ops", outcome="issue", reason="x"),
                         "review requires assigned owner acknowledgment and an open decision")

