"""LLM request/response protocol and the OpenAI-compatible implementation."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal, Protocol

import httpx
from openai import APIStatusError, OpenAI, OpenAIError

from mirror_api.config import Settings

Stage = Literal[
    "fact",
    "interpretation",
    "action",
    "anchor_rerank",
    "conflict_domain",
    "relationship",
]


@dataclass(frozen=True, slots=True)
class LLMRequest:
    stage: Stage
    system: str
    user: str
    timeout_seconds: float | None = None


class LLMClient(Protocol):
    def complete(self, request: LLMRequest) -> str: ...


class LLMTransportError(RuntimeError):
    """Upstream model failure with an actionable, user-safe description.

    ``message`` is for developers and must never contain request content.
    ``user_message`` is the Chinese copy shown by the API error response.
    """

    def __init__(
        self,
        message: str,
        *,
        code: str = "llm_unavailable",
        user_message: str | None = None,
        status_code: int | None = None,
        retryable: bool = True,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.user_message = user_message or "模型服务暂时不可用，请稍后重试。"
        self.status_code = status_code
        self.retryable = retryable


def _from_status_error(exc: APIStatusError) -> LLMTransportError:
    status = exc.status_code
    if status == 401:
        return LLMTransportError(
            "upstream 401",
            code="llm_auth_failed",
            user_message="模型凭证无效，请检查 .env 中的 MIRROR_OPENAI_API_KEY。",
            status_code=status,
            retryable=False,
        )
    if status == 402:
        return LLMTransportError(
            "upstream 402",
            code="llm_insufficient_balance",
            user_message="模型账户余额不足或额度已用尽，请充值或更换模型后重试。",
            status_code=status,
            retryable=False,
        )
    if status == 403:
        return LLMTransportError(
            "upstream 403",
            code="llm_forbidden",
            user_message=(
                "当前模型无权访问。免费模型只能在 OpenCode 内使用；"
                "请充值或改用付费模型。"
            ),
            status_code=status,
            retryable=False,
        )
    if status == 404:
        return LLMTransportError(
            "upstream 404",
            code="llm_model_not_found",
            user_message="找不到指定模型，请检查 .env 中的 MIRROR_OPENAI_MODEL。",
            status_code=status,
            retryable=False,
        )
    if status == 429:
        return LLMTransportError(
            "upstream 429",
            code="llm_rate_limited",
            user_message="模型请求过于频繁，请稍后重试。",
            status_code=status,
            retryable=True,
        )
    if 400 <= status < 500:
        return LLMTransportError(
            f"upstream {status}",
            code="llm_request_rejected",
            user_message="模型拒绝了请求，请检查模型与参数配置。",
            status_code=status,
            retryable=False,
        )
    return LLMTransportError(
        f"upstream {status}",
        code="llm_unavailable",
        user_message="模型服务暂时不可用，请稍后重试。",
        status_code=status,
        retryable=True,
    )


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
            raise LLMTransportError(
                "模型服务未配置。",
                code="llm_not_configured",
                user_message="模型服务未配置，请检查 .env 中的 MIRROR_OPENAI_API_KEY。",
                retryable=False,
            )

        try:
            client = OpenAI(
                api_key=self._settings.openai_api_key,
                base_url=self._settings.openai_base_url,
                http_client=self._http_client,  # type: ignore[arg-type]
            )
            create_kwargs: dict[str, Any] = {
                "model": self._settings.openai_model,
                "messages": [
                    {"role": "system", "content": request.system},
                    {"role": "user", "content": request.user},
                ],
                "response_format": {"type": "json_object"},
                "temperature": 0.2,
            }
            if request.timeout_seconds is not None:
                create_kwargs["timeout"] = request.timeout_seconds
            response = client.chat.completions.create(**create_kwargs)
        except APIStatusError as exc:
            # Preserve the upstream status so 401/402/403/404 become
            # actionable, non-retryable messages instead of "please retry".
            raise _from_status_error(exc) from None
        except (OpenAIError, httpx.HTTPError):
            # Never include request content in the error: the exception may
            # reach logs or an API error body.
            raise LLMTransportError(
                "模型服务暂时不可用。",
                code="llm_unavailable",
                user_message="模型服务暂时不可用，请稍后重试。",
                retryable=True,
            ) from None

        content = response.choices[0].message.content
        if not content:
            raise LLMTransportError(
                "模型返回为空。",
                code="llm_empty_response",
                user_message="模型没有返回内容，请重试。",
                retryable=True,
            )
        return content


__all__ = [
    "LLMClient",
    "LLMRequest",
    "LLMTransportError",
    "OpenAICompatibleClient",
    "Stage",
]
