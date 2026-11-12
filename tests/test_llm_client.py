"""Tests for the real OpenAI-compatible client."""

import json

import httpx
import pytest

from mirror_api.config import Settings
from mirror_api.llm import LLMRequest, LLMTransportError, OpenAICompatibleClient


def settings(**overrides) -> Settings:
    values = {"openai_api_key": "k", "openai_model": "m", "_env_file": None}
    values.update(overrides)
    return Settings(**values)


def test_complete_sends_one_system_and_one_user_message():
    seen: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["body"] = json.loads(request.content)
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": '{"facts": []}'}}]},
        )

    client = OpenAICompatibleClient(
        settings(),
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )

    result = client.complete(LLMRequest(stage="fact", system="S", user="U"))

    assert result == '{"facts": []}'
    body = seen["body"]
    assert [message["role"] for message in body["messages"]] == ["system", "user"]
    assert body["messages"][0]["content"] == "S"
    assert body["messages"][1]["content"] == "U"
    assert body["model"] == "m"
    assert body["response_format"] == {"type": "json_object"}


def test_missing_api_key_fails_on_call_not_construction():
    client = OpenAICompatibleClient(settings(openai_api_key=""))

    with pytest.raises(LLMTransportError):
        client.complete(LLMRequest(stage="fact", system="S", user="U"))


def test_transport_error_does_not_leak_user_content():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, json={"error": "boom"})

    client = OpenAICompatibleClient(
        settings(),
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )

    with pytest.raises(LLMTransportError) as excinfo:
        client.complete(LLMRequest(stage="fact", system="S", user="机密想法标记"))

    assert "机密想法标记" not in str(excinfo.value)


def test_similarity_threshold_reads_env(monkeypatch):
    monkeypatch.setenv("MIRROR_SESSION_SIMILARITY_THRESHOLD", "0.5")

    assert Settings(_env_file=None).session_similarity_threshold == 0.5


def test_anchor_path_reads_env(monkeypatch):
    monkeypatch.setenv("MIRROR_ANCHOR_DATA_PATH", "custom/anchors.json")

    assert str(Settings(_env_file=None).anchor_data_path).endswith("anchors.json")
