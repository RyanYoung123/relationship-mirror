"""Structured conflict-domain fallback for anchor recall.

The deterministic keyword extractor stays the first choice. Only when it finds
nothing concrete does the service ask the model for a closed-set conflict
domain, and every domain is turned into a query through a fixed template.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal, Protocol, cast

from pydantic import BaseModel, ConfigDict, Field

from mirror_api.keyword_extractor import normalize_subject
from mirror_api.llm import LLMClient
from mirror_api.prompts import build_conflict_domain_request
from mirror_api.schemas import Fact, Perspective

__all__ = [
    "QUERY_BEHAVIOR",
    "ConflictDomain",
    "ConflictDomainResolver",
    "ConflictResolution",
    "LLMConflictDomainResolver",
    "conflict_from_keywords",
    "normalize_subject",
    "query_for_conflict",
]

ConflictDomain = Literal[
    "debt",
    "work_credit",
    "no_reply",
    "belittle",
    "control",
    "boundary",
    "jealousy",
    "betrayal",
    "avoidance",
    "misunderstanding",
    "other",
]

QUERY_BEHAVIOR: dict[ConflictDomain, str] = {
    "debt": "借钱不还",
    "work_credit": "抢功",
    "no_reply": "不回消息",
    "belittle": "贬低",
    "control": "控制",
    "boundary": "排挤",
    "jealousy": "猜疑",
    "betrayal": "出轨",
    "avoidance": "冷战",
    "misunderstanding": "误会",
}

_VALID_DOMAINS: frozenset[str] = frozenset(QUERY_BEHAVIOR) | {"other"}

logger = logging.getLogger(__name__)


class _DomainResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    conflict_domain: str
    evidence: str = Field(min_length=1)
    confidence: float = Field(ge=0, le=1)


@dataclass(frozen=True, slots=True)
class ConflictResolution:
    domain: ConflictDomain
    evidence: str
    confidence: float


class ConflictDomainResolver(Protocol):
    def resolve(
        self,
        facts: Sequence[Fact],
        perspectives: Sequence[Perspective],
    ) -> ConflictResolution | None: ...


def query_for_conflict(
    domain: ConflictDomain,
    subject: str | None,
) -> str | None:
    behavior = QUERY_BEHAVIOR.get(domain)
    if behavior is None:
        return None
    normalized = normalize_subject(subject)
    return f"{normalized} {behavior}" if normalized else behavior


def conflict_from_keywords(keywords: Sequence[str]) -> ConflictDomain | None:
    if any(keyword.endswith("借钱不还") for keyword in keywords):
        return "debt"
    if any(keyword.endswith("抢功") for keyword in keywords):
        return "work_credit"
    return None


def _source_text(
    facts: Sequence[Fact],
    perspectives: Sequence[Perspective],
) -> str:
    parts = [fact.fact for fact in facts]
    for perspective in perspectives:
        parts.append(perspective.text)
        parts.extend(perspective.scene_tags)
    return "\n".join(parts)


class LLMConflictDomainResolver:
    def __init__(
        self,
        llm: LLMClient,
        *,
        timeout_seconds: float = 2.0,
        min_confidence: float = 0.7,
    ) -> None:
        self._llm = llm
        self._timeout_seconds = timeout_seconds
        self._min_confidence = min_confidence

    def resolve(
        self,
        facts: Sequence[Fact],
        perspectives: Sequence[Perspective],
    ) -> ConflictResolution | None:
        source = _source_text(facts, perspectives)
        if not source.strip():
            return None

        try:
            raw = self._llm.complete(
                build_conflict_domain_request(
                    facts,
                    perspectives,
                    timeout_seconds=self._timeout_seconds,
                )
            )
            parsed = _DomainResponse.model_validate_json(raw)
        except Exception as exc:  # noqa: BLE001 - fallback must never block analysis
            logger.warning(
                "conflict domain resolver unavailable: %s",
                type(exc).__name__,
            )
            return None

        if parsed.conflict_domain not in _VALID_DOMAINS:
            return None
        if parsed.conflict_domain == "other":
            return None
        if parsed.confidence < self._min_confidence:
            return None
        if parsed.evidence not in source:
            return None

        return ConflictResolution(
            domain=cast(ConflictDomain, parsed.conflict_domain),
            evidence=parsed.evidence,
            confidence=parsed.confidence,
        )
