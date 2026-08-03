import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from ibtcm.lab import cobol_record


COBC = shutil.which("cobc")


@unittest.skipUnless(COBC, "GnuCOBOL is not installed")
class CobolControlIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory()
        cls.directory = Path(cls.temporary.name)
        cls.binary = cls.directory / "ibtcmctl"
        source = Path(__file__).resolve().parents[1] / "mainframe" / "IBTCMCTL.cob"
        subprocess.run([COBC, "-x", "-free", "-Wall", "-o", str(cls.binary), str(source)], check=True)

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def evidence(self) -> str:
        return cobol_record(
            {
                "source": "bitcoin-core-rpc",
                "height": 101,
                "block_hash": "ab" * 32,
                "transaction_count": 3,
                "merkle_ok": True,
                "chain_link_ok": True,
                "valid": True,
            }
        )

    def run_control(self, record: str) -> subprocess.CompletedProcess:
        (self.directory / "cobol-evidence.dat").write_text(record + "\n", encoding="ascii")
        return subprocess.run([str(self.binary)], cwd=self.directory, capture_output=True, text=True)

    def test_accepts_valid_bitcoin_evidence(self):
        result = self.run_control(self.evidence())
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("ACCEPTED=0000000001", result.stdout)

    def test_rejects_failed_overall_status(self):
        record = list(self.evidence())
        record[89] = "N"
        result = self.run_control("".join(record))
        self.assertEqual(result.returncode, 8, result.stdout + result.stderr)
        self.assertIn("REJECTED=0000000001", result.stdout)
        report = (self.directory / "cobol-control-report.txt").read_text()
        self.assertIn("RETURN CODE=08", report)


if __name__ == "__main__":
    unittest.main()
