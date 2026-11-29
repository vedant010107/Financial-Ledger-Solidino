"""Day 4 product skill. Run against a fresh disposable copy of the packaged service."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import secrets
import tempfile

from test_day3 import service


from ledger_client import Client


def simulate(directory, admin):
    with service(directory, admin) as port:
        api = Client(port)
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


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as scratch:
        simulate(Path(scratch), secrets.token_urlsafe(32))
