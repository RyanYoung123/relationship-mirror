"""Application factory and process-level app instance."""

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from mirror_api.anchors import AnchorRepository, load_repository_with_fallback
from mirror_api.api import analyses, health, intake
from mirror_api.config import Settings
from mirror_api.llm import (
    LLMClient,
    LLMTransportError,
    OpenAICompatibleClient,
)
from mirror_api.pipeline import PipelineError
from mirror_api.schemas import ErrorResponse
from mirror_api.sessions import SessionStore

BUILTIN_ANCHOR_DATA_PATH = Path(__file__).parent / "data" / "anchors.json"


def create_app(
    *,
    settings: Settings | None = None,
    llm: LLMClient | None = None,
    anchor_repo: AnchorRepository | None = None,
    session_store: SessionStore | None = None,
) -> FastAPI:
    settings = settings or Settings()
    app = FastAPI(title="照见 Mirror", version="0.1.0")
    app.state.settings = settings
    app.state.llm = llm or OpenAICompatibleClient(settings)
    app.state.anchor_repo = anchor_repo or load_repository_with_fallback(
        settings.anchor_data_path,
        BUILTIN_ANCHOR_DATA_PATH,
    )
    app.state.session_store = session_store or SessionStore(
        ttl_seconds=settings.session_ttl_seconds,
        similarity_threshold=settings.session_similarity_threshold,
    )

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
