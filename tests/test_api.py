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


if __name__ == "__main__":
    unittest.main()
