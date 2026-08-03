from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class AiNarrative:
    text: str
    model: str
    authoritative: bool = False


class NarrativeProvider(Protocol):
    def summarize(self, deterministic_report: str) -> AiNarrative: ...


class DisabledNarrativeProvider:
    """Safe default: makes the AI boundary explicit until a provider is configured."""

    def summarize(self, deterministic_report: str) -> AiNarrative:
        return AiNarrative(
            text="AI narrative is disabled. Use the deterministic report as the source of truth.",
            model="none",
        )
