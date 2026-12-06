"""Optional structured LLM resolver for low-confidence relationship targets."""

from __future__ import annotations

import json
import logging
from typing import Any

from mirror_api.llm import LLMClient
from mirror_api.prompts import build_relationship_request
from mirror_api.relationship import (
    RelationshipContext,
    RelationshipResolution,
)

logger = logging.getLogger(__name__)

_VALID_TYPES: set[str] = {
    "romantic",
    "family",
    "work",
    "friend",
    "stranger",
}

__all__ = ["LLMRelationshipResolver"]


class LLMRelationshipResolver:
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

    def resolve(self, facts: str, thoughts: str) -> RelationshipResolution | None:
        try:
            raw = self._llm.complete(
                build_relationship_request(
                    facts,
                    thoughts,
                    timeout_seconds=self._timeout_seconds,
                )
            )
            payload = json.loads(raw)
            return self._validate(payload, facts=facts, thoughts=thoughts)
        except Exception as exc:  # noqa: BLE001 - resolver must never block analysis
            logger.warning(
                "relationship resolver unavailable: %s",
                type(exc).__name__,
            )
            return None

    def _validate(
        self,
        payload: Any,
        *,
        facts: str,
        thoughts: str,
    ) -> RelationshipResolution | None:
        if not isinstance(payload, dict):
            return None

        relationship_type = payload.get("relationship_type")
        subject = payload.get("relationship_subject")
        evidence = payload.get("evidence")
        confidence = payload.get("confidence")

        if relationship_type not in _VALID_TYPES:
            return None
        if not isinstance(subject, str) or not subject.strip():
            return None
        if not isinstance(evidence, str) or not evidence.strip():
            return None
        if not isinstance(confidence, (int, float)) or isinstance(confidence, bool):
            return None

        subject = subject.strip()
        evidence = evidence.strip()
        source = f"{facts}\n{thoughts}"
        if evidence not in source:
            return None
        if subject not in evidence:
            return None
        if not 0.0 <= float(confidence) <= 1.0:
            return None
        if float(confidence) < self._min_confidence:
            return None

        return RelationshipResolution(
            RelationshipContext(
                relationship_type,  # type: ignore[arg-type]
                subject,
            ),
            evidence=evidence,
            confidence=float(confidence),
        )
