import unittest

from ibtcm.api import summarize
from ibtcm.demo import fixture_block
from ibtcm.validation import verify_block


class ApiSummaryTests(unittest.TestCase):
    def test_empty_summary_is_explicit(self):
        self.assertEqual(summarize([])["status"], "NO_DATA")

    def test_valid_evidence_is_healthy(self):
        block = fixture_block()
        record = verify_block(block, block["previousblockhash"]).to_dict()
        summary = summarize([record])
        self.assertEqual(summary["status"], "HEALTHY")
        self.assertEqual(summary["tip"], 101)
        self.assertEqual(summary["transactions"], 3)

    def test_review_record_changes_status(self):
        block = fixture_block()
        block["merkleroot"] = "ff" * 32
        record = verify_block(block, block["previousblockhash"]).to_dict()
        summary = summarize([record])
        self.assertEqual(summary["status"], "REVIEW")
        self.assertEqual(summary["requiring_review"], 1)


if __name__ == "__main__":
    unittest.main()
