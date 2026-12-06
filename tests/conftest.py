"""Shared pytest fixtures for the mirror_api test suite."""

import pytest
from fastapi.testclient import TestClient

from mirror_api.main import create_app
from mirror_api.sessions import SessionStore
from tests.support.fake_anchor_index import FakeAnchorIndexService
from tests.support.fake_llm import FakeLLMClient
from tests.support.fake_relationship_resolver import FakeRelationshipResolver


@pytest.fixture
def fake() -> FakeLLMClient:
    return FakeLLMClient()


@pytest.fixture
def fake_llm() -> FakeLLMClient:
    return FakeLLMClient()


@pytest.fixture
def anchor_index_service() -> FakeAnchorIndexService:
    return FakeAnchorIndexService()


@pytest.fixture
def session_store() -> SessionStore:
    return SessionStore(ttl_seconds=1800, similarity_threshold=0.82)


@pytest.fixture
def relationship_resolver() -> FakeRelationshipResolver:
    return FakeRelationshipResolver()


@pytest.fixture
def client(
    fake_llm: FakeLLMClient,
    anchor_index_service: FakeAnchorIndexService,
    session_store: SessionStore,
    relationship_resolver: FakeRelationshipResolver,
) -> TestClient:
    app = create_app(
        llm=fake_llm,
        anchor_index_service=anchor_index_service,  # type: ignore[arg-type]
        session_store=session_store,
        relationship_resolver=relationship_resolver,
    )
    return TestClient(app)


@pytest.fixture
def queue_happy(fake_llm: FakeLLMClient):
    def _queue(times: int = 1) -> None:
        for _ in range(times):
            fake_llm.queue(
                "fact",
                {
                    "facts": [
                        {"fact": "我发了三条消息"},
                        {"fact": "对方没有回复"},
                    ]
                },
            )
            fake_llm.queue(
                "interpretation",
                {
                    "perspectives": [
                        {
                            "text": "对方可能只是忙于其他事情",
                            "evidence_ids": ["E-001", "E-002"],
                            "confidence": "medium",
                            "unsupported": False,
                            "scene_tags": ["已读不回"],
                        },
                        {
                            "text": "对方可能不知如何回应",
                            "evidence_ids": ["E-002"],
                            "confidence": "low",
                            "unsupported": False,
                            "scene_tags": [],
                        },
                    ]
                },
            )
            fake_llm.queue(
                "action",
                {
                    "action": {
                        "type": "question",
                        "text": "你看到消息的时候，当时在忙什么？",
                        "evidence_ids": ["E-001"],
                    }
                },
            )

    return _queue
