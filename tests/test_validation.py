import unittest

from ibtcm.demo import fixture_block
from ibtcm.validation import merkle_root, verify_block


class ValidationTests(unittest.TestCase):
    def test_merkle_root_is_deterministic_and_handles_odd_layer(self):
        txids = ["11" * 32, "22" * 32, "33" * 32]
        self.assertEqual(merkle_root(txids), merkle_root(txids))
        self.assertEqual(len(merkle_root(txids)), 64)

    def test_valid_fixture(self):
        block = fixture_block()
        evidence = verify_block(block, block["previousblockhash"])
        self.assertTrue(evidence.valid)

    def test_bad_merkle_is_rejected(self):
        block = fixture_block()
        block["merkleroot"] = "ff" * 32
        self.assertFalse(verify_block(block, block["previousblockhash"]).valid)

    def test_bad_chain_link_is_rejected(self):
        block = fixture_block()
        self.assertFalse(verify_block(block, "aa" * 32).valid)

    def test_empty_transaction_list_is_rejected(self):
        with self.assertRaises(ValueError):
            merkle_root([])


if __name__ == "__main__":
    unittest.main()
