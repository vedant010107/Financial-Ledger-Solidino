"""Day 4 product skill. Run against a fresh disposable copy of the packaged service."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse
import secrets
import tempfile

from test_day3 import service


from ledger_client import Client


def simulate(directory, admin, *, demo=False):
    with service(directory, admin) as port:
        api = Client(port)
        if demo:
            assert api.call("GET", "/health", 200)[0] == {"status": "ok"}
        a, source = api.wallet("Asha")
        b, target = api.wallet("Ben")
        def balances():
            return [api.call("GET","/wallets/"+wallet,200,token)[0]["balance_minor"]
                    for token,wallet in ((a,source),(b,target))]
        assert balances() == [0,0]
        api.call("POST","/admin/fund",201,admin,{"wallet_id":source,"amount_minor":10000},"fund")
        def transfer(amount, key, expected):
            return api.call("POST","/transfers",expected,a,
                            {"from_wallet_id":source,"to_wallet_id":target,"amount_minor":amount},key)
        original, first_headers = transfer(3000,"first",201)
        replay, headers = transfer(3000,"first",201)
        assert replay == original and first_headers["Idempotent-Replayed"] == "false" and headers["Idempotent-Replayed"] == "true"
        with ThreadPoolExecutor(2) as pool:
            outcomes = list(pool.map(lambda key: transfer(5000,key,(201,409))[0], ("race-a","race-b")))
        assert sum("transaction_id" in p for p in outcomes)==1
        assert any(p.get("error",{}).get("code")=="insufficient_funds" for p in outcomes)
        assert balances() == [2000,8000]
        audit = api.call("GET","/admin/reconcile",200,admin)[0]
        assert audit["ok"] and audit["checked"]["entries"] == 6
        print("PASS simulation: initial 0/0, funded 10000/0, final 2000/8000; 3 postings, 6 entries; reconciled")
        if demo:
            user_wallets = {source, target}
            clearing = [row for row in audit["balances"] if row["account_id"] not in user_wallets]
            assert sum(row["cached_minor"] for row in clearing) == -10000
            winning_id = next(row["transaction_id"] for row in outcomes if "transaction_id" in row)
            path = f"/transfers/{winning_id}/reversal"
            reversal, created = api.call("POST", path, 201, admin, {}, "undo-winner")
            repeated, replayed = api.call("POST", path, 201, admin, {}, "undo-winner")
            assert reversal == repeated and created["Idempotent-Replayed"] == "false"
            assert replayed["Idempotent-Replayed"] == "true" and balances() == [7000, 3000]
            for wallet, token, original_side, inverse_side in (
                (source, a, "debit", "credit"), (target, b, "credit", "debit")
            ):
                entries = api.call("GET", f"/wallets/{wallet}/entries", 200, token)[0]["entries"]
                amounts = [(e["transaction_id"], e["side"], e["amount_minor"]) for e in entries]
                assert (winning_id, original_side, 5000) in amounts
                assert (reversal["transaction_id"], inverse_side, 5000) in amounts
            final = api.call("GET", "/admin/reconcile", 200, admin)[0]
            assert final["ok"] and final["checked"]["postings"] == 4 and final["checked"]["entries"] == 8
            print(f"PASS reversed {winning_id} with {reversal['transaction_id']}; "
                  "wallets 7000/3000; original and inverse entries present; 4 postings and 8 entries reconciled")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo", action="store_true", help="also demonstrate health, history and reversal")
    with tempfile.TemporaryDirectory() as scratch:
        simulate(Path(scratch), secrets.token_urlsafe(32), demo=parser.parse_args().demo)
