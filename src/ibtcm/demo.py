import argparse
import json
from pathlib import Path

from .evidence import append_jsonl, operator_message
from .validation import merkle_root, verify_block


def fixture_block() -> dict:
    txids = ["11" * 32, "22" * 32, "33" * 32]
    return {
        "height": 101,
        "hash": "00" * 31 + "01",
        "previousblockhash": "00" * 31 + "02",
        "merkleroot": merkle_root(txids),
        "tx": [{"txid": txid} for txid in txids],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the deterministic IBTCM fixture demo")
    parser.add_argument("--output", type=Path, default=Path("build/evidence.jsonl"))
    args = parser.parse_args()
    block = fixture_block()
    evidence = verify_block(block, block["previousblockhash"])
    append_jsonl(args.output, evidence)
    print(operator_message(evidence))
    print(json.dumps(evidence.to_dict(), indent=2))


if __name__ == "__main__":
    main()
