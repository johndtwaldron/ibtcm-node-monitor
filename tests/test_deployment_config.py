import subprocess
import sys
import unittest
from pathlib import Path


class DeploymentConfigurationTests(unittest.TestCase):
    def test_bounded_public_fly_configuration(self):
        root = Path(__file__).resolve().parents[1]
        result = subprocess.run(
            [sys.executable, str(root / "scripts" / "check-deployment-config.py")],
            cwd=root,
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("BOUNDED-PUBLIC", result.stdout)


if __name__ == "__main__":
    unittest.main()
