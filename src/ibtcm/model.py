from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class BlockEvidence:
    schema_version: str
    source: str
    height: int
    block_hash: str
    previous_block_hash: str | None
    merkle_root: str
    computed_merkle_root: str
    transaction_count: int
    chain_link_ok: bool
    merkle_ok: bool

    @property
    def valid(self) -> bool:
        return self.chain_link_ok and self.merkle_ok

    def to_dict(self) -> dict[str, Any]:
        return {**asdict(self), "valid": self.valid}
