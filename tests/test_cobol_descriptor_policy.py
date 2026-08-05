import subprocess
import tempfile
import unittest
from pathlib import Path

from ibtcm.lab import descriptor_policy_cobol_record


class CobolDescriptorPolicyIntegrationTests(unittest.TestCase):
    def test_accepts_watch_only_solvable_policy_without_private_keys(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            binary = work / "ibtcmdpl"
            compiled = subprocess.run(
                ["cobc", "-x", "-free", "-Wall", "-o", str(binary), str(root / "mainframe" / "IBTCMDPL.cob")],
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(compiled.returncode, 0, compiled.stderr)
            policy = {
                "policy_id": "TREASURY-RECOVERY-01",
                "policy_hash": "ab" * 32,
                "watch_only": True,
                "solvable": True,
                "has_private_keys": False,
                "timelock_blocks": 10,
            }
            transaction = {
                "txid": "cd" * 32,
                "destination_vout": 0,
                "lifecycle": [{"amount_sats": 1_000_000, "confirmations": 2}],
            }
            (work / "cobol-descriptor-policy.dat").write_text(
                descriptor_policy_cobol_record(policy, transaction) + "\n", encoding="ascii"
            )
            result = subprocess.run([str(binary)], cwd=work, capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("WATCH=Y PRIVATE=N RC=00", result.stdout)


if __name__ == "__main__":
    unittest.main()
