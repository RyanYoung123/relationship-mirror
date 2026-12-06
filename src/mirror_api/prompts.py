"""Build the three independent, serial stage requests.

Each stage gets its own system prompt and its own user payload. Downstream
stages receive only structured output from upstream stages — never the raw
conversation, and never another stage's prompt.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from functools import cache
from pathlib import Path
from typing import TYPE_CHECKING, Any

from mirror_api.llm import LLMRequest
from mirror_api.schemas import Fact, Perspective

if TYPE_CHECKING:
    from mirror_api.anchor_index import AnchorCandidate

_PROMPTS_DIR = Path(__file__).parent / "prompts"

_CORRECTION_INSTRUCTION = (
    "上一次输出包含推断、判断或情感描述。请重新只输出可观察的行为、语言、时间或场景，"
    "并移除所有推断词。"
)

_STAGE_FILES = {
    "fact": "fact_extraction.md",
    "interpretation": "interpretation.md",
    "action": "action.md",
    "anchor_rerank": "anchor_rerank.md",
    "conflict_domain": "conflict_domain.md",
    "relationship": "relationship.md",
}


@cache
def _system_prompt(file_name: str) -> str:
    return (_PROMPTS_DIR / file_name).read_text(encoding="utf-8").strip()


def _user(payload: dict[str, Any]) -> str:
    return json.dumps(payload, ensure_ascii=False)


def build_fact_request(facts_text: str, *, correction: bool = False) -> LLMRequest:
    user = _user({"facts_text": facts_text})
    if correction:
        user = f"{user}\n\n{_CORRECTION_INSTRUCTION}"
    return LLMRequest(
        stage="fact",
        system=_system_prompt(_STAGE_FILES["fact"]),
        user=user,
    )


def build_interpretation_request(
    facts: Sequence[Fact], thoughts_text: str
) -> LLMRequest:
    payload = {
        "facts": [{"id": fact.id, "fact": fact.fact} for fact in facts],
        "thoughts": thoughts_text,
    }
    return LLMRequest(
        stage="interpretation",
        system=_system_prompt(_STAGE_FILES["interpretation"]),
        user=_user(payload),
    )


def build_anchor_rerank_request(
    facts: Sequence[Fact],
    candidates: Sequence[AnchorCandidate],
    *,
    timeout_seconds: float = 5.0,
    relationship_type: str | None = None,
    relationship_subject: str | None = None,
    conflict: str | None = None,
) -> LLMRequest:
    payload = {
        "facts": [{"id": fact.id, "fact": fact.fact} for fact in facts],
        "user_relationship": relationship_type,
        "user_relationship_subject": relationship_subject,
        "user_conflict": conflict,
        "candidates": [
            {
                "id": candidate.id,
                "title": candidate.question_title,
                "content_text": candidate.content_text,
            }
            for candidate in candidates
        ],
    }
    return LLMRequest(
        stage="anchor_rerank",
        system=_system_prompt(_STAGE_FILES["anchor_rerank"]),
        user=_user(payload),
        timeout_seconds=timeout_seconds,
    )


def build_conflict_domain_request(
    facts: Sequence[Fact],
    perspectives: Sequence[Perspective],
    *,
    timeout_seconds: float = 2.0,
) -> LLMRequest:
    payload = {
        "facts": [{"id": fact.id, "fact": fact.fact} for fact in facts],
        "perspectives": [
            {
                "id": perspective.id,
                "text": perspective.text,
                "scene_tags": perspective.scene_tags,
            }
            for perspective in perspectives
        ],
    }
    return LLMRequest(
        stage="conflict_domain",
        system=_system_prompt(_STAGE_FILES["conflict_domain"]),
        user=_user(payload),
        timeout_seconds=timeout_seconds,
    )


def build_relationship_request(
    facts_text: str,
    thoughts_text: str,
    *,
    timeout_seconds: float = 2.0,
) -> LLMRequest:
    payload = {"facts": facts_text, "thoughts": thoughts_text}
    return LLMRequest(
        stage="relationship",
        system=_system_prompt(_STAGE_FILES["relationship"]),
        user=_user(payload),
        timeout_seconds=timeout_seconds,
    )


def build_action_request(
    facts: Sequence[Fact],
    perspectives: Sequence[Perspective],
    followup: str | None,
) -> LLMRequest:
    payload = {
        "facts": [{"id": fact.id, "fact": fact.fact} for fact in facts],
        "perspectives": [
            {
                "id": perspective.id,
                "text": perspective.text,
                "evidence_ids": perspective.evidence_ids,
                "confidence": perspective.confidence,
                "unsupported": perspective.unsupported,
                "scene_tags": perspective.scene_tags,
            }
            for perspective in perspectives
        ],
        "followup": followup,
    }
    return LLMRequest(
        stage="action",
        system=_system_prompt(_STAGE_FILES["action"]),
        user=_user(payload),
    )


__all__ = [
    "build_action_request",
    "build_anchor_rerank_request",
    "build_conflict_domain_request",
    "build_fact_request",
    "build_interpretation_request",
    "build_relationship_request",
]
