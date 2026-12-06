"""Application factory and process-level app instance."""

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from mirror_api.anchor_index import AnchorIndexService
from mirror_api.anchor_rerank import LLMAnchorReranker
from mirror_api.api import analyses, anchors, health, intake
from mirror_api.cli_quota import DailyQuota
from mirror_api.config import Settings
from mirror_api.conflict_domain import (
    ConflictDomainResolver,
    LLMConflictDomainResolver,
)
from mirror_api.llm import (
    LLMClient,
    LLMTransportError,
    OpenAICompatibleClient,
)
from mirror_api.pipeline import PipelineError
from mirror_api.relationship import RelationshipResolver
from mirror_api.relationship_resolver import LLMRelationshipResolver
from mirror_api.rematch_limiter import RematchLimiter
from mirror_api.schemas import ErrorResponse
from mirror_api.sessions import SessionStore
from mirror_api.zhihu_cli import ZhihuCLIClient


def create_app(
    *,
    settings: Settings | None = None,
    llm: LLMClient | None = None,
    anchor_index_service: AnchorIndexService | None = None,
    rematch_limiter: RematchLimiter | None = None,
    session_store: SessionStore | None = None,
    relationship_resolver: RelationshipResolver | None = None,
    conflict_domain_resolver: ConflictDomainResolver | None = None,
) -> FastAPI:
    settings = settings or Settings()
    app = FastAPI(title="照见 Mirror", version="0.1.0")
    app.state.settings = settings
    app.state.llm = llm or OpenAICompatibleClient(settings)
    app.state.relationship_resolver = relationship_resolver or LLMRelationshipResolver(
        app.state.llm,
        timeout_seconds=settings.relationship_llm_timeout_seconds,
        min_confidence=settings.relationship_llm_min_confidence,
    )
    reranker = None
    if settings.anchor_rerank_enabled:
        reranker = LLMAnchorReranker(
            app.state.llm,
            timeout_seconds=settings.anchor_rerank_timeout_seconds,
        )
    domain_resolver: ConflictDomainResolver | None = None
    if settings.anchor_conflict_llm_enabled:
        domain_resolver = conflict_domain_resolver or LLMConflictDomainResolver(
            app.state.llm,
            timeout_seconds=settings.anchor_conflict_llm_timeout_seconds,
            min_confidence=settings.anchor_conflict_llm_min_confidence,
        )
    app.state.anchor_index_service = anchor_index_service or AnchorIndexService(
        cli=ZhihuCLIClient(
            executable=settings.zhihu_cli_command or None,
            timeout_seconds=settings.zhihu_cli_timeout_seconds,
            count=settings.zhihu_cli_limit,
        ),
        quota=DailyQuota(limit=settings.zhihu_cli_daily_quota),
        reranker=reranker,
        domain_resolver=domain_resolver,
    )
    app.state.session_store = session_store or SessionStore(
        ttl_seconds=settings.session_ttl_seconds,
        similarity_threshold=settings.session_similarity_threshold,
    )
    app.state.rematch_limiter = rematch_limiter or RematchLimiter()

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health.router)
    app.include_router(intake.router)
    app.include_router(analyses.router)
    app.include_router(anchors.router)

    @app.exception_handler(PipelineError)
    def _handle_pipeline_error(
        request: Request, exc: PipelineError
    ) -> JSONResponse:
        payload = ErrorResponse(
            code=exc.code,
            message="分析暂时失败，请重试。",
            retryable=True,
        )
        return JSONResponse(status_code=502, content=payload.model_dump())

    @app.exception_handler(LLMTransportError)
    def _handle_transport_error(
        request: Request, exc: LLMTransportError
    ) -> JSONResponse:
        payload = ErrorResponse(
            code=exc.code,
            message=exc.user_message,
            retryable=exc.retryable,
        )
        return JSONResponse(status_code=502, content=payload.model_dump())

    return app


app = create_app()
