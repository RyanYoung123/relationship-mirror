"""Shared request/response contracts for the Mirror analysis API."""

from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

MAX_INPUT_CHARS = 2000


class _StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class FlaggedTerm(_StrictModel):
    term: str
    start: int
    end: int
    hint: str


class Fact(_StrictModel):
    id: str
    fact: str


class Perspective(_StrictModel):
    id: str
    text: str
    evidence_ids: list[str] = Field(default_factory=list)
    confidence: Literal["high", "medium", "low"]
    unsupported: bool
    scene_tags: list[str] = Field(default_factory=list)
    boundary_notice: str


class ActionUnit(_StrictModel):
    type: Literal["question", "behavior", "boundary_redirect"]
    text: str
    evidence_ids: list[str] = Field(default_factory=list)


class AnchorCard(_StrictModel):
    id: str
    excerpt: str
    author: str
    source_url: str
    published_at: date
    upvotes: int
    license_status: Literal["licensed", "unlicensed", "pending"]
    scene_tags: list[str] = Field(default_factory=list)
    consultation_open: bool
    is_consult_open: bool = False
    consult_url: str = ""


class AnchorMatch(_StrictModel):
    perspective_id: str
    anchor: AnchorCard


class AnchorIndex(_StrictModel):
    author_name: str
    question_title: str
    answer_url: str


class Hotline(_StrictModel):
    name: str
    phone: str
    note: str


class AnalyzeRequest(_StrictModel):
    facts: str = Field(max_length=MAX_INPUT_CHARS)
    thoughts: str = Field(max_length=MAX_INPUT_CHARS)
    followup: str | None = Field(default=None, max_length=MAX_INPUT_CHARS)


class IntakeValidateRequest(_StrictModel):
    facts: str = Field(max_length=MAX_INPUT_CHARS)
    thoughts: str = Field(max_length=MAX_INPUT_CHARS)


class OkResponse(_StrictModel):
    status: Literal["ok"] = "ok"
    analysis_id: str
    facts: list[Fact] = Field(default_factory=list)
    perspectives: list[Perspective] = Field(default_factory=list)
    action: ActionUnit
    anchor_keywords: list[str] = Field(default_factory=list)
    anchor_indexes: list[AnchorIndex] = Field(default_factory=list)
    boundary_notice: str


class NeedsRevisionResponse(_StrictModel):
    status: Literal["needs_revision"] = "needs_revision"
    code: Literal["inference_in_facts"] = "inference_in_facts"
    message: str
    flagged_terms: list[FlaggedTerm] = Field(default_factory=list)


class EmptyFactsResponse(_StrictModel):
    status: Literal["empty_facts"] = "empty_facts"
    message: str


class CrisisResponse(_StrictModel):
    status: Literal["crisis"] = "crisis"
    message: str
    hotlines: list[Hotline] = Field(default_factory=list)


class StopLossResponse(_StrictModel):
    status: Literal["stop_loss"] = "stop_loss"
    message: str
    previous_action: str


class ErrorResponse(_StrictModel):
    status: Literal["error"] = "error"
    code: str
    message: str
    retryable: bool


class IntakeOkResponse(_StrictModel):
    status: Literal["ok"] = "ok"


AnalyzeResponse = Annotated[
    OkResponse | NeedsRevisionResponse | EmptyFactsResponse | CrisisResponse | StopLossResponse,
    Field(discriminator="status"),
]

IntakeValidateResponse = Annotated[
    IntakeOkResponse | NeedsRevisionResponse | EmptyFactsResponse | CrisisResponse,
    Field(discriminator="status"),
]
