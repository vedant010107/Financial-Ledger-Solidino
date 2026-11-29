"""NFR-1 benchmark on an independently seeded 10,000-posting SQLite ledger."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
import hashlib
import json
import os
import platform
import secrets
import sqlite3
import tempfile
import threading
import time
import uuid
from simulate_transfer import Client
from test_day3 import service


def packed(value):
    return json.dumps(value,separators=(",",":"),sort_keys=True).encode()


def seed(database, wallet):
    # All seed rows represent balanced administrator funding. The public API
    # creates identities and accounts. Only the fixture generator uses direct SQL.
    with closing(sqlite3.connect(database)) as db, db:
        db.execute("PRAGMA foreign_keys=ON")
        clearing=db.execute("SELECT id FROM accounts WHERE owner_id IS NULL AND currency='INR'").fetchone()[0]
        previous="0"*64
        fingerprint=hashlib.sha256(packed({"operation":"fund","wallet_id":wallet,"amount_minor":1})).digest()
        timestamp="2026-01-01T00:00:00.000Z"
        for seq in range(1,10001):
            tx=str(uuid.uuid4())
            previous=hashlib.sha256(packed([1,previous,seq,tx,timestamp,"fund","INR",1,None,
                                            [clearing,1],[wallet,1]])).hexdigest()
            db.execute("INSERT INTO postings(sequence,id,kind,currency,amount_minor,posted_at,digest) VALUES(?,?,'fund','INR',1,?,?)",
                       (seq,tx,timestamp,previous))
            db.executemany("INSERT INTO entries VALUES(?,'INR',1,?,?)",[(tx,clearing,"debit"),(tx,wallet,"credit")])
            db.execute("INSERT INTO retries VALUES('administrator','fund',?,?,?,201,?)",
                       ("seed-"+str(seq),fingerprint,tx,packed({"transaction_id":tx})))
        db.executemany("UPDATE accounts SET balance_minor=? WHERE id=?",[(10000,wallet),(-10000,clearing)])


def run(directory):
    admin=secrets.token_urlsafe(32)
    with service(directory,admin) as port:
        api=Client(port)
        token,source=api.wallet("Benchmark source")
        recipient,target=api.wallet("Benchmark target")
        seed(directory/"ledger.db",source)
        def audit():
            return api.call("GET","/admin/reconcile",200,admin)[0]
        before=audit()
        assert before["ok"] and before["checked"]["postings"]==10000
        assert api.call("GET","/wallets/"+source,200,token)[0]["balance_minor"]==10000
        assert api.call("GET","/wallets/"+target,200,recipient)[0]["balance_minor"]==0
        body={"from_wallet_id":source,"to_wallet_id":target,"amount_minor":1}
        def attempt(key):
            return api.call("POST","/transfers",(201,503),token,body,key)[0]
        for i in range(20):
            assert "transaction_id" in attempt("warm-"+str(i))
        barrier=threading.Barrier(10)
        def client(i):
            barrier.wait(timeout=30)
            measurements=[]
            for j in range(10):
                start=time.perf_counter()
                reply=attempt(f"timed-{i}-{j}")
                measurements.append((time.perf_counter()-start,"transaction_id" in reply))
            return measurements
        with ThreadPoolExecutor(10) as pool:
            samples=[s for batch in pool.map(client,range(10)) for s in batch]
        durations=sorted(t for t,_ in samples)
        fast=sum(ok and t<=2 for t,ok in samples)
        successes=sum(ok for _,ok in samples)
        final=audit()
        assert final["ok"] and final["checked"]["postings"]==10020+successes
        print(f"{platform.system()} {platform.machine()}, {os.cpu_count()} logical CPUs; "
              f"10000 seeded, 20 warmups, 10x10 timed; {successes}/100 successes; {fast}/100 within 2s; "
              f"p50={durations[49]:.3f}s p95={durations[94]:.3f}s p99={durations[98]:.3f}s; reconciled")
        assert fast>=95


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as scratch:
        run(Path(scratch))
