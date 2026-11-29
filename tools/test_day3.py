"""Exercise the packaged Day 3 service over loopback with a disposable SQLite file."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from pathlib import Path
import http.client
import json
import os
import re
import secrets
import sqlite3
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]


@contextmanager
def service(directory, token):
    jar, = (ROOT / "target").glob("*.jar")
    java = Path(os.environ["JAVA_HOME"]) / "bin" / "java"
    with (directory / "startup.log").open("wb") as output:
        process = subprocess.Popen([java, "-jar", jar, "--server.port=0"],
                                   cwd=directory, stdout=output, stderr=subprocess.STDOUT,
                                   env=dict(os.environ, LEDGER_ADMIN_TOKEN=token))
    try:
        for _ in range(300):
            match = re.search(r"Tomcat started on port (\d+)", (directory / "startup.log").read_text(errors="replace"))
            if match:
                yield int(match[1])
                return
            if process.poll() is not None:
                raise RuntimeError("Server startup failed")
            time.sleep(0.2)
        raise TimeoutError("Server did not start")
    finally:
        process.terminate()
        process.wait(timeout=15)


def run(directory):
    admin = secrets.token_urlsafe(32)
    def call(method, path, status, body=None, token=None, key=None):
        headers = {}
        if token:
            headers["Authorization"] = "Bearer " + token
        if key:
            headers["Idempotency-Key"] = key
        if body is not None:
            headers["Content-Type"] = "application/json"
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=15)
        try:
            conn.request(method, path, None if body is None else json.dumps(body), headers)
            response = conn.getresponse()
            raw = response.read()
            assert response.status in (status if isinstance(status, tuple) else (status,)), (path,response.status,raw)
            return json.loads(raw), response.headers, raw
        finally:
            conn.close()

    with service(directory, admin) as port:
        for data,media,status,code in [
            (b'{"name":"a","name":"b"}',"application/json",400,"invalid_json"),
            (b'{"name":"a"} {}',"application/json",400,"invalid_json"),
            (b'{"name":"a","extra":1}',"application/json",400,"invalid_fields"),
            (b'{"name":"a"}',"text/plain",415,"unsupported_media_type"),
            (b'x'*16385,"application/json",413,"body_too_large"),
        ]:
            conn=http.client.HTTPConnection("127.0.0.1",port,timeout=10)
            try:
                conn.request("POST","/users",data,{"Content-Type":media})
                response=conn.getresponse()
                assert response.status==status and json.load(response)["error"]["code"]==code
            finally:
                conn.close()
        assert call("POST","/health",405)[1]["Allow"]=="GET"
        assert call("GET","/health?extra=1",400)[0]["error"]["code"]=="query_not_allowed"
        a,b = [call("POST","/users",201,{"name":name})[0]["token"] for name in ("Asha","Ben")]
        wa,wb = [call("POST","/wallets",201,{"currency":"INR"},token)[0]["wallet_id"] for token in (a,b)]
        assert call("GET","/wallets/"+wa,200,token=a)[0]["balance_minor"] == 0
        call("GET","/wallets/"+wa,401)
        call("POST","/admin/fund",403,{"wallet_id":wa,"amount_minor":1},a,"denied")
        call("POST","/wallets",409,{"currency":"INR"},a)
        call("GET","/wallets/"+wa,403,token=b)
        call("POST","/admin/fund",201,{"wallet_id":wa,"amount_minor":10000},admin,"fund")
        payload = {"from_wallet_id":wa,"to_wallet_id":wb,"amount_minor":3000}
        post = lambda body,key,status: call("POST","/transfers",status,body,a,key)
        for invalid in [0,-1,1.25,"3",True,2**63]:
            assert post(dict(payload,amount_minor=invalid),"invalid",400)[0]["error"]["code"]=="invalid_amount"
        assert post(dict(payload,to_wallet_id=wa),"same",400)[0]["error"]["code"]=="same_wallet"
        call("POST","/transfers",403,payload,b,"owner")
        other=call("POST","/wallets",201,{"currency":"USD"},b)[0]["wallet_id"]
        assert post(dict(payload,to_wallet_id=other),"cross",400)[0]["error"]["code"]=="currency_mismatch"
        with ThreadPoolExecutor(2) as pool:
            first,again = list(pool.map(lambda _: post(payload,"K",201),range(2)))
        assert first[2]==again[2] and {first[1]["Idempotent-Replayed"],again[1]["Idempotent-Replayed"]}=={"true","false"}
        assert first[0]["from_balance_minor"]==7000 and first[0]["to_balance_minor"]==3000
        assert post(dict(payload,amount_minor=4000),"K",409)[0]["error"]["code"]=="idempotency_key_reused"
        with ThreadPoolExecutor(2) as pool:
            outcomes=list(pool.map(lambda k: post(dict(payload,amount_minor=5000),k,(201,409))[0],["L","M"]))
        assert sum("transaction_id" in x for x in outcomes)==1
        assert any(x.get("error",{}).get("code")=="insufficient_funds" for x in outcomes)
        history=call("GET","/wallets/"+wa+"/entries",200,token=a)[0]
        assert history["wallet"]["balance_minor"]==2000 and len(history["entries"])==3
        assert call("GET","/wallets/"+wb,200,token=b)[0]["balance_minor"]==8000
    with service(directory,admin) as port:
        replay=post(dict(reversed(list(payload.items()))),"K",201)
        assert replay[2]==first[2] and replay[1]["Idempotent-Replayed"]=="true"
        with closing(sqlite3.connect(directory/"ledger.db",isolation_level=None)) as db:
            assert db.execute("SELECT balance_minor FROM accounts WHERE currency='INR' AND owner_id IS NULL").fetchone()==(-10000,)
            assert db.execute("SELECT count(*) FROM entries").fetchone()==(6,)
            db.execute("BEGIN IMMEDIATE")
            started=time.monotonic()
            try:
                assert post(dict(payload,amount_minor=1),"blocked",503)[0]["error"]["code"]=="busy"
                assert 4.5 <= time.monotonic()-started < 8
            finally:
                db.execute("ROLLBACK")
            assert not db.execute("SELECT 1 FROM retries WHERE retry_key='blocked'").fetchone()
            stages=[("INSERT","postings",""),("INSERT","entries","WHEN NEW.side='debit'"),
                    ("INSERT","entries","WHEN NEW.side='credit'"),("UPDATE","accounts",""),
                    ("INSERT","retries","")]
            def snapshot():
                return [db.execute("SELECT * FROM "+table+" ORDER BY rowid").fetchall()
                        for table in ("postings","entries","accounts","retries")]
            for operation,table,condition in stages:
                before=snapshot()
                db.execute(f"CREATE TRIGGER inject AFTER {operation} ON {table} {condition} BEGIN SELECT RAISE(ABORT,'fixture failure'); END")
                try:
                    post(dict(payload,amount_minor=1),"fault",500)
                finally:
                    db.execute("DROP TRIGGER inject")
                assert before==snapshot()
            post(dict(payload,amount_minor=1),"fault",201)
        left,right = [call("POST","/wallets",201,{"currency":"EUR"},token)[0]["wallet_id"] for token in (a,b)]
        call("POST","/admin/fund",201,{"wallet_id":left,"amount_minor":7000},admin,"ac3")
        spend={"from_wallet_id":left,"to_wallet_id":right,"amount_minor":5000}
        with ThreadPoolExecutor(2) as pool:
            results=list(pool.map(lambda k: post(spend,k,(201,409))[0],["ac3-a","ac3-b"]))
        assert sum("transaction_id" in x for x in results)==1
        assert any(x.get("error",{}).get("code")=="insufficient_funds" for x in results)
        assert call("GET","/wallets/"+left,200,token=a)[0]["balance_minor"]==2000
        assert call("GET","/wallets/"+right,200,token=b)[0]["balance_minor"]==5000
        small=dict(spend,amount_minor=1)
        conn=http.client.HTTPConnection("127.0.0.1",port)
        try:
            conn.request("POST","/transfers",json.dumps(small),{"Content-Type":"application/json",
                         "Authorization":"Bearer "+a,"Idempotency-Key":"lost-response"})
        finally:
            conn.close()
        with closing(sqlite3.connect(directory/"ledger.db")) as db:
            for _ in range(100):
                saved=db.execute("SELECT response FROM retries WHERE retry_key='lost-response'").fetchone()
                if saved:
                    break
                time.sleep(0.05)
            assert saved, "Disconnected request did not reach commit"
            replay=post(small,"lost-response",201)
            assert replay[1]["Idempotent-Replayed"]=="true" and replay[2]==saved[0]
    print("PASS wallet ownership, balanced transfers, concurrent replay and spend, restart, lock timeout and rollback")


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as temp:
        run(Path(temp))
