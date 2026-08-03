import json
import tempfile
import unittest
from pathlib import Path

from ibtcm.lab import LabPaths, event, write_jsonl


class LabArtifactTests(unittest.TestCase):
    def test_jsonl_contract_round_trip(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "events.jsonl"
            records = [event("VALIDATOR", "COMPLETE", "checked", blocks=2)]
            write_jsonl(path, records)
            self.assertEqual(json.loads(path.read_text().strip())["details"]["blocks"], 2)

    def test_lab_paths_keep_artifacts_bounded(self):
        paths = LabPaths(Path("build/lab"))
        self.assertEqual(paths.spool.name, "sdsf-spool.log")
        self.assertEqual(paths.mq_events.name, "mq-events.jsonl")


if __name__ == "__main__":
    unittest.main()
