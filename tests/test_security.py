import unittest
from unittest.mock import patch

from ibtcm.security import JobAdmissionGate, SessionAuthority


class SessionAuthorityTests(unittest.TestCase):
    def setUp(self):
        self.authority = SessionAuthority(ttl_seconds=60, secret=b"test-secret-that-is-long-enough")

    def test_issued_token_verifies_within_window(self):
        issued = self.authority.issue(now=100)
        self.assertTrue(self.authority.verify(issued["token"], now=130))

    def test_token_expires(self):
        issued = self.authority.issue(now=100)
        self.assertFalse(self.authority.verify(issued["token"], now=161))

    def test_tampered_token_is_rejected(self):
        issued = self.authority.issue(now=100)
        token = issued["token"][:-1] + ("A" if issued["token"][-1] != "A" else "B")
        self.assertFalse(self.authority.verify(token, now=130))

    def test_missing_token_is_rejected(self):
        self.assertFalse(self.authority.verify(None))

    def test_environment_secret_survives_authority_recreation(self):
        with patch.dict("os.environ", {"IBTCM_SESSION_SECRET": "s" * 32}):
            issued = SessionAuthority.from_environment().issue(now=100)
            recreated = SessionAuthority.from_environment()
        self.assertTrue(recreated.verify(issued["token"], now=101))

    def test_short_environment_secret_is_rejected(self):
        with patch.dict("os.environ", {"IBTCM_SESSION_SECRET": "too-short"}):
            with self.assertRaises(ValueError):
                SessionAuthority.from_environment()


class JobAdmissionGateTests(unittest.TestCase):
    def test_acceptance_activates_client_cooldown(self):
        gate = JobAdmissionGate(cooldown_seconds=120)
        self.assertEqual(gate.retry_after("client", now=10), 0)
        gate.record("client", now=10)
        self.assertEqual(gate.retry_after("client", now=11), 119)
        self.assertEqual(gate.retry_after("other", now=11), 0)

    def test_cooldown_expires(self):
        gate = JobAdmissionGate(cooldown_seconds=5)
        gate.record("client", now=10)
        self.assertEqual(gate.retry_after("client", now=15), 0)


if __name__ == "__main__":
    unittest.main()
