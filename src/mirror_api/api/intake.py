"""Preflight input validation: crisis, empty facts, and inference hints."""

from fastapi import APIRouter, Request

from mirror_api.intake import validate_intake
from mirror_api.relationship import (
    NEEDS_RELATIONSHIP_MESSAGE,
    RelationshipContext,
    RelationshipResolver,
    resolve_relationship,
)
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


def resolve_preflight(
    payload: IntakeValidateRequest,
    *,
    resolver: RelationshipResolver | None = None,
) -> tuple[IntakeValidateResponse | None, RelationshipContext | None]:
    """Return a blocking response or the resolved relationship context."""
    if contains_crisis_signal(payload.facts) or contains_crisis_signal(payload.thoughts):
        return CrisisResponse(message=CRISIS_MESSAGE, hotlines=list(HOTLINES)), None

    decision = validate_intake(payload.facts, payload.thoughts)
    if decision.kind == "empty_facts":
        return EmptyFactsResponse(message=decision.message), None
    if decision.kind == "needs_revision":
        return (
            NeedsRevisionResponse(
                message=decision.message,
                flagged_terms=list(decision.flagged_terms),
            ),
            None,
        )

    relationship = resolve_relationship(
        facts=payload.facts,
        thoughts=payload.thoughts,
        relationship_type=payload.relationship_type,
        relationship_subject=payload.relationship_subject,
        resolver=resolver,
    )
    if relationship is None:
        return NeedsRelationshipResponse(message=NEEDS_RELATIONSHIP_MESSAGE), None

    return None, relationship


def decide(
    payload: IntakeValidateRequest,
    *,
    resolver: RelationshipResolver | None = None,
) -> IntakeValidateResponse:
    """Shared preflight decision used by the validate endpoint."""
    response, _ = resolve_preflight(payload, resolver=resolver)
    return response or IntakeOkResponse()


@router.post("/api/intake/validate", response_model=IntakeValidateResponse)
def validate(payload: IntakeValidateRequest, request: Request) -> IntakeValidateResponse:
    return decide(payload, resolver=request.app.state.relationship_resolver)
