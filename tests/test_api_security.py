import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from ibtcm.api import handler_factory
from ibtcm.security import JobAdmissionGate, SessionAuthority


class FakeController:
    def __init__(self):
        self.started = []

    def scenarios(self):
        return [{"id": "standard-payment", "title": "Standard", "expected": "PASS"}]

    def snapshot(self):
        return {"status": "READY", "events": []}

    def start(self, scenario_id):
        self.started.append(scenario_id)
        return True, {"status": "RUNNING", "scenario_id": scenario_id, "events": []}


class SecuredApiIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        root = Path(self.temporary.name)
        site = root / "site"
        site.mkdir()
        (site / "index.html").write_text("ok")
        self.controller = FakeController()
        handler = handler_factory(
            site,
            root / "evidence.jsonl",
            root,
            self.controller,
            allowed_origins={"https://example.test"},
            session_authority=SessionAuthority(secret=b"integration-test-secret"),
            admission_gate=JobAdmissionGate(cooldown_seconds=0),
        )
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        self.temporary.cleanup()

    def request(self, path, *, method="GET", origin="https://example.test", token=None, body=None):
        headers = {"Origin": origin}
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        if token:
            headers["X-IBTCM-Control"] = token
        return urllib.request.urlopen(urllib.request.Request(self.base + path, data=data, headers=headers, method=method))

    def token(self):
        with self.request("/api/v1/session") as response:
            return json.load(response)["token"]

    def test_valid_capability_starts_only_allowlisted_scenario(self):
        with self.request("/api/v1/jobs", method="POST", token=self.token(), body={"scenario_id": "standard-payment"}) as response:
            self.assertEqual(response.status, 202)
        self.assertEqual(self.controller.started, ["standard-payment"])

    def test_post_without_capability_is_rejected(self):
        with self.assertRaises(urllib.error.HTTPError) as caught:
            self.request("/api/v1/jobs", method="POST", body={"scenario_id": "standard-payment"})
        self.assertEqual(caught.exception.code, 401)
        caught.exception.close()

    def test_untrusted_origin_is_rejected(self):
        with self.assertRaises(urllib.error.HTTPError) as caught:
            self.request("/api/v1/session", origin="https://attacker.test")
        self.assertEqual(caught.exception.code, 403)
        caught.exception.close()

    def test_arbitrary_fields_and_unknown_scenarios_are_rejected(self):
        token = self.token()
        for body in ({"scenario_id": "standard-payment", "command": "rm"}, {"scenario_id": "unknown"}):
            with self.assertRaises(urllib.error.HTTPError) as caught:
                self.request("/api/v1/jobs", method="POST", token=token, body=body)
            self.assertEqual(caught.exception.code, 400)
            caught.exception.close()

    def test_rate_limit_returns_429_and_retry_after(self):
        handler = handler_factory(
            Path(self.temporary.name) / "site",
            Path(self.temporary.name) / "evidence.jsonl",
            Path(self.temporary.name),
            self.controller,
            allowed_origins={"https://example.test"},
            session_authority=SessionAuthority(secret=b"integration-test-secret"),
            admission_gate=JobAdmissionGate(cooldown_seconds=120),
        )
        second_server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        second_thread = threading.Thread(target=second_server.serve_forever, daemon=True)
        second_thread.start()
        original_base = self.base
        self.base = f"http://127.0.0.1:{second_server.server_port}"
        try:
            token = self.token()
            self.request("/api/v1/jobs", method="POST", token=token, body={"scenario_id": "standard-payment"}).close()
            with self.assertRaises(urllib.error.HTTPError) as caught:
                self.request("/api/v1/jobs", method="POST", token=token, body={"scenario_id": "standard-payment"})
            self.assertEqual(caught.exception.code, 429)
            self.assertEqual(caught.exception.headers["Retry-After"], "120")
            caught.exception.close()
        finally:
            self.base = original_base
            second_server.shutdown()
            second_server.server_close()
            second_thread.join(timeout=2)


if __name__ == "__main__":
    unittest.main()
