"""IR-1-IR-3, IR-5-IR-7 and IR-11 over raw loopback sockets: startup, file permissions, framing and idle timeout."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
import json
import os
import secrets
import socket
import sqlite3
import stat
import subprocess
import tempfile
import time

from ledger_client import Client, jar, java, service

LEAKS = (b"Exception", b"\tat ", b"org.springframework", b"org.apache", b"Apache Tomcat", b"SQLITE", b"<html")


def exchange(port, data, *, timeout=10):
    """Send raw bytes, read until the server closes, and return (status, headers, body, raw)."""
    with closing(socket.create_connection(("127.0.0.1", port), timeout=timeout)) as sock:
        sock.sendall(data)
        raw = b""
        try:
            while chunk := sock.recv(65536):
                raw += chunk
        except (ConnectionResetError, socket.timeout):
            pass
    head, _, body = raw.partition(b"\r\n\r\n")
    lines = head.decode("iso-8859-1").split("\r\n")
    status = int(lines[0].split()[1]) if lines[0].startswith("HTTP/") else None
    headers = {}
    for line in lines[1:]:
        name, _, value = line.partition(":")
        headers[name.strip().lower()] = value.strip()
    if headers.get("transfer-encoding", "").lower() == "chunked":
        decoded, rest = b"", body
        while rest:
            size, _, rest = rest.partition(b"\r\n")
            size = int(size.split(b";")[0], 16)
            if size == 0:
                break
            decoded, rest = decoded + rest[:size], rest[size + 2:]
        body = decoded
    return status, headers, body, raw


def expect_error(port, label, data, status, code=None):
    got, headers, body, raw = exchange(port, data)
    assert got == status, (label, got, raw[:400])
    assert headers.get("content-type", "").startswith("application/json"), (label, headers)
    assert headers.get("cache-control") == "no-store" and headers.get("x-content-type-options") == "nosniff", (label, headers)
    error = json.loads(body)["error"]
    assert set(error) == {"code", "message"} and (code is None or error["code"] == code), (label, error)
    assert not any(marker in raw for marker in LEAKS), (label, raw[:400])
    return error["code"]


def request(method, path, body=b"", extra=b"", content_type=b"application/json"):
    head = method.encode() + b" " + path.encode() + b" HTTP/1.1\r\nHost: 127.0.0.1\r\nConnection: close\r\n"
    if body:
        head += b"Content-Type: " + content_type + b"\r\nContent-Length: " + str(len(body)).encode() + b"\r\n"
    return head + extra + b"\r\n" + body


def startup_failures(directory):
    """IR-2 and IR-3: invalid configuration exits nonzero without echoing the credential."""
    cases = [("missing credential", None, []), ("short credential", "short-secret-15", []),
             ("non-loopback bind", secrets.token_urlsafe(32), ["--server.address=0.0.0.0"])]
    for label, token, args in cases:
        env = {k: v for k, v in os.environ.items() if k != "LEDGER_ADMIN_TOKEN"}
        if token:
            env["LEDGER_ADMIN_TOKEN"] = token
        result = subprocess.run([java(), "-jar", jar(), "--server.port=0", *args], cwd=directory, env=env,
                                capture_output=True, timeout=90)
        output = result.stdout + result.stderr
        assert result.returncode != 0, label
        assert b"Tomcat started" not in output, label
        assert token is None or token.encode() not in output, label
    print("PASS IR-2/IR-3 startup: missing, short and non-loopback settings exit nonzero without echoing the credential")


def permissions(directory, admin):
    """IR-1: the database, its WAL/SHM files and a created data directory are private to the operator."""
    if os.name == "nt":
        print("SKIP IR-1 POSIX modes on Windows; SqliteLedgerDatabase applies an owner-only ACL instead")
        return
    data = directory / "private-data"
    database = data / "ledger.db"
    old = os.umask(0o022)
    try:
        with service(directory, admin, f"--ledger.db-path={database}") as port:
            api = Client(port)
            api.wallet("Permission check")
            # The service closes each connection, so SQLite removes the WAL and SHM files between requests.
            # Hold a reader open so they persist, then write through the API and inspect them.
            with closing(sqlite3.connect(database)) as reader:
                reader.execute("SELECT count(*) FROM users").fetchone()
                api.wallet("Permission check two")
                modes = {path.name: stat.S_IMODE(path.stat().st_mode)
                         for path in [data, database, data / "ledger.db-wal", data / "ledger.db-shm"] if path.exists()}
        assert {"ledger.db", "ledger.db-wal", "ledger.db-shm"} <= modes.keys(), modes
        exposed = {name: oct(mode) for name, mode in modes.items() if mode & 0o077}
        assert not exposed, f"group/other access on {exposed}"
        os.chmod(database, 0o644)
        with service(directory, admin, f"--ledger.db-path={database}"):
            assert stat.S_IMODE(database.stat().st_mode) == 0o600, "existing database permissions were not tightened"
    finally:
        os.umask(old)
    print("PASS IR-1 permissions: data directory 0700 and database, WAL and SHM 0600 under umask 022; loose file tightened on restart")


def framing(directory, admin):
    """IR-5-IR-7: malformed or unsupported framing gets a sanitized JSON error and has no effect."""
    database = directory / "ledger.db"
    with service(directory, admin) as port:
        user = b'{"name":"framing"}'
        cases = [
            ("chunked body", b"POST /users HTTP/1.1\r\nHost: x\r\nConnection: close\r\nContent-Type: application/json\r\n"
                             b"Transfer-Encoding: chunked\r\n\r\n12\r\n" + user + b"\r\n0\r\n\r\n", 411, "length_required"),
            ("chunked with length", b"POST /users HTTP/1.1\r\nHost: x\r\nConnection: close\r\nContent-Type: application/json\r\n"
                                    b"Content-Length: 18\r\nTransfer-Encoding: chunked\r\n\r\n12\r\n" + user + b"\r\n0\r\n\r\n", (400, 411), None),
            ("unknown transfer coding", request("POST", "/users", user, b"Transfer-Encoding: gzip\r\n"), (400, 411, 501), None),
            ("non-numeric length", b"POST /users HTTP/1.1\r\nHost: x\r\nConnection: close\r\nContent-Type: application/json\r\n"
                                   b"Content-Length: ten\r\n\r\n" + user, 400, None),
            ("conflicting lengths", b"POST /users HTTP/1.1\r\nHost: x\r\nConnection: close\r\nContent-Type: application/json\r\n"
                                    b"Content-Length: 18\r\nContent-Length: 19\r\n\r\n" + user, 400, None),
            ("declared oversize", b"POST /users HTTP/1.1\r\nHost: x\r\nConnection: close\r\nContent-Type: application/json\r\n"
                                  b"Content-Length: 16385\r\n\r\n", 413, "body_too_large"),
            ("malformed request line", b"POST /users HTTP/1.1 trailing\r\nHost: x\r\n\r\n", 400, None),
            ("garbage request line", b"\x00\x01garbage\r\n\r\n", 400, None),
            ("space in header name", b"GET /health HTTP/1.1\r\nHost: x\r\nBad Header: 1\r\nConnection: close\r\n\r\n", 400, None),
            ("missing host", b"GET /health HTTP/1.1\r\nConnection: close\r\n\r\n", 400, None),
            ("oversized headers", b"GET /health HTTP/1.1\r\nHost: x\r\nX-Pad: " + b"a" * 20000 + b"\r\nConnection: close\r\n\r\n", (400, 431), None),
            ("unsupported version", b"GET /health HTTP/3.0\r\nHost: x\r\nConnection: close\r\n\r\n", (400, 505), None),
            ("invalid UTF-8", request("POST", "/users", b'{"name":"\xff\xfe"}'), 400, "invalid_json"),
            ("JSON array", request("POST", "/users", b'[{"name":"a"}]'), 400, "invalid_fields"),
            ("charset latin-1", request("POST", "/users", user, content_type=b"application/json; charset=iso-8859-1"), 415, "unsupported_media_type"),
            ("GET with body", request("GET", "/health", b"{}"), 400, "body_not_allowed"),
            ("query string", request("GET", "/admin/reconcile?full=1"), 400, "query_not_allowed"),
            ("unknown route", request("GET", "/nowhere"), 404, "route_not_found"),
            ("encoded traversal", request("GET", "/wallets/..%2f..%2fadmin"), (400, 404), None),
            ("wrong method", request("DELETE", "/wallets"), 405, "method_not_allowed"),
            ("HTML accept, unknown route", request("GET", "/nowhere", extra=b"Accept: text/html\r\n"), 404, "route_not_found"),
            ("HTML accept, admin route", request("GET", "/admin/reconcile", extra=b"Accept: text/html\r\n"), 401, "unauthorized"),
            ("HTML accept, bad request", b"GET /wallets/..%2f HTTP/1.1\r\nHost: x\r\nAccept: text/html\r\nConnection: close\r\n\r\n", 400, None),
            ("injection id", request("GET", "/wallets/1'%20OR%20'1'='1"), (400, 401), None),
        ]
        codes = {}
        for label, data, status, code in cases:
            statuses = status if isinstance(status, tuple) else (status,)
            got = exchange(port, data)[0]
            assert got in statuses, (label, got)
            codes[label] = expect_error(port, label, data, got, code)
        status, headers, body, _ = exchange(port, request("GET", "/health", extra=b"Accept: text/html\r\n"))
        assert status == 200 and headers["content-type"].startswith("application/json") and json.loads(body) == {"status": "ok"}
        # A declared body that never fully arrives must not register a user.
        with closing(socket.create_connection(("127.0.0.1", port), timeout=5)) as sock:
            sock.sendall(b"POST /users HTTP/1.1\r\nHost: x\r\nContent-Type: application/json\r\nContent-Length: 18\r\n\r\n" + user[:9])
        time.sleep(1)
        with closing(sqlite3.connect(database)) as db:
            assert db.execute("SELECT count(*) FROM users").fetchone() == (0,), "a malformed request changed state"
        api = Client(port)
        assert api.call("GET", "/health", 200)[0] == {"status": "ok"}
        owner = api.wallet("framing")[0]
    log = (directory / "startup.log").read_bytes()
    assert admin.encode() not in log and owner.encode() not in log, "a credential reached the service log"
    print(f"PASS IR-5-IR-7 framing: {len(cases)} malformed or unsupported requests rejected with sanitized JSON; "
          "truncated body had no effect; credentials absent from log")
    return codes


def idle(directory, admin):
    """IR-11: close idle, stalled-header, stalled-body and kept-alive connections after 15 s (+5 s tolerance)."""
    with service(directory, admin) as port:
        def wait_for_close(label, data, then_request=False):
            sock = socket.create_connection(("127.0.0.1", port), timeout=40)
            with closing(sock):
                started = time.monotonic()
                if then_request:
                    sock.sendall(b"GET /health HTTP/1.1\r\nHost: x\r\n\r\n")
                    received = b""
                    while b'"ok"}' not in received:
                        received += sock.recv(4096)
                    started = time.monotonic()
                elif data:
                    sock.sendall(data)
                response = b""
                try:
                    while chunk := sock.recv(4096):
                        response += chunk
                except ConnectionResetError:
                    pass
                return label, time.monotonic() - started, response
        cases = [("no request", b"", False),
                 ("stalled headers", b"POST /users HTTP/1.1\r\nHost: x\r\n", False),
                 ("stalled body", b"POST /users HTTP/1.1\r\nHost: x\r\nContent-Type: application/json\r\n"
                                  b"Content-Length: 18\r\n\r\n{\"name\":", False),
                 ("idle keep-alive", b"", True)]
        with ThreadPoolExecutor(len(cases)) as pool:
            results = list(pool.map(lambda case: wait_for_close(*case), cases))
        with closing(sqlite3.connect(directory / "ledger.db")) as db:
            assert db.execute("SELECT count(*) FROM users").fetchone() == (0,), "a stalled request changed state"
    summary = ", ".join(f"{label} {elapsed:.1f}s" for label, elapsed, _ in results)
    for label, elapsed, response in results:
        assert 15 - 0.5 <= elapsed <= 20, (summary, [r[2][:200] for r in results])
        assert not any(marker in response for marker in LEAKS), (label, response[:300])
    stalled = next(response for label, _, response in results if label == "stalled body")
    assert not stalled or b" 408 " in stalled.split(b"\r\n", 1)[0], stalled[:200]
    print(f"PASS IR-11 idle timeout: {summary} (limit 15 s, tolerance 5 s); stalled body left no record")


if __name__ == "__main__":
    for step in (startup_failures, permissions, framing, idle):
        with tempfile.TemporaryDirectory() as scratch:
            folder = Path(scratch)
            if step is startup_failures:
                step(folder)
            else:
                step(folder, secrets.token_urlsafe(32))
