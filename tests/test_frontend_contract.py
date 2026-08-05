import unittest
from pathlib import Path


class Frontend3270ContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[1]
        cls.html = (root / "site" / "index.html").read_text(encoding="utf-8")
        cls.javascript = (root / "site" / "app.js").read_text(encoding="utf-8")

    def test_extended_aid_keyboard_is_exposed(self):
        for aid in ("PF3", "PF4", "PF5", "PF6", "PF7", "PF8", "PF12", "CLEAR"):
            self.assertIn(f'data-aid="{aid}"', self.html)
        self.assertIn('F12: "PF12"', self.javascript)

    def test_sdsf_drilldown_and_policy_panels_are_mapped(self):
        self.assertIn('command === "S IBTCM01"', self.javascript)
        for member in ("JESMSGLG", "JESJCL", "JESYSMSG", "TXRPT", "POLRPT", "MQRPT"):
            self.assertIn(member, self.javascript)
        self.assertIn('terminalPanel === "POLICY"', self.javascript)
        self.assertIn('terminalPanel === "MQ"', self.javascript)


if __name__ == "__main__":
    unittest.main()
