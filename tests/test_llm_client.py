"""Tests for the real OpenAI-compatible client."""

import json
from types import SimpleNamespace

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


def test_complete_passes_per_request_timeout(monkeypatch):
    captured: dict[str, object] = {}

    class FakeCompletions:
        def create(self, **kwargs):
            captured.update(kwargs)
            return SimpleNamespace(
                choices=[
                    SimpleNamespace(message=SimpleNamespace(content='{"ok": true}'))
                ]
            )

    class FakeOpenAI:
        def __init__(self, *args, **kwargs):
            self.chat = SimpleNamespace(completions=FakeCompletions())

    monkeypatch.setattr("mirror_api.llm.OpenAI", FakeOpenAI)

    client = OpenAICompatibleClient(settings())
    client.complete(
        LLMRequest(
            stage="anchor_rerank",
            system="S",
            user="U",
            timeout_seconds=5.0,
        )
    )

    assert captured["timeout"] == 5.0


def test_missing_api_key_fails_on_call_not_construction():
    client = OpenAICompatibleClient(settings(openai_api_key=""))

    with pytest.raises(LLMTransportError) as excinfo:
        client.complete(LLMRequest(stage="fact", system="S", user="U"))

    error = excinfo.value
    assert error.code == "llm_not_configured"
    assert error.retryable is False


def test_upstream_insufficient_balance_is_actionable_and_not_retryable():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            402,
            json={
                "error": {
                    "type": "invalid_request_error",
                    "message": "Insufficient balance. Top up at https://opencode.ai/console.",
                }
            },
        )

    client = OpenAICompatibleClient(
        settings(),
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )

    with pytest.raises(LLMTransportError) as excinfo:
        client.complete(LLMRequest(stage="fact", system="S", user="U"))

    error = excinfo.value
    assert error.status_code == 402
    assert error.code == "llm_insufficient_balance"
    assert error.retryable is False
    assert "余额不足" in error.user_message


def test_upstream_forbidden_explains_free_model_restriction():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(403, json={"error": {"message": "forbidden"}})

    client = OpenAICompatibleClient(
        settings(),
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )

    with pytest.raises(LLMTransportError) as excinfo:
        client.complete(LLMRequest(stage="fact", system="S", user="U"))

    error = excinfo.value
    assert error.status_code == 403
    assert error.code == "llm_forbidden"
    assert error.retryable is False
    assert "免费模型" in error.user_message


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


def test_anchor_rerank_default_timeout(monkeypatch):
    monkeypatch.delenv("MIRROR_ANCHOR_RERANK_TIMEOUT_SECONDS", raising=False)

    assert Settings(_env_file=None).anchor_rerank_timeout_seconds == 5.0


def test_anchor_rerank_settings_read_env(monkeypatch):
    monkeypatch.setenv("MIRROR_ANCHOR_RERANK_ENABLED", "false")
    monkeypatch.setenv("MIRROR_ANCHOR_RERANK_TIMEOUT_SECONDS", "1.5")

    settings = Settings(_env_file=None)

    assert settings.anchor_rerank_enabled is False
    assert settings.anchor_rerank_timeout_seconds == 1.5


def test_zhihu_cli_settings_read_env(monkeypatch):
    monkeypatch.setenv("ZHIHU_CLI_COMMAND", r"C:\Tools\zhihu-cli.exe")
    monkeypatch.setenv("ZHIHU_CLI_TIMEOUT_SECONDS", "2.5")
    monkeypatch.setenv("ZHIHU_CLI_DAILY_QUOTA", "42")
    monkeypatch.setenv("ZHIHU_CLI_LIMIT", "7")

    settings = Settings(_env_file=None)

    assert settings.zhihu_cli_command == r"C:\Tools\zhihu-cli.exe"
    assert settings.zhihu_cli_timeout_seconds == 2.5
    assert settings.zhihu_cli_daily_quota == 42
    assert settings.zhihu_cli_limit == 7
