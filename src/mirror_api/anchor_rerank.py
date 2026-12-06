"""Strict semantic reranking for Zhihu anchor candidates.

The reranker keeps a candidate only when both the relationship type and the
conflict nature match the user context. Any ambiguity or failure fails closed:
the caller receives no candidates and the frontend shows its normal fallback.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Sequence
from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field

from mirror_api.anchor_index import AnchorCandidate
from mirror_api.conflict_domain import ConflictDomain
from mirror_api.llm import LLMClient
from mirror_api.prompts import build_anchor_rerank_request
from mirror_api.relationship import RelationshipType
from mirror_api.schemas import Fact

__all__ = ["AnchorReranker", "LLMAnchorReranker"]

Relationship = Literal[
    "romantic",
    "family",
    "work",
    "friend",
    "stranger",
    "unknown",
]

Conflict = Literal[
    "busy_neglect",
    "misunderstanding",
    "disinterest",
    "control",
    "betrayal",
    "jealousy",
    "boundary",
    "avoidance",
    "debt",
    "work_credit",
    "other",
]

logger = logging.getLogger(__name__)


class _StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RerankUser(_StrictModel):
    relationship: Relationship
    conflict: Conflict


class RerankDecision(_StrictModel):
    id: int
    relationship: Relationship
    conflict: Conflict
    keep: bool


class RerankResponse(_StrictModel):
    user: RerankUser
    decisions: list[RerankDecision] = Field(default_factory=list)


class AnchorReranker(Protocol):
    def rerank(
        self,
        facts: Sequence[Fact],
        candidates: Sequence[AnchorCandidate],
        *,
        relationship_type: RelationshipType | None = None,
        relationship_subject: str | None = None,
        conflict: ConflictDomain | None = None,
    ) -> list[AnchorCandidate]: ...


class LLMAnchorReranker:
    def __init__(
        self,
        llm: LLMClient,
        *,
        timeout_seconds: float = 5.0,
        max_candidates: int = 5,
    ) -> None:
        self._llm = llm
        self._timeout_seconds = timeout_seconds
        self._max_candidates = max_candidates

    def rerank(
        self,
        facts: Sequence[Fact],
        candidates: Sequence[AnchorCandidate],
        *,
        relationship_type: RelationshipType | None = None,
        relationship_subject: str | None = None,
        conflict: ConflictDomain | None = None,
    ) -> list[AnchorCandidate]:
        selected = list(candidates[: self._max_candidates])
        if not selected or relationship_type == "unknown":
            return []

        started = time.monotonic()
        try:
            request = build_anchor_rerank_request(
                facts,
                selected,
                timeout_seconds=self._timeout_seconds,
                relationship_type=relationship_type,
                relationship_subject=relationship_subject,
                conflict=conflict,
            )
            raw = self._llm.complete(request)
            parsed = RerankResponse.model_validate_json(raw)
        except Exception as exc:  # noqa: BLE001 - rerank must not block analysis
            logger.warning(
                "anchor rerank failed stage=anchor_rerank duration_ms=%.1f "
                "candidates=%d error_type=%s",
                (time.monotonic() - started) * 1000,
                len(selected),
                type(exc).__name__,
            )
            return []

        user_relationship = relationship_type or parsed.user.relationship
        user_conflict = conflict or parsed.user.conflict
        if user_relationship == "unknown" or user_conflict == "unknown":
            logger.info(
                "anchor rerank completed stage=anchor_rerank duration_ms=%.1f "
                "candidates=%d kept=0",
                (time.monotonic() - started) * 1000,
                len(selected),
            )
            return []

        decisions = {decision.id: decision for decision in parsed.decisions}
        kept: list[AnchorCandidate] = []
        for candidate in selected:
            decision = decisions.get(candidate.id)
            if decision is None or not decision.keep:
                continue
            if decision.relationship == "unknown" or decision.conflict == "unknown":
                continue
            if decision.relationship != user_relationship:
                continue
            if decision.conflict != user_conflict:
                continue
            kept.append(candidate)

        logger.info(
            "anchor rerank completed stage=anchor_rerank duration_ms=%.1f "
            "candidates=%d kept=%d",
            (time.monotonic() - started) * 1000,
            len(selected),
            len(kept),
        )
        return kept
