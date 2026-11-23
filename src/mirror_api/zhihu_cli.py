"""Run the official Zhihu CLI and return its raw JSON payload.

The application never talks to Zhihu over HTTP. This module is the only place
that starts the CLI, and it always uses an argv list with ``shell=False`` so a
keyword can never be interpreted as shell syntax.
"""

from __future__ import annotations

import json
import logging
import os
import subprocess
from collections.abc import Mapping
from typing import Any

__all__ = [
    "DEFAULT_EXECUTABLE",
    "MAX_COUNT",
    "MIN_COUNT",
    "ZhihuCLIClient",
    "ZhihuCLIError",
    "ZhihuCLITimeout",
]

DEFAULT_EXECUTABLE = "zhihu-cli"
SUBCOMMAND = ("search", "zhihu")
MIN_COUNT = 1
MAX_COUNT = 10
DEFAULT_COUNT = 5
DEFAULT_TIMEOUT_SECONDS = 3.0

logger = logging.getLogger(__name__)


class ZhihuCLIError(RuntimeError):
    """The CLI was missing, failed, or produced output we cannot parse."""


class ZhihuCLITimeout(ZhihuCLIError):
    """The CLI exceeded its execution timeout."""


def _normalize_count(value: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError("count must be an integer")
    if not MIN_COUNT <= value <= MAX_COUNT:
        raise ValueError(f"count must be between {MIN_COUNT} and {MAX_COUNT}")
    return value


def _resolve_executable(
    explicit: str | None,
    env: Mapping[str, str] | None,
) -> str:
    source = env if env is not None else os.environ
    raw = explicit if explicit is not None else source.get("ZHIHU_CLI_COMMAND", "")
    executable = (raw or "").strip().strip('"')

    if not executable:
        logger.warning("ZHIHU_CLI_COMMAND 未配置，回退到 %s", DEFAULT_EXECUTABLE)
        return DEFAULT_EXECUTABLE

    return executable


class ZhihuCLIClient:
    """Thin, injectable wrapper around ``<exe> search zhihu``."""

    def __init__(
        self,
        executable: str | None = None,
        *,
        timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
        count: int = DEFAULT_COUNT,
        env: Mapping[str, str] | None = None,
    ) -> None:
        self.executable = _resolve_executable(executable, env)
        self.timeout_seconds = timeout_seconds
        self.count = _normalize_count(count)

    def build_argv(self, keyword: str, count: int | None = None) -> list[str]:
        query = keyword.strip()
        if not query:
            raise ValueError("keyword must not be empty")

        result_count = _normalize_count(self.count if count is None else count)
        return [
            self.executable,
            *SUBCOMMAND,
            "--query",
            query,
            "--count",
            str(result_count),
        ]

    def search(self, keyword: str, count: int | None = None) -> Any:
        """Execute the CLI and return parsed JSON; never leak stdout/stderr."""
        argv = self.build_argv(keyword, count=count)

        try:
            completed = subprocess.run(
                argv,
                shell=False,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=self.timeout_seconds,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            logger.warning("zhihu cli timed out after %s seconds", self.timeout_seconds)
            raise ZhihuCLITimeout("zhihu cli timed out") from exc
        except OSError as exc:
            logger.warning("zhihu cli unavailable: %s", type(exc).__name__)
            raise ZhihuCLIError("zhihu cli unavailable") from exc

        if completed.returncode != 0:
            logger.warning("zhihu cli exited with code %s", completed.returncode)
            raise ZhihuCLIError(f"zhihu cli exited with code {completed.returncode}")

        try:
            return json.loads(completed.stdout)
        except (TypeError, json.JSONDecodeError) as exc:
            logger.warning("zhihu cli returned unparseable output")
            raise ZhihuCLIError("zhihu cli returned unparseable output") from exc
