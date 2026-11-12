"""LLM request/response protocol and the OpenAI-compatible implementation."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Protocol

import httpx
from openai import OpenAI, OpenAIError

from mirror_api.config import Settings

Stage = Literal["fact", "interpretation", "action"]


@dataclass(frozen=True, slots=True)
class LLMRequest:
    stage: Stage
    system: str
    user: str


class LLMClient(Protocol):
    def complete(self, request: LLMRequest) -> str: ...


class LLMTransportError(RuntimeError):
    """Raised when the upstream model cannot be reached or returns nothing."""


class OpenAICompatibleClient:
    """Minimal client for any OpenAI-compatible chat completions endpoint."""

    def __init__(
        self,
        settings: Settings,
        http_client: httpx.Client | None = None,
    ) -> None:
        self._settings = settings
        self._http_client = http_client

    def complete(self, request: LLMRequest) -> str:
        if not self._settings.openai_api_key:
            raise LLMTransportError("模型服务未配置。")

        try:
            client = OpenAI(
                api_key=self._settings.openai_api_key,
                base_url=self._settings.openai_base_url,
                http_client=self._http_client,  # type: ignore[arg-type]
            )
            response = client.chat.completions.create(
                model=self._settings.openai_model,
                messages=[
                    {"role": "system", "content": request.system},
                    {"role": "user", "content": request.user},
                ],
                response_format={"type": "json_object"},
                temperature=0.2,
            )
        except (OpenAIError, httpx.HTTPError):
            # Never include request content in the error: the exception may
            # reach logs or an API error body.
            raise LLMTransportError("模型服务暂时不可用。") from None

        content = response.choices[0].message.content
        if not content:
            raise LLMTransportError("模型返回为空。")
        return content


__all__ = [
    "LLMClient",
    "LLMRequest",
    "LLMTransportError",
    "OpenAICompatibleClient",
    "Stage",
]
