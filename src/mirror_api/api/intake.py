"""Preflight input validation: crisis, empty facts, and inference hints."""

from fastapi import APIRouter

from mirror_api.intake import validate_intake
from mirror_api.relationship import NEEDS_RELATIONSHIP_MESSAGE, resolve_relationship
from mirror_api.safety import CRISIS_MESSAGE, HOTLINES, contains_crisis_signal
from mirror_api.schemas import (
    CrisisResponse,
    EmptyFactsResponse,
    IntakeOkResponse,
    IntakeValidateRequest,
    IntakeValidateResponse,
    NeedsRelationshipResponse,
    NeedsRevisionResponse,
)

router = APIRouter()


def decide(payload: IntakeValidateRequest) -> IntakeValidateResponse:
    """Shared preflight decision used by both API endpoints."""
    if contains_crisis_signal(payload.facts) or contains_crisis_signal(payload.thoughts):
        return CrisisResponse(message=CRISIS_MESSAGE, hotlines=list(HOTLINES))

    decision = validate_intake(payload.facts, payload.thoughts)
    if decision.kind == "empty_facts":
        return EmptyFactsResponse(message=decision.message)
    if decision.kind == "needs_revision":
        return NeedsRevisionResponse(
            message=decision.message,
            flagged_terms=list(decision.flagged_terms),
        )

    relationship = resolve_relationship(
        facts=payload.facts,
        thoughts=payload.thoughts,
        relationship_type=payload.relationship_type,
        relationship_subject=payload.relationship_subject,
    )
    if relationship is None:
        return NeedsRelationshipResponse(message=NEEDS_RELATIONSHIP_MESSAGE)

    return IntakeOkResponse()


@router.post("/api/intake/validate", response_model=IntakeValidateResponse)
def validate(payload: IntakeValidateRequest) -> IntakeValidateResponse:
    return decide(payload)
