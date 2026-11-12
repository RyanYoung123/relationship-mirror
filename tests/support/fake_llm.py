"""Test double for the LLM client.

Every stage has an independent FIFO queue. Calls are recorded so tests can
assert call order and isolation; an empty queue fails loudly instead of
returning a fabricated response.
"""

from __future__ import annotations

import json
from collections import defaultdict, deque
from typing import Any

from mirror_api.llm import LLMRequest, Stage


class FakeLLMClient:
    def __init__(self) -> None:
        self.calls: list[LLMRequest] = []
        self._queues: dict[str, deque[dict[str, Any] | str]] = defaultdict(deque)

    def queue(self, stage: Stage, payload: dict[str, Any] | str) -> None:
        self._queues[stage].append(payload)

    def complete(self, request: LLMRequest) -> str:
        self.calls.append(request)
        queue = self._queues[request.stage]
        if not queue:
            raise AssertionError(f"no queued response for stage {request.stage!r}")
        payload = queue.popleft()
        if isinstance(payload, str):
            return payload
        return json.dumps(payload, ensure_ascii=False)
