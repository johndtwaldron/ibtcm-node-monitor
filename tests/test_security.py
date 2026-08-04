import unittest

from ibtcm.security import SessionAuthority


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


if __name__ == "__main__":
    unittest.main()
