"""Lightweight anchor rematch endpoint.

Only keyword extraction, CLI search, and semantic reranking run here. The
three analysis LLM stages are never repeated.
"""

from fastapi import APIRouter, HTTPException, Request

from mirror_api.relationship import (
    NEEDS_RELATIONSHIP_MESSAGE,
    resolve_relationship,
    topic_for_relationship,
)
from mirror_api.schemas import AnchorRematchRequest, AnchorRematchResponse

router = APIRouter()


@router.post("/api/anchors/rematch", response_model=AnchorRematchResponse)
def rematch(
    payload: AnchorRematchRequest,
    request: Request,
) -> AnchorRematchResponse:
    facts_text = " ".join(fact.fact for fact in payload.facts)
    relationship = resolve_relationship(
        facts=facts_text,
        thoughts="",
        relationship_type=payload.relationship_type,
        relationship_subject=payload.relationship_subject,
    )
    if relationship is None or relationship.type == "unknown":
        return AnchorRematchResponse(
            anchor_status="needs_relationship",
            message=NEEDS_RELATIONSHIP_MESSAGE,
        )

    limiter = request.app.state.rematch_limiter
    if not limiter.try_acquire(payload.analysis_id):
        raise HTTPException(
            status_code=429,
            detail="补充关系后再匹配的次数已用完。",
        )

    result = request.app.state.anchor_index_service.build(
        payload.facts,
        payload.perspectives,
        relationship=relationship,
    )
    return AnchorRematchResponse(
        anchor_status=result.status,
        anchor_topic=(
            None
            if result.status in {"error", "needs_relationship"}
            else topic_for_relationship(relationship, result.conflict)
        ),
        used_keyword=result.used_keyword,
        anchor_keywords=result.keywords,
        anchor_indexes=result.indexes,
    )
