"""Analysis endpoint: preflight, session stop-loss, pipeline, and cookie."""

from uuid import uuid4

from fastapi import APIRouter, Request, Response

from mirror_api.api.intake import resolve_preflight
from mirror_api.interpretation import BOUNDARY_NOTICE
from mirror_api.pipeline import run_analysis
from mirror_api.relationship import (
    NEEDS_RELATIONSHIP_MESSAGE,
    topic_for_relationship,
)
from mirror_api.schemas import (
    AnalyzeRequest,
    AnalyzeResponse,
    CrisisResponse,
    EmptyFactsResponse,
    IntakeValidateRequest,
    NeedsRelationshipResponse,
    NeedsRevisionResponse,
    OkResponse,
    StopLossResponse,
)
from mirror_api.sessions import STOP_LOSS_MESSAGE, new_session_id

router = APIRouter()

SESSION_COOKIE = "mirror_session"


@router.post("/api/analyses", response_model=AnalyzeResponse)
def analyse(
    payload: AnalyzeRequest,
    request: Request,
    response: Response,
) -> AnalyzeResponse:
    preflight, relationship = resolve_preflight(
        IntakeValidateRequest(
            facts=payload.facts,
            thoughts=payload.thoughts,
            relationship_type=payload.relationship_type,
            relationship_subject=payload.relationship_subject,
        ),
        resolver=request.app.state.relationship_resolver,
    )
    if isinstance(preflight, CrisisResponse):
        return preflight
    if isinstance(preflight, EmptyFactsResponse):
        return preflight
    if isinstance(preflight, NeedsRevisionResponse):
        return preflight
    if isinstance(preflight, NeedsRelationshipResponse):
        return preflight
    if relationship is None:
        return NeedsRelationshipResponse(message=NEEDS_RELATIONSHIP_MESSAGE)

    settings = request.app.state.settings
    store = request.app.state.session_store
    session_id = request.cookies.get(SESSION_COOKIE) or new_session_id()
    state = store.get_or_create(session_id)

    if store.should_stop_loss(state, payload.facts):
        return StopLossResponse(
            message=STOP_LOSS_MESSAGE,
            previous_action=state.last_action or "",
        )

    result = run_analysis(
        facts_text=payload.facts,
        thoughts_text=payload.thoughts,
        followup=payload.followup,
        llm=request.app.state.llm,
        analysis_id=f"an_{uuid4().hex}",
    )
    anchor_result = request.app.state.anchor_index_service.build(
        result.facts,
        result.perspectives,
        relationship=relationship,
    )

    store.record_success(
        state,
        text=payload.facts,
        action_text=result.action.text,
    )
    response.set_cookie(
        key=SESSION_COOKIE,
        value=session_id,
        httponly=True,
        samesite="lax",
        max_age=settings.session_ttl_seconds,
    )

    return OkResponse(
        analysis_id=result.analysis_id,
        facts=result.facts,
        perspectives=result.perspectives,
        action=result.action,
        anchor_keywords=anchor_result.keywords,
        used_keyword=anchor_result.used_keyword,
        anchor_status=anchor_result.status,
        anchor_topic=(
            None
            if anchor_result.status in {"error", "needs_relationship"}
            else topic_for_relationship(relationship, anchor_result.conflict)
        ),
        anchor_indexes=anchor_result.indexes,
        boundary_notice=BOUNDARY_NOTICE,
    )
