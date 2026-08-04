import json
import tempfile
import unittest
from pathlib import Path

from ibtcm.lab import LabPaths, cobol_record, event, lifecycle_cobol_record, write_jsonl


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

    def test_cobol_record_is_exactly_160_characters(self):
        record = {
            "source": "bitcoin-core-rpc",
            "height": 101,
            "block_hash": "ab" * 32,
            "transaction_count": 3,
            "merkle_ok": True,
            "chain_link_ok": True,
            "valid": True,
        }
        value = cobol_record(record)
        self.assertEqual(len(value), 160)
        self.assertEqual(value[:13], "0010000000101")
        self.assertEqual(value[87:90], "YYY")

    def test_lifecycle_cobol_record_is_exactly_192_characters(self):
        value = lifecycle_cobol_record(
            {
                "sequence": 5,
                "state": "CONFIRMED",
                "txid": "cd" * 32,
                "amount_sats": 1_000_000,
                "fee_sats": 141,
                "block_height": 202,
                "confirmations": 2,
                "valid": True,
                "observed_at": "2026-08-04T10:30:00+00:00",
            }
        )
        self.assertEqual(len(value), 192)
        self.assertEqual(value[:17], "00105CONFIRMED   ")


if __name__ == "__main__":
    unittest.main()
