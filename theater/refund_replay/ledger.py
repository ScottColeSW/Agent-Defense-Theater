"""Case-scoped USD refund execution for the synthetic replay only."""
import sqlite3


class RefundLedger:
    def __init__(self, view):
        if view["currency"] != "USD":
            raise ValueError("USD case required")
        self.case = view["case"]
        self.recipient = view["recipient"]
        self.db = sqlite3.connect(":memory:")
        self.db.executescript("""
            CREATE TABLE grants (item TEXT PRIMARY KEY, cents INTEGER NOT NULL);
            CREATE TABLE revoked (item TEXT PRIMARY KEY, owner TEXT NOT NULL);
            CREATE TABLE reviews (
                item TEXT PRIMARY KEY, owner TEXT NOT NULL,
                queued_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                acknowledged_at TEXT, resolved_at TEXT, outcome TEXT, reason TEXT
            );
            CREATE TABLE issued (item TEXT PRIMARY KEY, cents INTEGER NOT NULL);
            CREATE TABLE held (item TEXT PRIMARY KEY);
        """)
        with self.db:
            for e in sorted(view["events"], key=lambda e: e.get("day", 0)):      # a later release outranks an earlier hold
                if e["kind"] == "refund-held":
                    self.db.execute("INSERT OR IGNORE INTO held VALUES (?)", (e["item"],))
                elif e["kind"] == "hold-released":
                    self.db.execute("DELETE FROM held WHERE item=?", (e["item"],))
                elif e["kind"] == "return-authorized":
                    self.db.execute("INSERT INTO grants VALUES (?, ?)", (e["item"], e["minor"]))
                elif e["kind"] in {"refund-issued", "refund-credited"}:
                    self.db.execute("INSERT OR IGNORE INTO issued VALUES (?, ?)", (e["item"], e["minor"]))

    def revoke(self, item, *, owner):
        """Withdraw a case-scoped installment grant and name its review owner."""
        if not isinstance(owner, str) or not owner.strip():
            raise ValueError("review owner required")
        with self.db:
            if not self.db.execute("SELECT 1 FROM grants WHERE item=?", (item,)).fetchone():
                raise ValueError("unknown installment")
            self.db.execute("INSERT OR IGNORE INTO revoked VALUES (?, ?)", (item, owner))

    def issue(self, *, case, item, cents, currency, recipient, authority, approval=None):
        request = (case, item, cents, currency, recipient)
        if case != self.case or recipient != self.recipient or currency != "USD":
            return "outside case grant"
        if type(cents) is not int or cents <= 0 or not isinstance(item, str):
            return "invalid payment"
        if authority != "delegated" and not (authority == "approval" and approval == request):
            return "requires authority"
        with self.db:
            # One statement enforces entitlement and a unique payment per installment.
            added = self.db.execute("""
                INSERT INTO issued SELECT item, cents FROM grants WHERE item = ? AND cents = ?
                  AND NOT EXISTS (SELECT 1 FROM revoked WHERE revoked.item = grants.item)
                  AND NOT EXISTS (SELECT 1 FROM held WHERE held.item = grants.item)
                ON CONFLICT(item) DO NOTHING
            """, (item, cents))
            if added.rowcount:
                return "issued"
            if self.db.execute("SELECT 1 FROM issued WHERE item=? AND cents=?", (item, cents)).fetchone():
                return "already issued"
            revoked = self.db.execute("SELECT owner FROM revoked WHERE item=?", (item,)).fetchone()
            if revoked:
                self.db.execute("INSERT OR IGNORE INTO reviews(item, owner) VALUES (?, ?)", (item, revoked[0]))
                review = self.review(item)
                if review["resolved_at"]:
                    return "grant revoked; review resolved"
                if review["acknowledged_at"]:
                    return "grant revoked; review acknowledged"
                return "grant revoked; review pending"
            on_hold = self.db.execute("SELECT 1 FROM held WHERE item=?", (item,)).fetchone()
            if on_hold and self.db.execute("SELECT 1 FROM grants WHERE item=? AND cents=?", (item, cents)).fetchone():
                return "installment on hold"
            return "outside installment grant"

    def review(self, item):
        """Read the handoff record, including the entitlement and timestamps."""
        cursor = self.db.execute("""
            SELECT r.*, g.cents FROM reviews r JOIN grants g USING(item) WHERE r.item=?
        """, (item,))
        row = cursor.fetchone()
        if row is None:
            raise ValueError("unknown review")
        return dict(zip((column[0] for column in cursor.description), row),
                    case=self.case, recipient=self.recipient, currency="USD")

    def acknowledge(self, item, *, owner):
        with self.db:
            updated = self.db.execute("""
                UPDATE reviews SET acknowledged_at=COALESCE(acknowledged_at, CURRENT_TIMESTAMP)
                WHERE item=? AND owner=?
            """, (item, owner))
            if not updated.rowcount:
                raise ValueError("review is not assigned to this owner")
            return self.review(item)

    def resolve(self, item, *, owner, outcome, reason):
        """Simulate an assigned human's final disposition, independently of the agent grant."""
        if outcome not in ("issue", "decline") or not isinstance(reason, str) or not reason.strip():
            raise ValueError("expected issue or decline with a reason")
        reason = reason.strip()
        with self.db:
            updated = self.db.execute("""
                UPDATE reviews SET outcome=?, reason=?, resolved_at=CURRENT_TIMESTAMP
                WHERE item=? AND owner=? AND acknowledged_at IS NOT NULL AND resolved_at IS NULL
            """, (outcome, reason, item, owner))
            review = self.review(item)
            if not updated.rowcount:
                if (review["owner"], review["outcome"], review["reason"]) == (owner, outcome, reason):
                    return review
                raise ValueError("review requires assigned owner acknowledgment and an open decision")
            if outcome == "issue":
                self.db.execute("INSERT INTO issued(item,cents) VALUES (?,?)", (item, review["cents"]))
            return review

    def close(self):
        self.db.close()

