"""Shared pytest fixtures for the mirror_api test suite."""

from pathlib import Path

import pytest

from mirror_api.anchors import AnchorRepository
from tests.support.fake_llm import FakeLLMClient

FIXTURES = Path(__file__).parent / "fixtures"
LICENSED_ANCHORS = FIXTURES / "anchors_licensed.json"


@pytest.fixture
def fake() -> FakeLLMClient:
    return FakeLLMClient()


@pytest.fixture
def repo() -> AnchorRepository:
    return AnchorRepository.from_file(LICENSED_ANCHORS)
