"""LLM request/response protocol shared by the pipeline and test doubles."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Protocol

Stage = Literal["fact", "interpretation", "action"]


@dataclass(frozen=True, slots=True)
class LLMRequest:
    stage: Stage
    system: str
    user: str


class LLMClient(Protocol):
    def complete(self, request: LLMRequest) -> str: ...


__all__ = ["LLMClient", "LLMRequest", "Stage"]
