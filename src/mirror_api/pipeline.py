"""Serial orchestration of the three independent LLM stages.

The pipeline never shares conversation history between stages: each request is
built from structured upstream output only. A stage failure returns no partial
result; the caller receives a ``PipelineError`` with a stable code.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from mirror_api.action import (
    FALLBACK_ACTION,
    ForbiddenActionError,
    RawAction,
    normalize_action,
)
from mirror_api.anchors import AnchorRepository, match_anchors
from mirror_api.fact_filter import assign_evidence_ids, clean_fact_texts
from mirror_api.interpretation import (
    InterpretationShapeError,
    RawPerspective,
    normalize_perspectives,
)
from mirror_api.llm import LLMClient
from mirror_api.prompts import (
    build_action_request,
    build_fact_request,
    build_interpretation_request,
)
from mirror_api.schemas import ActionUnit, AnchorMatch, Fact, Perspective

MAX_STAGE_ATTEMPTS = 2


class PipelineError(RuntimeError):
    def __init__(self, code: str, message: str | None = None) -> None:
        super().__init__(message or code)
        self.code = code


@dataclass(frozen=True, slots=True)
class AnalysisResult:
    analysis_id: str
    facts: list[Fact]
    perspectives: list[Perspective]
    action: ActionUnit
    anchors: list[AnchorMatch]


class _RawFact(BaseModel):
    model_config = ConfigDict(extra="ignore")
    fact: str


class FactExtractionPayload(BaseModel):
    model_config = ConfigDict(extra="ignore")
    facts: list[_RawFact] = Field(default_factory=list)


class InterpretationPayload(BaseModel):
    model_config = ConfigDict(extra="ignore")
    perspectives: list[RawPerspective]


class ActionPayload(BaseModel):
    model_config = ConfigDict(extra="ignore")
    action: RawAction


def _extract_facts(
    *, facts_text: str, llm: LLMClient
) -> list[Fact]:
    facts: list[Fact] = []
    for attempt in range(MAX_STAGE_ATTEMPTS):
        raw = llm.complete(build_fact_request(facts_text, correction=attempt > 0))
        try:
            payload = FactExtractionPayload.model_validate_json(raw)
        except ValidationError:
            continue
        facts = assign_evidence_ids(
            clean_fact_texts([item.fact for item in payload.facts])
        )
        if facts:
            return facts
    raise PipelineError("fact_extraction_empty")


def _derive_perspectives(
    *, facts: Sequence[Fact], thoughts_text: str, llm: LLMClient
) -> list[Perspective]:
    for _ in range(MAX_STAGE_ATTEMPTS):
        raw = llm.complete(build_interpretation_request(facts, thoughts_text))
        try:
            payload = InterpretationPayload.model_validate_json(raw)
            return normalize_perspectives(payload.perspectives, facts)
        except (ValidationError, InterpretationShapeError):
            continue
    raise PipelineError("interpretation_failed")


def _produce_action(
    *,
    facts: Sequence[Fact],
    perspectives: Sequence[Perspective],
    followup: str | None,
    llm: LLMClient,
) -> ActionUnit:
    action: ActionUnit | None = None
    forbidden_only = True
    for _ in range(MAX_STAGE_ATTEMPTS):
        raw = llm.complete(build_action_request(facts, perspectives, followup))
        try:
            payload = ActionPayload.model_validate_json(raw)
            action = normalize_action(payload.action, facts, followup)
            return action
        except ForbiddenActionError:
            continue
        except (ValidationError, ValueError):
            forbidden_only = False
            continue
    if forbidden_only and action is None:
        return FALLBACK_ACTION.model_copy(deep=True)
    raise PipelineError("action_failed")


def run_analysis(
    *,
    facts_text: str,
    thoughts_text: str,
    followup: str | None = None,
    llm: LLMClient,
    anchors: AnchorRepository,
    analysis_id: str,
) -> AnalysisResult:
    facts = _extract_facts(facts_text=facts_text, llm=llm)
    perspectives = _derive_perspectives(
        facts=facts, thoughts_text=thoughts_text, llm=llm
    )
    action = _produce_action(
        facts=facts,
        perspectives=perspectives,
        followup=followup,
        llm=llm,
    )
    return AnalysisResult(
        analysis_id=analysis_id,
        facts=facts,
        perspectives=perspectives,
        action=action,
        anchors=match_anchors(perspectives, anchors),
    )


__all__ = [
    "AnalysisResult",
    "PipelineError",
    "run_analysis",
]
