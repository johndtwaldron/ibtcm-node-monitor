import unittest

from ibtcm.demo import fixture_block
from ibtcm.report import build_report
from ibtcm.validation import verify_block


class ReportTests(unittest.TestCase):
    def test_report_separates_reporting_from_validation(self):
        block = fixture_block()
        record = verify_block(block, block["previousblockhash"]).to_dict()
        report = build_report([record])
        self.assertIn("No AI model participated in validation", report)
        self.assertIn("Records requiring review: 0", report)


if __name__ == "__main__":
    unittest.main()
