"""Test double for the anchor index service (no CLI process)."""

from __future__ import annotations

from collections.abc import Sequence

from mirror_api.schemas import AnchorIndex, Fact, Perspective


class FakeAnchorIndexService:
    def __init__(
        self,
        keywords: Sequence[str] | None = None,
        indexes: Sequence[AnchorIndex] | None = None,
    ) -> None:
        self.keywords = list(keywords or [])
        self.indexes = list(indexes or [])
        self.calls: list[tuple[list[Fact], list[Perspective]]] = []

    def build(
        self,
        facts: Sequence[Fact],
        perspectives: Sequence[Perspective],
    ) -> tuple[list[str], list[AnchorIndex]]:
        self.calls.append((list(facts), list(perspectives)))
        return list(self.keywords), list(self.indexes)
