"""FastAPI dependencies backed by ``app.state`` (overridable in tests)."""

from fastapi import Request

from mirror_api.anchors import AnchorRepository
from mirror_api.llm import LLMClient
from mirror_api.sessions import SessionStore


def get_llm(request: Request) -> LLMClient:
    return request.app.state.llm


def get_anchor_repo(request: Request) -> AnchorRepository:
    return request.app.state.anchor_repo


def get_session_store(request: Request) -> SessionStore:
    return request.app.state.session_store


__all__ = ["get_anchor_repo", "get_llm", "get_session_store"]
