import json
from typing import Protocol

from .model import BlockEvidence


class EvidencePublisher(Protocol):
    def publish(self, evidence: BlockEvidence) -> None: ...


class StdoutPublisher:
    def publish(self, evidence: BlockEvidence) -> None:
        print(json.dumps({"event": "BLOCK.VERIFIED", **evidence.to_dict()}, sort_keys=True))


class IbmMqPublisher:
    """Optional adapter; importing pymqi is deferred so the core stays portable."""

    def __init__(self, queue_manager: str, channel: str, connection: str, queue: str):
        self.queue_manager = queue_manager
        self.channel = channel
        self.connection = connection
        self.queue = queue

    def publish(self, evidence: BlockEvidence) -> None:
        try:
            import pymqi
        except ImportError as exc:
            raise RuntimeError("IBM MQ publishing requires the optional pymqi client and MQ runtime libraries") from exc
        qmgr = pymqi.connect(self.queue_manager, self.channel, self.connection)
        try:
            target = pymqi.Queue(qmgr, self.queue)
            try:
                target.put(json.dumps(evidence.to_dict(), sort_keys=True).encode())
            finally:
                target.close()
        finally:
            qmgr.disconnect()
