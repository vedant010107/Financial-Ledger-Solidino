"""HTTP client for disposable ledger acceptance tests."""
import http.client
import json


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
