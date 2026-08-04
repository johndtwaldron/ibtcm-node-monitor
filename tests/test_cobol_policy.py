import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from ibtcm.lab import policy_cobol_record


COBC = shutil.which("cobc")


@unittest.skipUnless(COBC, "GnuCOBOL is not installed")
class CobolPolicyIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory()
        cls.directory = Path(cls.temporary.name)
        cls.binary = cls.directory / "ibtcmpol"
        source = Path(__file__).resolve().parents[1] / "mainframe" / "IBTCMPOL.cob"
        subprocess.run([COBC, "-x", "-free", "-Wall", "-o", str(cls.binary), str(source)], check=True)

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def transaction(self, fee_sats: int = 80) -> dict:
        return {
            "txid": "ab" * 32,
            "lifecycle": [{"amount_sats": 1_000_000, "fee_sats": fee_sats, "confirmations": 2, "valid": True}],
        }

    def run_policy(self, fee_sats: int, max_fee_sats: int = 100) -> subprocess.CompletedProcess:
        record = policy_cobol_record(self.transaction(fee_sats), max_fee_sats)
        (self.directory / "cobol-policy.dat").write_text(record + "\n", encoding="ascii")
        return subprocess.run([str(self.binary)], cwd=self.directory, capture_output=True, text=True)

    def test_policy_accepts_payment_within_limits(self):
        result = self.run_policy(80)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_policy_returns_warning_for_high_fee(self):
        result = self.run_policy(141)
        self.assertEqual(result.returncode, 4, result.stdout + result.stderr)
        self.assertIn("RC=04", result.stdout)


if __name__ == "__main__":
    unittest.main()
