"""AC-5 acceptance independent of the reversal workstream."""
from contextlib import closing
from pathlib import Path
import secrets
import sqlite3
import tempfile

from ledger_client import Client
from test_day3 import service


def verify(directory, restored):
    admin = secrets.token_urlsafe(32)
    path = "/admin/reconcile"
    with service(directory, admin) as port:
        api = Client(port)
        owner, wallet = api.wallet("Audit source")
        _, recipient = api.wallet("Audit destination")
        api.call("GET", path, 401)
        api.call("GET", path, 403, owner)
        amount = 2**63 - 1
        api.call("POST", "/admin/fund", 201, admin, {"wallet_id": wallet, "amount_minor": amount}, "seed")
        posting, _ = api.call("POST", "/transfers", 201, owner, {
            "from_wallet_id": wallet, "to_wallet_id": recipient, "amount_minor": amount
        }, "transfer")
        clean, _ = api.call("GET", path, 200, admin)
        assert clean["ok"] and clean["checked"]["entries"] == 4
        totals = next(row for row in clean["totals"] if row["currency"] == "INR")
        assert totals["debits_minor"] == totals["credits_minor"] == str(amount * 2)
        with closing(sqlite3.connect(directory / "ledger.db", isolation_level=None)) as db:
            with closing(sqlite3.connect(restored / "ledger.db")) as backup:
                db.backup(backup)
            db.execute("UPDATE accounts SET balance_minor=1 WHERE id=?", (wallet,))
            damaged, _ = api.call("GET", path, 200, admin)
            assert not damaged["ok"] and {"code":"balance_mismatch", "affected_id":wallet} in damaged["issues"]
            assert damaged == api.call("GET", path, 200, admin)[0]
            db.execute("DROP TRIGGER entries_no_update")
            db.execute("UPDATE entries SET amount_minor=1 WHERE posting_id=? AND side='credit'", (posting["transaction_id"],))
            report, _ = api.call("GET", path, 200, admin)
            assert {"code":"digest_mismatch", "affected_id":posting["transaction_id"]} in report["issues"]
    with service(restored, admin) as port:
        assert Client(port).call("GET", path, 200, admin)[0] == clean
    print("PASS reconciliation authorization, wide totals, corruption detection and snapshot restore")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as source, tempfile.TemporaryDirectory() as target:
        verify(Path(source), Path(target))
