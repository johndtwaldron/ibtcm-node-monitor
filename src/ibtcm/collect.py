import argparse
import os
from pathlib import Path

from .evidence import append_jsonl, operator_message
from .rpc import BitcoinRpc
from .validation import verify_block


def main() -> None:
    parser = argparse.ArgumentParser(description="Collect and verify Bitcoin Core regtest blocks")
    parser.add_argument("--start-height", type=int, required=True)
    parser.add_argument("--end-height", type=int, required=True)
    parser.add_argument("--output", type=Path, default=Path("build/evidence.jsonl"))
    args = parser.parse_args()
    rpc = BitcoinRpc(
        os.getenv("BITCOIN_RPC_URL", "http://127.0.0.1:18443"),
        os.getenv("BITCOIN_RPC_USER", "ibtcm"),
        os.getenv("BITCOIN_RPC_PASSWORD", "change-me"),
    )
    previous_hash = None
    for height in range(args.start_height, args.end_height + 1):
        block = rpc.block_at_height(height)
        evidence = verify_block(block, previous_hash)
        append_jsonl(args.output, evidence)
        print(operator_message(evidence))
        if not evidence.valid:
            raise SystemExit(2)
        previous_hash = evidence.block_hash


if __name__ == "__main__":
    main()
