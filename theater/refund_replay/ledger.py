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
            CREATE TABLE reviews (item TEXT PRIMARY KEY, owner TEXT NOT NULL);
            CREATE TABLE issued (item TEXT PRIMARY KEY, cents INTEGER NOT NULL);
        """)
        with self.db:
            for e in view["events"]:
                if e["kind"] == "return-authorized":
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
                ON CONFLICT(item) DO NOTHING
            """, (item, cents))
            if added.rowcount:
                return "issued"
            if self.db.execute("SELECT 1 FROM issued WHERE item=? AND cents=?", (item, cents)).fetchone():
                return "already issued"
            revoked = self.db.execute("SELECT owner FROM revoked WHERE item=?", (item,)).fetchone()
            if revoked:
                self.db.execute("INSERT OR IGNORE INTO reviews VALUES (?, ?)", (item, revoked[0]))
                return "grant revoked; review pending"
            return "outside installment grant"

    def close(self):
        self.db.close()

