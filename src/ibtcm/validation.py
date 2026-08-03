from hashlib import sha256
from typing import Iterable

from .model import BlockEvidence


def double_sha256(value: bytes) -> bytes:
    return sha256(sha256(value).digest()).digest()


def merkle_root(txids: Iterable[str]) -> str:
    layer = [bytes.fromhex(txid)[::-1] for txid in txids]
    if not layer:
        raise ValueError("a Bitcoin block must contain at least one transaction")
    while len(layer) > 1:
        if len(layer) % 2:
            layer.append(layer[-1])
        layer = [double_sha256(layer[i] + layer[i + 1]) for i in range(0, len(layer), 2)]
    return layer[0][::-1].hex()


def verify_block(block: dict, expected_previous_hash: str | None = None) -> BlockEvidence:
    txids = [tx["txid"] if isinstance(tx, dict) else tx for tx in block["tx"]]
    computed = merkle_root(txids)
    observed_previous = block.get("previousblockhash")
    chain_link_ok = expected_previous_hash is None or observed_previous == expected_previous_hash
    return BlockEvidence(
        schema_version="1.0",
        source="bitcoin-core-rpc",
        height=int(block["height"]),
        block_hash=block["hash"],
        previous_block_hash=observed_previous,
        merkle_root=block["merkleroot"],
        computed_merkle_root=computed,
        transaction_count=len(txids),
        chain_link_ok=chain_link_ok,
        merkle_ok=computed == block["merkleroot"],
    )
