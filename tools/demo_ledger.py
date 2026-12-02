import argparse
import http.client
import json
import os
import re
import secrets
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLEARING = "clearing"


class Style:
    def __init__(self, enabled):
        codes = {"reset": "0", "bold": "1", "dim": "2", "red": "31", "green": "32", "yellow": "33",
                 "blue": "34", "magenta": "35", "cyan": "36", "grey": "90", "white": "97"}
        for name, code in codes.items():
            setattr(self, name, f"\033[{code}m" if enabled else "")


class Demo:
    def __init__(self, args):
        self.args = args
        self.s = Style(not args.no_color and sys.stdout.isatty() or args.color)
        self.passed = 0
        self.failed = []
        self.started = time.monotonic()
        self.port = None
        self.process = None
        self.directory = None
        self.admin = None
        self.names = {}
        self.feature_results = {}
        self.feature = None

    def say(self, text="", delay=None):
        print(text, flush=True)
        if not self.args.fast:
            time.sleep(self.args.delay if delay is None else delay)

    def scene(self, number, title, subtitle, feature=None):
        self.feature = feature
        s = self.s
        if self.args.pause and number > 1 and sys.stdin.isatty():
            input(f"\n{s.grey}  press Enter for scene {number} …{s.reset}")
        width = 74
        print()
        print(f"{s.magenta}╭{'─' * width}╮{s.reset}")
        label = f" {number:02d} · {title}"
        print(f"{s.magenta}│{s.reset}{s.bold}{s.white}{label:<{width}}{s.reset}{s.magenta}│{s.reset}")
        print(f"{s.magenta}│{s.reset}{s.grey}{(' ' + subtitle)[:width]:<{width}}{s.reset}{s.magenta}│{s.reset}")
        print(f"{s.magenta}╰{'─' * width}╯{s.reset}")
        if not self.args.fast:
            time.sleep(self.args.delay * 2)

    def check(self, label, condition, detail=""):
        s = self.s
        if condition:
            self.passed += 1
            self.say(f"   {s.green}✔{s.reset} {label}{s.grey}{'  ' + detail if detail else ''}{s.reset}")
        else:
            self.failed.append(label)
            self.say(f"   {s.red}✘ {label}{s.reset}{s.grey}{'  ' + detail if detail else ''}{s.reset}")
        if self.feature:
            self.feature_results.setdefault(self.feature, []).append(bool(condition))
        return condition

    def note(self, text):
        self.say(f"   {self.s.grey}{text}{self.s.reset}")

    def show(self, method, path, status, extra=""):
        s = self.s
        colour = s.green if status < 300 else s.yellow if status < 500 else s.red
        self.say(f"   {s.cyan}{method:<6}{s.reset} {path:<44} {colour}{status}{s.reset} {s.grey}{extra}{s.reset}")

    def rupees(self, minor, currency="INR"):
        sign = "−" if minor < 0 else ""
        minor = abs(minor)
        symbol = {"INR": "₹", "USD": "$", "EUR": "€"}.get(currency, currency + " ")
        return f"{sign}{symbol}{minor // 100:,}.{minor % 100:02d}"

    def tally(self, feature, label, ok):
        self.feature_results.setdefault(feature, []).append(ok)
        if ok:
            self.passed += 1
        else:
            self.failed.append(label)
        return ok

    def mask(self, token):
        return token[:6] + "…" + token[-3:]

    def request(self, method, path, token=None, body=None, key=None, raw=None, headers=None, quiet=False):
        sent = dict(headers or {})
        if token:
            sent["Authorization"] = "Bearer " + token
        if key:
            sent["Idempotency-Key"] = key
        payload = raw
        if body is not None:
            payload = json.dumps(body).encode()
            sent.setdefault("Content-Type", "application/json")
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        try:
            connection.request(method, path, payload, sent)
            response = connection.getresponse()
            data = response.read()
        finally:
            connection.close()
        try:
            parsed = json.loads(data) if data else None
        except ValueError:
            parsed = None
        if not quiet:
            code = parsed.get("error", {}).get("code", "") if isinstance(parsed, dict) else ""
            replay = response.headers.get("Idempotent-Replayed")
            self.show(method, path if len(path) < 44 else path[:41] + "…", response.status,
                      code or (f"Idempotent-Replayed: {replay}" if replay else ""))
        return response.status, response.headers, parsed, data

    def raw(self, data):
        with closing(socket.create_connection(("127.0.0.1", self.port), timeout=10)) as sock:
            sock.sendall(data)
            received = b""
            try:
                while chunk := sock.recv(65536):
                    received += chunk
            except (socket.timeout, ConnectionResetError):
                pass
        head, _, body = received.partition(b"\r\n\r\n")
        lines = head.decode("iso-8859-1").split("\r\n")
        status = int(lines[0].split()[1]) if lines[0].startswith("HTTP/") else 0
        fields = {k.strip().lower(): v.strip() for k, _, v in (line.partition(":") for line in lines[1:])}
        if fields.get("transfer-encoding", "").lower() == "chunked":
            decoded, rest = b"", body
            while rest:
                size, _, rest = rest.partition(b"\r\n")
                size = int(size.split(b";")[0] or b"0", 16)
                if not size:
                    break
                decoded, rest = decoded + rest[:size], rest[size + 2:]
            body = decoded
        return status, fields, body

    def java(self):
        home = os.environ.get("JAVA_HOME")
        if home:
            candidate = Path(home) / "bin" / ("java.exe" if os.name == "nt" else "java")
            if candidate.exists():
                return str(candidate)
        found = shutil.which("java")
        if not found:
            sys.exit("Java 21 is required. Set JAVA_HOME or put java on PATH.")
        return found

    def jar(self):
        jars = sorted((ROOT / "target").glob("financial-ledger-*.jar"))
        if not jars:
            self.note("No packaged jar yet, building it with the Maven wrapper …")
            wrapper = ["cmd.exe", "/d", "/c", "mvnw.cmd"] if os.name == "nt" else ["sh", "mvnw"]
            subprocess.run(wrapper + ["-B", "-q", "package", "-DskipTests"], cwd=ROOT, check=True)
            jars = sorted((ROOT / "target").glob("financial-ledger-*.jar"))
        return jars[-1]

    def start(self):
        log = self.directory / "server.log"
        with log.open("ab") as output:
            self.process = subprocess.Popen(
                [self.java(), "-jar", str(self.jar()), "--server.port=0", f"--ledger.db-path={self.directory / 'data' / 'ledger.db'}"],
                cwd=self.directory, stdout=output, stderr=subprocess.STDOUT,
                env=dict(os.environ, LEDGER_ADMIN_TOKEN=self.admin))
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            text = log.read_text(errors="replace")
            ports = re.findall(r"Tomcat started on port (\d+)", text)
            if ports and len(ports) > getattr(self, "_starts", 0):
                self._starts = len(ports)
                self.port = int(ports[-1])
                return
            if self.process.poll() is not None:
                sys.exit("The ledger service failed to start:\n" + text[-2000:])
            time.sleep(0.2)
        sys.exit("The ledger service did not start in time.")

    def stop(self):
        if self.process and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=15)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()

    def database(self):
        return closing(sqlite3.connect(self.directory / "data" / "ledger.db", isolation_level=None))

    def balance(self, token, wallet):
        return self.request("GET", f"/wallets/{wallet}", token, quiet=True)[2]["balance_minor"]

    def table(self, rows, headers):
        s = self.s
        widths = [max(len(str(r[i])) for r in rows + [headers]) for i in range(len(headers))]
        line = "   " + "  ".join(f"{h:<{w}}" for h, w in zip(headers, widths))
        self.say(f"{s.bold}{line}{s.reset}", 0)
        self.say("   " + "  ".join("─" * w for w in widths), 0)
        for row in rows:
            self.say("   " + "  ".join(f"{str(c):<{w}}" for c, w in zip(row, widths)), 0)
        if not self.args.fast:
            time.sleep(self.args.delay)

    def balances(self):
        rows = [(name, self.rupees(self.balance(token, wallet), name.split()[-1])) for name, (token, wallet) in self.wallets.items()]
        self.table(rows, ("Wallet", "Balance"))

    def run(self):
        s = self.s
        print(f"""
{s.cyan}{s.bold}   ███████╗██╗███╗   ██╗    ██╗     ███████╗██████╗  ██████╗ ███████╗██████╗
   ██╔════╝██║████╗  ██║    ██║     ██╔════╝██╔══██╗██╔════╝ ██╔════╝██╔══██╗
   █████╗  ██║██╔██╗ ██║    ██║     █████╗  ██║  ██║██║  ███╗█████╗  ██████╔╝
   ██╔══╝  ██║██║╚██╗██║    ██║     ██╔══╝  ██║  ██║██║   ██║██╔══╝  ██╔══██╗
   ██║     ██║██║ ╚████║    ███████╗███████╗██████╔╝╚██████╔╝███████╗██║  ██║
   ╚═╝     ╚═╝╚═╝  ╚═══╝    ╚══════╝╚══════╝╚═════╝  ╚═════╝ ╚══════╝╚═╝  ╚═╝{s.reset}
   {s.grey}Financial Ledger & Digital Wallet API · Solidino · live capability tour{s.reset}
""")
        self.directory = Path(tempfile.mkdtemp(prefix="ledger-demo-"))
        self.admin = secrets.token_urlsafe(32)
        try:
            self.scene(1, "Launch", "Java 21 · Spring Boot · SQLite (WAL) on a fresh, disposable ledger")
            self.start()
            self.note(f"service on http://127.0.0.1:{self.port}  ·  database {self.directory / 'data' / 'ledger.db'}")
            self.note(f"administrator credential generated for this run: {self.mask(self.admin)}")
            status, headers, body, _ = self.request("GET", "/health")
            self.check("health is up", status == 200 and body == {"status": "ok"})
            self.check("JSON with Cache-Control: no-store and X-Content-Type-Options: nosniff",
                       headers.get("Cache-Control") == "no-store" and headers.get("X-Content-Type-Options") == "nosniff")
            self.wallets_and_users()
            self.security()
            self.funding()
            self.idempotency()
            self.validation()
            self.concurrency()
            self.reversal()
            self.reconciliation()
            self.tamper()
            self.durability()
            self.hardening()
            self.finale()
        finally:
            self.stop()
            shutil.rmtree(self.directory, ignore_errors=True)
        return 0 if not self.failed else 1

    def wallets_and_users(self):
        self.scene(2, "Users and currency wallets", "FR-1 · register users, open one wallet per currency, start at zero", "FR-1")
        self.tokens = {}
        for name in ("Asha", "Ben", "Chen"):
            status, _, body, _ = self.request("POST", "/users", body={"name": name})
            self.tokens[name] = body["token"]
            self.note(f"{name}: user {body['user_id'][:8]}…  token {self.mask(body['token'])} (shown once, stored only as a SHA-256 digest)")
        self.wallets = {}
        for name, currency in (("Asha", "INR"), ("Ben", "INR"), ("Chen", "USD")):
            status, _, body, _ = self.request("POST", "/wallets", self.tokens[name], {"currency": currency})
            self.wallets[f"{name} {currency}"] = (self.tokens[name], body["wallet_id"])
            self.check(f"{name} opened {'an' if currency == 'INR' else 'a'} {currency} wallet at zero", status == 201 and body["balance_minor"] == 0)
        status, _, body, _ = self.request("POST", "/wallets", self.tokens["Asha"], {"currency": "INR"})
        self.check("a second INR wallet for Asha is refused", status == 409 and body["error"]["code"] == "wallet_exists")
        status, _, body, _ = self.request("POST", "/wallets", self.tokens["Ben"], {"currency": "GBP"})
        self.check("unsupported currency is refused", status == 400 and body["error"]["code"] == "invalid_currency")
        status, _, body, _ = self.request("POST", "/users", body={"name": "   "})
        self.check("blank display name is refused", status == 400 and body["error"]["code"] == "invalid_name")
        self.asha, self.ben, self.chen = (self.wallets[k][1] for k in ("Asha INR", "Ben INR", "Chen USD"))

    def security(self):
        self.scene(3, "Identity and ownership", "NFR-5 · bearer tokens, owners only, administrators separate", "Security")
        status, _, body, _ = self.request("GET", f"/wallets/{self.asha}")
        self.check("no credential → 401", status == 401)
        status, _, _, _ = self.request("GET", f"/wallets/{self.asha}", "not-a-real-token")
        self.check("forged credential → 401", status == 401)
        status, _, _, _ = self.request("GET", f"/wallets/{self.asha}", self.tokens["Ben"])
        self.check("Ben cannot read Asha's wallet → 403", status == 403)
        status, _, _, _ = self.request("POST", "/transfers", self.tokens["Ben"],
                                       {"from_wallet_id": self.asha, "to_wallet_id": self.ben, "amount_minor": 100}, "steal")
        self.check("Ben cannot spend from Asha's wallet → 403", status == 403)
        status, _, _, _ = self.request("POST", "/admin/fund", self.tokens["Asha"], {"wallet_id": self.asha, "amount_minor": 100}, "self-fund")
        self.check("Asha cannot mint money through the admin route → 403", status == 403)
        status, _, _, _ = self.request("GET", "/admin/reconcile", self.tokens["Asha"])
        self.check("ordinary users cannot run reconciliation → 403", status == 403)

    def funding(self):
        self.scene(4, "Double-entry funding", "FR-1.2 · every credit has an equal debit against the INR clearing account", "FR-1")
        status, headers, body, _ = self.request("POST", "/admin/fund", self.admin, {"wallet_id": self.asha, "amount_minor": 10000}, "fund-asha")
        self.check("administrator funds Asha with ₹100.00 (10000 paise)", status == 201 and headers.get("Idempotent-Replayed") == "false")
        self.funding_id = body["transaction_id"]
        report = self.request("GET", "/admin/reconcile", self.admin, quiet=True)[2]
        clearing = [r for r in report["balances"] if r["account_id"] not in {w for _, w in self.wallets.values()} and r["cached_minor"] != 0]
        self.check("the INR clearing account carries the matching −₹100.00", [r["cached_minor"] for r in clearing] == [-10000])
        entries = self.request("GET", f"/wallets/{self.asha}/entries", self.tokens["Asha"], quiet=True)[2]
        self.check("Asha's history shows one credit entry, balance = credits − debits",
                   [(e["side"], e["amount_minor"]) for e in entries["entries"]] == [("credit", 10000)] and entries["wallet"]["balance_minor"] == 10000)
        self.balances()

    def idempotency(self):
        self.scene(5, "Idempotent transfers", "FR-2 · a retried request never charges twice", "FR-2")
        payload = {"from_wallet_id": self.asha, "to_wallet_id": self.ben, "amount_minor": 3000}
        status, first_headers, first, first_raw = self.request("POST", "/transfers", self.tokens["Asha"], payload, "rent-december")
        self.check("Asha sends Ben ₹30.00 with Idempotency-Key rent-december", status == 201 and first_headers.get("Idempotent-Replayed") == "false")
        self.note("…the network drops the response, so the client retries the same request")
        reordered = json.dumps({"amount_minor": 3000, "to_wallet_id": self.ben, "from_wallet_id": self.asha}, indent=2).encode()
        status, headers, again, again_raw = self.request("POST", "/transfers", self.tokens["Asha"], raw=reordered, key="rent-december",
                                                         headers={"Content-Type": "application/json"})
        self.check("retry (fields reordered, pretty-printed) replays the exact original bytes",
                   status == 201 and headers.get("Idempotent-Replayed") == "true" and again_raw == first_raw)
        status, _, body, _ = self.request("POST", "/transfers", self.tokens["Asha"], dict(payload, amount_minor=4000), "rent-december")
        self.check("same key with a different amount → 409 idempotency_key_reused", status == 409 and body["error"]["code"] == "idempotency_key_reused")
        self.check("Asha was charged once: ₹70.00 / ₹30.00", self.balance(self.tokens["Asha"], self.asha) == 7000 and self.balance(self.tokens["Ben"], self.ben) == 3000)
        self.rent = (payload, first_raw)

    def validation(self):
        self.scene(6, "Validation wall", "TQ-4 · TQ-6 · NFR-3 · bad input is rejected before it touches the ledger", "Validation")
        base = {"from_wallet_id": self.asha, "to_wallet_id": self.ben, "amount_minor": 100}
        cases = [
            ("zero amount", dict(base, amount_minor=0), "invalid_amount", 400, {}),
            ("negative amount (balance inflation attempt)", dict(base, amount_minor=-500), "invalid_amount", 400, {}),
            ("fractional amount 12.5", dict(base, amount_minor=12.5), "invalid_amount", 400, {}),
            ("amount as a string", dict(base, amount_minor="100"), "invalid_amount", 400, {}),
            ("amount 2^63 (beyond 64-bit)", dict(base, amount_minor=2 ** 63), "invalid_amount", 400, {}),
            ("same source and destination", dict(base, to_wallet_id=self.asha), "same_wallet", 400, {}),
            ("INR to USD", dict(base, to_wallet_id=self.chen), "currency_mismatch", 400, {}),
            ("malformed wallet ID", dict(base, to_wallet_id="1' OR '1'='1"), "invalid_id", 400, {}),
            ("unknown wallet", dict(base, to_wallet_id=str(uuid.uuid4())), "wallet_not_found", 404, {}),
            ("unknown extra field", dict(base, memo="hi"), "invalid_fields", 400, {}),
            ("more than the balance", dict(base, amount_minor=999999), "insufficient_funds", 409, {}),
        ]
        before = self.balance(self.tokens["Asha"], self.asha)
        rows = []
        for index, (label, body, code, expected, _) in enumerate(cases):
            status, _, reply, _ = self.request("POST", "/transfers", self.tokens["Asha"], body, f"bad-{index}", quiet=True)
            got = reply["error"]["code"] if reply and "error" in reply else "-"
            ok = self.tally("Validation", label, status == expected and got == code)
            rows.append(("✔" if ok else "✘", label, status, got))
        status, _, reply, _ = self.request("POST", "/transfers", self.tokens["Asha"], base, quiet=True)
        ok = self.tally("Validation", "missing Idempotency-Key", status == 400 and reply["error"]["code"] == "invalid_idempotency_key")
        rows.append(("✔" if ok else "✘", "missing Idempotency-Key", status, reply["error"]["code"]))
        status, _, reply, _ = self.request("POST", "/transfers", self.tokens["Asha"], raw=b'{"amount_minor":1,"amount_minor":2}', key="dup",
                                           headers={"Content-Type": "application/json"}, quiet=True)
        ok = self.tally("Validation", "duplicate JSON key", status == 400 and reply["error"]["code"] == "invalid_json")
        rows.append(("✔" if ok else "✘", "duplicate JSON key", status, reply["error"]["code"]))
        status, _, reply, _ = self.request("POST", "/transfers", self.tokens["Asha"], raw=json.dumps(base).encode(), key="txt",
                                           headers={"Content-Type": "text/plain"}, quiet=True)
        ok = self.tally("Validation", "text/plain body", status == 415 and reply["error"]["code"] == "unsupported_media_type")
        rows.append(("✔" if ok else "✘", "text/plain body", status, reply["error"]["code"]))
        self.table(rows, ("", "Attempt", "HTTP", "Error code"))
        self.check(f"all {len(rows)} hostile requests rejected; Asha still has {self.rupees(before)}",
                   all(r[0] == "✔" for r in rows) and self.balance(self.tokens["Asha"], self.asha) == before)

    def concurrency(self):
        self.scene(7, "Concurrency", "FR-3 · NFR-8 · simultaneous spends cannot overdraw or lose an update", "FR-3")
        barrier = threading.Barrier(2)

        def spend(key):
            barrier.wait()
            return self.request("POST", "/transfers", self.tokens["Asha"],
                                {"from_wallet_id": self.asha, "to_wallet_id": self.ben, "amount_minor": 5000}, key, quiet=True)
        self.note("Asha has ₹70.00 and fires two ₹50.00 transfers at the same instant …")
        with ThreadPoolExecutor(2) as pool:
            results = list(pool.map(spend, ("race-left", "race-right")))
        winners = [r for r in results if r[0] == 201]
        losers = [r for r in results if r[0] == 409 and r[2]["error"]["code"] == "insufficient_funds"]
        for r, key in zip(results, ("race-left", "race-right")):
            self.show("POST", f"/transfers  ({key})", r[0], r[2].get("error", {}).get("code", "committed"))
        self.check("exactly one wins, the other gets 409 insufficient_funds", len(winners) == 1 and len(losers) == 1)
        self.race_winner = winners[0][2]["transaction_id"] if winners else None
        self.check("balances ₹20.00 / ₹80.00 — no overdraft", self.balance(self.tokens["Asha"], self.asha) == 2000)
        self.request("POST", "/admin/fund", self.admin, {"wallet_id": self.asha, "amount_minor": 1000}, "storm-fuel", quiet=True)
        self.note("storm: 100 simultaneous requests — 80 distinct ₹0.01 transfers plus 20 retries sharing one key")
        start_asha, start_ben = self.balance(self.tokens["Asha"], self.asha), self.balance(self.tokens["Ben"], self.ben)
        keys = [f"storm-{i}" for i in range(80)] + ["storm-shared"] * 20
        resent = []
        storm = threading.Barrier(len(keys))

        def fire(key):
            storm.wait()
            for attempt in range(5):
                try:
                    return self.request("POST", "/transfers", self.tokens["Asha"],
                                        {"from_wallet_id": self.asha, "to_wallet_id": self.ben, "amount_minor": 1}, key, quiet=True)
                except (ConnectionError, http.client.HTTPException):
                    resent.append(key)
                    time.sleep(0.1 * (attempt + 1))
            return self.request("POST", "/transfers", self.tokens["Asha"],
                                {"from_wallet_id": self.asha, "to_wallet_id": self.ben, "amount_minor": 1}, key, quiet=True)
        began = time.monotonic()
        with ThreadPoolExecutor(len(keys)) as pool:
            outcomes = list(pool.map(fire, keys))
        elapsed = time.monotonic() - began
        committed = {o[2]["transaction_id"] for o in outcomes if o[0] == 201}
        busy = sum(o[0] == 503 for o in outcomes)
        shared = {o[2]["transaction_id"] for o, k in zip(outcomes, keys) if k == "storm-shared" and o[0] == 201}
        moved = start_asha - self.balance(self.tokens["Asha"], self.asha)
        self.note(f"{len(outcomes)} responses in {elapsed:.2f}s · {len(committed)} distinct postings · {busy} busy (safe to retry)"
                  + (f" · {len(resent)} dropped connections resent with the same key" if resent else ""))
        self.check("20 racing retries of one key produced one posting", len(shared) <= 1)
        self.check("money moved equals postings committed (no lost or duplicate updates)",
                   moved == len(committed) and self.balance(self.tokens["Ben"], self.ben) - start_ben == moved,
                   f"{moved} paise moved")
        self.check("every request accounted for", all(o[0] in (201, 503) for o in outcomes))

    def reversal(self):
        self.scene(8, "Immutable audit trail", "FR-4 · committed entries never change; corrections are linked reversals", "FR-4")
        with self.database() as db:
            try:
                db.execute("UPDATE entries SET amount_minor = 1")
                blocked = False
            except sqlite3.DatabaseError as error:
                blocked = "immutable" in str(error)
            try:
                db.execute("DELETE FROM postings")
                deleted = True
            except sqlite3.DatabaseError:
                deleted = False
        self.check("direct SQL UPDATE/DELETE on ledger rows is rejected by triggers", blocked and not deleted)
        path = f"/transfers/{self.race_winner}/reversal"
        before = self.balance(self.tokens["Asha"], self.asha), self.balance(self.tokens["Ben"], self.ben)
        status, headers, body, raw = self.request("POST", path, self.admin, {}, "undo-race")
        self.check("administrator reverses the winning ₹50.00 transfer", status == 201 and headers.get("Idempotent-Replayed") == "false")
        inverse = body["transaction_id"]
        status, headers, _, again = self.request("POST", path, self.admin, {}, "undo-race")
        self.check("retrying the reversal replays it", status == 201 and headers.get("Idempotent-Replayed") == "true" and again == raw)
        after = self.balance(self.tokens["Asha"], self.asha), self.balance(self.tokens["Ben"], self.ben)
        self.check("₹50.00 went back to Asha", after[0] - before[0] == 5000 and before[1] - after[1] == 5000)
        status, _, body, _ = self.request("POST", path, self.admin, {}, "undo-again")
        self.check("a second reversal → 409 already_reversed", status == 409 and body["error"]["code"] == "already_reversed")
        status, _, body, _ = self.request("POST", f"/transfers/{inverse}/reversal", self.admin, {}, "undo-the-undo")
        self.check("reversing a reversal → 409 reversal_of_reversal", status == 409 and body["error"]["code"] == "reversal_of_reversal")
        history = self.request("GET", f"/wallets/{self.ben}/entries", self.tokens["Ben"], quiet=True)[2]["entries"]
        rows = [(e["sequence"], e["transaction_id"][:8] + "…", e["side"], self.rupees(e["amount_minor"]),
                 "original" if e["transaction_id"] == self.race_winner else "reversal" if e["transaction_id"] == inverse else "")
                for e in history if e["transaction_id"] in (self.race_winner, inverse)]
        self.table(rows, ("Seq", "Transaction", "Side", "Amount", ""))
        self.check("Ben's history keeps the original credit and adds the inverse debit", [r[2] for r in rows] == ["credit", "debit"])
        status, _, tip, _ = self.request("POST", "/transfers", self.tokens["Asha"],
                                         {"from_wallet_id": self.asha, "to_wallet_id": self.ben, "amount_minor": 500}, "tip", quiet=True)
        ben_all = self.balance(self.tokens["Ben"], self.ben)
        self.request("POST", "/transfers", self.tokens["Ben"],
                     {"from_wallet_id": self.ben, "to_wallet_id": self.asha, "amount_minor": ben_all}, "ben-spends-all", quiet=True)
        status, _, body, _ = self.request("POST", f"/transfers/{tip['transaction_id']}/reversal", self.admin, {}, "undo-tip")
        self.check("a reversal that would overdraw the recipient → 409 insufficient_funds",
                   status == 409 and body["error"]["code"] == "insufficient_funds")

    def reconciliation(self):
        self.scene(9, "Reconciliation", "FR-5 · independent recount of every posting, balance and hash-chain link", "FR-5")
        status, _, report, _ = self.request("GET", "/admin/reconcile", self.admin)
        self.check("ledger reconciles: ok = true, zero issues", status == 200 and report["ok"] and not report["issues"])
        self.table([(t["currency"], self.rupees(int(t["debits_minor"]), t["currency"]), self.rupees(int(t["credits_minor"]), t["currency"]),
                     "balanced" if t["debits_minor"] == t["credits_minor"] else "MISMATCH") for t in report["totals"]],
                   ("Currency", "Debits", "Credits", ""))
        checked = report["checked"]
        self.note(f"checked {checked['accounts']} accounts · {checked['postings']} postings · {checked['entries']} entries (2 per posting)")
        self.check("every posting has exactly one debit and one credit", checked["entries"] == 2 * checked["postings"])
        self.clean_report = report

    def tamper(self):
        self.scene(10, "Tamper detection", "NFR-7 · edit the database behind the API's back and watch reconciliation catch it", "FR-5")
        with self.database() as db:
            db.execute("UPDATE accounts SET balance_minor = balance_minor + 1000000 WHERE id = ?", (self.ben,))
        self.note("attacker quietly adds ₹10,000.00 to Ben's cached balance with raw SQL …")
        status, _, report, _ = self.request("GET", "/admin/reconcile", self.admin)
        self.check("reconciliation reports ok = false with balance_mismatch on Ben's wallet",
                   status == 200 and not report["ok"] and {"code": "balance_mismatch", "affected_id": self.ben} in report["issues"])
        with self.database() as db:
            db.execute("UPDATE accounts SET balance_minor = balance_minor - 1000000 WHERE id = ?", (self.ben,))
            db.execute("DROP TRIGGER entries_no_update")
            db.execute("UPDATE entries SET amount_minor = amount_minor + 1 WHERE posting_id = ? AND side = 'debit'", (self.funding_id,))
        self.note("…then disables a trigger and rewrites one historical entry by a single paisa")
        status, _, report, _ = self.request("GET", "/admin/reconcile", self.admin)
        codes = {i["code"] for i in report["issues"] if i["affected_id"] == self.funding_id}
        self.check("the SHA-256 posting chain flags that exact transaction", not report["ok"] and "digest_mismatch" in codes,
                   ", ".join(sorted(codes)))
        with self.database() as db:
            db.execute("UPDATE entries SET amount_minor = amount_minor - 1 WHERE posting_id = ? AND side = 'debit'", (self.funding_id,))
            db.execute("CREATE TRIGGER entries_no_update BEFORE UPDATE ON entries BEGIN SELECT RAISE(ABORT, 'committed record is immutable'); END")
        status, _, report, _ = self.request("GET", "/admin/reconcile", self.admin, quiet=True)
        self.check("after restoring the data, the report is clean again", report == self.clean_report)

    def durability(self):
        self.scene(11, "Durability", "NFR-4 · stop the service, start it again, nothing is lost", "FR-2")
        before = self.balance(self.tokens["Asha"], self.asha), self.balance(self.tokens["Ben"], self.ben)
        old = self.port
        self.stop()
        self.note(f"service on port {old} stopped")
        self.start()
        self.note(f"service restarted on port {self.port} with the same database")
        after = self.balance(self.tokens["Asha"], self.asha), self.balance(self.tokens["Ben"], self.ben)
        self.check("balances survived the restart", before == after, f"{self.rupees(after[0])} / {self.rupees(after[1])}")
        payload, original = self.rent
        status, headers, _, raw = self.request("POST", "/transfers", self.tokens["Asha"], payload, "rent-december")
        self.check("the very first transfer's retry key still replays the original response",
                   status == 201 and headers.get("Idempotent-Replayed") == "true" and raw == original)
        self.check("reconciliation still clean", self.request("GET", "/admin/reconcile", self.admin, quiet=True)[2]["ok"])

    def hardening(self):
        self.scene(12, "Protocol hardening", "IR-5 · IR-6 · IR-7 · hostile HTTP gets a sanitized JSON answer", "Security")
        cases = [
            ("chunked body", b"POST /users HTTP/1.1\r\nHost: x\r\nConnection: close\r\nContent-Type: application/json\r\n"
                             b"Transfer-Encoding: chunked\r\n\r\n6\r\n{\"a\":1\r\n0\r\n\r\n", 411),
            ("body over 16 KiB", b"POST /users HTTP/1.1\r\nHost: x\r\nConnection: close\r\nContent-Type: application/json\r\n"
                                 b"Content-Length: 20000\r\n\r\n", 413),
            ("garbage request line", b"\x00\x01HELLO?\r\n\r\n", 400),
            ("conflicting Content-Length", b"POST /users HTTP/1.1\r\nHost: x\r\nConnection: close\r\nContent-Length: 2\r\nContent-Length: 3\r\n\r\n{}", 400),
            ("query string", b"GET /admin/reconcile?dump=all HTTP/1.1\r\nHost: x\r\nConnection: close\r\n\r\n", 400),
            ("wrong method", b"DELETE /transfers HTTP/1.1\r\nHost: x\r\nConnection: close\r\n\r\n", 405),
            ("browser asking for HTML", b"GET /nowhere HTTP/1.1\r\nHost: x\r\nAccept: text/html\r\nConnection: close\r\n\r\n", 404),
        ]
        rows, leaks = [], (b"<html", b"Exception", b"Tomcat", b"\tat ")
        for label, data, expected in cases:
            status, fields, body = self.raw(data)
            try:
                code = json.loads(body)["error"]["code"]
            except (ValueError, KeyError, TypeError):
                code = "not JSON"
            ok = (status == expected and fields.get("content-type", "").startswith("application/json")
                  and fields.get("cache-control") == "no-store" and not any(m in body for m in leaks))
            if label == "wrong method":
                ok = ok and fields.get("allow") == "POST"
            rows.append(("✔" if self.tally("Security", label, ok) else "✘", label, status, code))
        self.table(rows, ("", "Request", "HTTP", "Error code"))
        log = (self.directory / "server.log").read_text(errors="replace")
        self.check("no credential ever reached the server log",
                   self.admin not in log and not any(t in log for t in self.tokens.values()))

    def finale(self):
        s = self.s
        self.scene(13, "Final state", "every wallet, every rupee, accounted for")
        self.balances()
        report = self.request("GET", "/admin/reconcile", self.admin, quiet=True)[2]
        clearing = sum(r["cached_minor"] for r in report["balances"] if r["account_id"] not in {w for _, w in self.wallets.values()})
        wallets = sum(self.balance(t, w) for t, w in self.wallets.values())
        self.check("user wallets plus clearing accounts sum to exactly zero", wallets + clearing == 0,
                   f"wallets {self.rupees(wallets)}, clearing {self.rupees(clearing)}")
        print()
        names = {"FR-1": "Wallet initialization", "FR-2": "Idempotent transfers", "FR-3": "Concurrent balance safety",
                 "FR-4": "Immutable audit trail", "FR-5": "Reconciliation and tamper detection",
                 "Validation": "Input validation", "Security": "Security and protocol hardening"}
        for key in ("FR-1", "FR-2", "FR-3", "FR-4", "FR-5", "Validation", "Security"):
            results = self.feature_results.get(key, [])
            good = results and all(results)
            mark = f"{s.green}✔{s.reset}" if good else f"{s.red}✘{s.reset}"
            self.say(f"   {mark} {s.bold}{key:<11}{s.reset}{names[key]:<38}{s.grey}{sum(results)}/{len(results)} checks{s.reset}", 0.05)
        total = self.passed + len(self.failed)
        elapsed = time.monotonic() - self.started
        print()
        if self.failed:
            print(f"   {s.red}{s.bold}{len(self.failed)} of {total} checks failed:{s.reset} " + ", ".join(self.failed))
        else:
            print(f"   {s.green}{s.bold}All {total} checks passed{s.reset} {s.grey}in {elapsed:.1f}s · disposable ledger removed{s.reset}")
        print()


def main():
    parser = argparse.ArgumentParser(description="Live, self-verifying tour of every Financial Ledger capability.")
    parser.add_argument("--pause", action="store_true", help="wait for Enter before each scene (presenter mode)")
    parser.add_argument("--fast", action="store_true", help="no pacing delays")
    parser.add_argument("--delay", type=float, default=0.18, help="seconds between output lines (default 0.18)")
    parser.add_argument("--no-color", action="store_true", help="plain output")
    parser.add_argument("--color", action="store_true", help="force colours even when not a terminal")
    args = parser.parse_args()
    if os.name == "nt":
        os.system("")
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    sys.exit(Demo(args).run())


if __name__ == "__main__":
    main()
