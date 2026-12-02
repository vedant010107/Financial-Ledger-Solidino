"""HTTP client and packaged-service launcher for disposable ledger acceptance tests."""
from contextlib import contextmanager
from pathlib import Path
import http.client
import json
import os
import re
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]


def java():
    return Path(os.environ["JAVA_HOME"]) / "bin" / ("java.exe" if os.name == "nt" else "java")


def jar():
    found, = (ROOT / "target").glob("*.jar")
    return found


@contextmanager
def service(directory, token, *args):
    """Start the packaged jar on an ephemeral loopback port with its data in directory."""
    with (directory / "startup.log").open("wb") as output:
        process = subprocess.Popen([java(), "-jar", jar(), "--server.port=0", *args],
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


class Client:
    def __init__(self, port):
        self.port = port

    def call(self, method, path, status, token=None, body=None, key=None):
        headers = {}
        if token:
            headers["Authorization"] = "Bearer " + token
        if body is not None:
            headers["Content-Type"] = "application/json"
        if key:
            headers["Idempotency-Key"] = key
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        try:
            conn.request(method, path, None if body is None else json.dumps(body), headers)
            response = conn.getresponse()
            payload = json.load(response)
            expected = status if isinstance(status, tuple) else (status,)
            if response.status not in expected:
                raise AssertionError((method, path, response.status, expected))
            return payload, response.headers
        finally:
            conn.close()

    def wallet(self, name):
        user = self.call("POST", "/users", 201, body={"name":name})[0]["token"]
        wallet = self.call("POST", "/wallets", 201, user, {"currency":"INR"})[0]
        return user, wallet["wallet_id"]
