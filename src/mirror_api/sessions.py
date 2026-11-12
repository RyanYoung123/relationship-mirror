"""In-process sessions: text fingerprints, similarity, TTL, and stop-loss.

The store never keeps raw user text. A session holds only character 3-gram
hashes, the last produced action, and a timestamp; everything disappears when
the process exits or the TTL elapses.
"""

from __future__ import annotations

import secrets
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime

STOP_LOSS_MESSAGE = (
    "我注意到，你围绕这件事分享了三次。作为一面镜子，我已经把能照出的东西都给你了。"
    "如果继续在这里分析，可能只是情绪的重复。现在，真正能改变这段关系的，"
    "是你把刚才那个问题问出口。"
)

__all__ = [
    "STOP_LOSS_MESSAGE",
    "SessionState",
    "SessionStore",
    "fingerprint",
    "jaccard",
    "new_session_id",
    "utcnow",
]


def utcnow() -> datetime:
    return datetime.now(UTC)


def new_session_id() -> str:
    return f"s_{secrets.token_urlsafe(16)}"


def fingerprint(text: str) -> frozenset[int]:
    """Return character 3-gram hashes for ``text`` without retaining the text."""
    normalized = text.strip().lower()
    if not normalized:
        return frozenset()
    if len(normalized) < 3:
        grams = [normalized]
    else:
        grams = [normalized[index : index + 3] for index in range(len(normalized) - 2)]
    return frozenset(hash(gram) for gram in grams)


def jaccard(left: frozenset[int], right: frozenset[int]) -> float:
    if not left or not right:
        return 0.0
    union = left | right
    if not union:
        return 0.0
    return len(left & right) / len(union)


@dataclass
class SessionState:
    fingerprints: list[frozenset[int]] = field(default_factory=list)
    last_action: str | None = None
    updated_at: datetime = field(default_factory=utcnow)


class SessionStore:
    def __init__(
        self,
        ttl_seconds: int = 1800,
        similarity_threshold: float = 0.82,
        clock: Callable[[], datetime] = utcnow,
    ) -> None:
        self._ttl_seconds = ttl_seconds
        self._threshold = similarity_threshold
        self._clock = clock
        self._sessions: dict[str, SessionState] = {}

    def _expired(self, state: SessionState) -> bool:
        age = (self._clock() - state.updated_at).total_seconds()
        return age >= self._ttl_seconds

    def get(self, session_id: str) -> SessionState | None:
        state = self._sessions.get(session_id)
        if state is None:
            return None
        if self._expired(state):
            del self._sessions[session_id]
            return None
        return state

    def get_or_create(self, session_id: str) -> SessionState:
        state = self.get(session_id)
        if state is not None:
            return state
        state = SessionState(updated_at=self._clock())
        self._sessions[session_id] = state
        return state

    def should_stop_loss(self, state: SessionState, text: str) -> bool:
        if len(state.fingerprints) < 2:
            return False
        current = fingerprint(text)
        if not current:
            return False
        return all(
            jaccard(previous, current) >= self._threshold
            for previous in state.fingerprints
        )

    def record_success(
        self, state: SessionState, *, text: str, action_text: str
    ) -> None:
        state.fingerprints.append(fingerprint(text))
        state.last_action = action_text
        state.updated_at = self._clock()

    def reset(self, session_id: str) -> None:
        self._sessions.pop(session_id, None)
