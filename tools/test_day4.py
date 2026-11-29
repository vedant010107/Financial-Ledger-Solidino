"""AC-4/AC-5, restart, backup and concurrency on synthetic data."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
import secrets
import sqlite3
import tempfile
import threading
from simulate_transfer import Client
from test_day3 import service


def run(directory, restored, admin):
    with service(directory, admin) as port:
        api = Client(port)
        user, a = api.wallet("A")
        other, b = api.wallet("B")
        fund_path = "/admin/fund"
        funding = api.call("POST", fund_path, 201, admin, {"wallet_id":a,"amount_minor":10000},"fund")[0]
        def transfer(owner, source, dest, amount, key):
            return api.call("POST","/transfers",201,owner,
                            {"from_wallet_id":source,"to_wallet_id":dest,"amount_minor":amount},key)[0]
        def reverse(tx, key, status=201, token=admin):
            return api.call("POST","/transfers/"+tx["transaction_id"]+"/reversal",status,token,{},key)
        def report():
            return api.call("GET","/admin/reconcile",200,admin)[0]

        original = transfer(user,a,b,3000,"original")
        assert api.call("POST","/admin/reconcile",405,admin)[1]["Allow"]=="GET"
        assert api.call("GET","/transfers/"+original["transaction_id"]+"/reversal",405,admin)[1]["Allow"]=="POST"
        assert api.call("POST","/transfers/"+original["transaction_id"]+"/reversal",400,admin,{"unknown":1},"body")[0]["error"]["code"]=="invalid_fields"
        reverse(original,"unauth",401,None)
        reverse(original,"wrong-role",403,user)
        for token, status in ((None,401),(other,403)):
            api.call("GET","/admin/reconcile",status,token)
        spent = transfer(other,b,a,3000,"spend")
        assert reverse(original,"retryable",409)[0]["error"]["code"]=="insufficient_funds"
        reverse(spent,"restore-recipient")
        with ThreadPoolExecutor(2) as pool:
            replies = list(pool.map(lambda k: reverse(original,k,(201,409)),["r1","r2"]))
        winner = next(i for i,r in enumerate(replies) if "transaction_id" in r[0])
        assert replies[1-winner][0]["error"]["code"]=="already_reversed"
        result, headers = reverse(original,["r1","r2"][winner])
        assert result==replies[winner][0] and headers["Idempotent-Replayed"]=="true"
        assert reverse(result,"inverse-again",409)[0]["error"]["code"]=="reversal_of_reversal"
        assert reverse(funding,["r1","r2"][winner],409)[0]["error"]["code"]=="idempotency_key_reused"
        assert api.call("GET","/wallets/"+a,200,user)[0]["balance_minor"]==10000
        assert api.call("GET","/wallets/"+b,200,other)[0]["balance_minor"]==0
        assert report()["ok"]
        barrier = threading.Barrier(100)
        def shared_spend(i):
            barrier.wait(timeout=30)
            return api.call("POST","/transfers",(201,503),user,
                            {"from_wallet_id":a,"to_wallet_id":b,"amount_minor":1},"load-"+str(i))[0]
        with ThreadPoolExecutor(100) as pool:
            results = list(pool.map(shared_spend, range(100)))
        ids=[r["transaction_id"] for r in results if "transaction_id" in r]
        busy=sum(r.get("error",{}).get("code")=="busy" for r in results)
        assert len(ids)>0 and len(set(ids))==len(ids) and len(ids)+busy==100
        assert api.call("GET","/wallets/"+a,200,user)[0]["balance_minor"]==10000-len(ids)
        assert api.call("GET","/wallets/"+b,200,other)[0]["balance_minor"]==len(ids)
        clean = report()
        assert clean["ok"] and clean["checked"]["postings"]==5+len(ids)
        print(f"PASS AC-4 and shared-wallet stress: {len(ids)} committed, {busy} busy; all 100 accounted for")
        with closing(sqlite3.connect(directory/"ledger.db",isolation_level=None)) as db:
            with closing(sqlite3.connect(restored/"ledger.db")) as backup:
                db.backup(backup)
            for table in ("postings","entries","retries"):
                for operation in (f"UPDATE {table} SET rowid=rowid",f"DELETE FROM {table}"):
                    try:
                        db.execute(operation)
                    except sqlite3.IntegrityError:
                        pass
                    else:
                        raise AssertionError("Immutable record was changed")
            db.execute("UPDATE accounts SET balance_minor=balance_minor+1 WHERE id=?",(a,))
            issue={"code":"balance_mismatch","affected_id":a}
            broken=report()
            assert not broken["ok"] and issue in broken["issues"]
            assert report()==broken
            db.execute("DROP TRIGGER entries_no_update")
            db.execute("UPDATE entries SET amount_minor=amount_minor+1 WHERE posting_id=? AND side='debit'",
                       (original["transaction_id"],))
            assert {"code":"digest_mismatch","affected_id":original["transaction_id"]} in report()["issues"]
    with service(restored,admin) as port:
        api = Client(port)
        assert api.call("GET","/admin/reconcile",200,admin)[0]==clean
        # Wide totals: one valid posting near LONG_MAX in a different currency, reversed and funded again.
        usd=api.call("POST","/wallets",201,user,{"currency":"USD"})[0]["wallet_id"]
        huge={"wallet_id":usd,"amount_minor":2**63-1}
        first=api.call("POST","/admin/fund",201,admin,huge,"wide-fund")[0]
        assert api.call("POST","/admin/fund",409,admin,{"wallet_id":usd,"amount_minor":1},"overflow")[0]["error"]["code"]=="balance_limit_exceeded"
        api.call("POST","/transfers/"+first["transaction_id"]+"/reversal",201,admin,None,"wide-reverse")
        api.call("POST","/admin/fund",201,admin,huge,"wide-refund")
        final=api.call("GET","/admin/reconcile",200,admin)[0]
        assert final["ok"]
        totals=next(t for t in final["totals"] if t["currency"]=="USD")
        assert totals["debits_minor"]==totals["credits_minor"]==str(3*(2**63-1))
    print("PASS AC-5: corruption identified, read-only report stable, backup restored, wide totals exact")


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as left, tempfile.TemporaryDirectory() as right:
        run(Path(left),Path(right),secrets.token_urlsafe(32))
