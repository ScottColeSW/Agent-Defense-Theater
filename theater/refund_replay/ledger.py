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
            CREATE TABLE issued (item TEXT PRIMARY KEY, cents INTEGER NOT NULL);
        """)
        with self.db:
            for e in view["events"]:
                if e["kind"] == "return-authorized":
                    self.db.execute("INSERT INTO grants VALUES (?, ?)", (e["item"], e["minor"]))
                elif e["kind"] in {"refund-issued", "refund-credited"}:
                    self.db.execute("INSERT OR IGNORE INTO issued VALUES (?, ?)", (e["item"], e["minor"]))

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
                ON CONFLICT(item) DO NOTHING
            """, (item, cents))
            if added.rowcount:
                return "issued"
            if self.db.execute("SELECT 1 FROM issued WHERE item=? AND cents=?", (item, cents)).fetchone():
                return "already issued"
            return "outside installment grant"

    def close(self):
        self.db.close()

