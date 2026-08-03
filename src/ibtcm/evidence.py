import json
from pathlib import Path

from .model import BlockEvidence


def append_jsonl(path: Path, evidence: BlockEvidence) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(evidence.to_dict(), sort_keys=True) + "\n")


def operator_message(evidence: BlockEvidence) -> str:
    status = "OK" if evidence.valid else "REVIEW"
    return (
        f"IBTCM0100I HEIGHT={evidence.height:07d} "
        f"HASH={evidence.block_hash[:16]} TX={evidence.transaction_count:06d} "
        f"MERKLE={'OK' if evidence.merkle_ok else 'BAD'} "
        f"LINK={'OK' if evidence.chain_link_ok else 'BAD'} STATUS={status}"
    )
