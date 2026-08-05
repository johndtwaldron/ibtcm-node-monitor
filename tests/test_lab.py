import json
import tempfile
import threading
import unittest
from pathlib import Path

from ibtcm.lab import (
    LabJobController,
    LabPaths,
    cobol_record,
    descriptor_policy_cobol_record,
    event,
    lifecycle_cobol_record,
    policy_cobol_record,
    write_jsonl,
)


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

    def test_policy_cobol_record_is_exactly_160_characters(self):
        value = policy_cobol_record(
            {
                "txid": "ef" * 32,
                "lifecycle": [{"amount_sats": 1_000_000, "fee_sats": 141, "confirmations": 2, "valid": True}],
            },
            100,
        )
        self.assertEqual(len(value), 160)
        self.assertEqual(value[:3], "001")
        self.assertEqual(value[115:131], "0000000000000100")

    def test_descriptor_policy_record_is_exactly_256_characters(self):
        value = descriptor_policy_cobol_record(
            {
                "policy_id": "TREASURY-RECOVERY-01",
                "policy_hash": "ab" * 32,
                "watch_only": True,
                "solvable": True,
                "has_private_keys": False,
                "timelock_blocks": 10,
            },
            {
                "txid": "cd" * 32,
                "destination_vout": 1,
                "lifecycle": [{"amount_sats": 1_000_000, "confirmations": 2}],
            },
        )
        self.assertEqual(len(value), 256)
        self.assertEqual(value[:35], "001TREASURY-RECOVERY-01            ")
        self.assertEqual(value[189:198], "YYN000010")

    def test_unknown_scenario_is_rejected_without_starting_thread(self):
        with tempfile.TemporaryDirectory() as directory:
            controller = LabJobController(LabPaths(Path(directory)), object())
            started, snapshot = controller.start("not-allowlisted")
        self.assertFalse(started)
        self.assertEqual(snapshot["error"], "unknown scenario_id")

    def test_deadline_check_rejects_expired_job(self):
        with tempfile.TemporaryDirectory() as directory:
            controller = LabJobController(LabPaths(Path(directory)), object(), job_timeout_seconds=1)
            controller._deadline = 0
            with self.assertRaises(TimeoutError):
                controller.check_deadline()

    def test_job_controller_is_ready_without_running_the_job(self):
        with tempfile.TemporaryDirectory() as directory:
            controller = LabJobController(LabPaths(Path(directory)), object())
            snapshot = controller.snapshot()
        self.assertEqual(snapshot["status"], "READY")
        self.assertEqual(snapshot["run_number"], 0)
        self.assertEqual(snapshot["events"][0]["status"], "READY")

    def test_job_controller_rejects_concurrent_submission(self):
        gate = threading.Event()

        class BlockingRegtest:
            def ensure_wallets_and_funds(self):
                gate.wait(timeout=2)
                raise RuntimeError("test stop")

        with tempfile.TemporaryDirectory() as directory:
            controller = LabJobController(LabPaths(Path(directory)), BlockingRegtest())
            first_started, _ = controller.start()
            second_started, second = controller.start()
            gate.set()
        self.assertTrue(first_started)
        self.assertFalse(second_started)
        self.assertEqual(second["status"], "RUNNING")


if __name__ == "__main__":
    unittest.main()
