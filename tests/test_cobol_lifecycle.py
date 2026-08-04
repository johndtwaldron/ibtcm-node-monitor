import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from ibtcm.lab import lifecycle_cobol_record


COBC = shutil.which("cobc")
STATES = ["CREATED", "BROADCAST", "MEMPOOL", "MINED", "CONFIRMED"]


@unittest.skipUnless(COBC, "GnuCOBOL is not installed")
class CobolLifecycleIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory()
        cls.directory = Path(cls.temporary.name)
        cls.binary = cls.directory / "ibtcmtxl"
        source = Path(__file__).resolve().parents[1] / "mainframe" / "IBTCMTXL.cob"
        subprocess.run([COBC, "-x", "-free", "-Wall", "-o", str(cls.binary), str(source)], check=True)

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def lifecycle(self) -> list[dict]:
        return [
            {
                "sequence": sequence,
                "state": state,
                "txid": "ab" * 32,
                "amount_sats": 1_000_000,
                "fee_sats": 141,
                "block_height": 202 if sequence >= 4 else 0,
                "confirmations": max(0, sequence - 3),
                "valid": True,
                "observed_at": "2026-08-04T10:30:00+00:00",
            }
            for sequence, state in enumerate(STATES, 1)
        ]

    def run_control(self, lifecycle: list[dict]) -> subprocess.CompletedProcess:
        records = "".join(lifecycle_cobol_record(record) + "\n" for record in lifecycle)
        (self.directory / "cobol-tx-lifecycle.dat").write_text(records, encoding="ascii")
        return subprocess.run([str(self.binary)], cwd=self.directory, capture_output=True, text=True)

    def test_accepts_expected_lifecycle(self):
        result = self.run_control(self.lifecycle())
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("ACCEPTED=05", result.stdout)

    def test_rejects_out_of_order_lifecycle(self):
        lifecycle = self.lifecycle()
        lifecycle[2]["state"] = "MINED"
        result = self.run_control(lifecycle)
        self.assertEqual(result.returncode, 8, result.stdout + result.stderr)
        self.assertIn("REJECTED=01", result.stdout)


if __name__ == "__main__":
    unittest.main()
