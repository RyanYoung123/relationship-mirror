"""Test double for the anchor index service (no CLI process)."""

from __future__ import annotations

from collections.abc import Sequence

from mirror_api.anchor_index import AnchorIndexResult
from mirror_api.relationship import RelationshipContext
from mirror_api.schemas import AnchorIndex, Fact, Perspective


class FakeAnchorIndexService:
    def __init__(
        self,
        keywords: Sequence[str] | None = None,
        indexes: Sequence[AnchorIndex] | None = None,
        used_keyword: str | None = None,
        status: str = "no_match",
        conflict: str | None = None,
    ) -> None:
        self.keywords = list(keywords or [])
        self.indexes = list(indexes or [])
        self.used_keyword = used_keyword
        self.status = status
        self.conflict = conflict
        self.calls: list[tuple[list[Fact], list[Perspective]]] = []

    def build(
        self,
        facts: Sequence[Fact],
        perspectives: Sequence[Perspective],
        *,
        relationship: RelationshipContext | None = None,
    ) -> AnchorIndexResult:
        self.calls.append((list(facts), list(perspectives)))
        used = self.used_keyword
        if used is None and self.keywords:
            used = self.keywords[0]
        status = self.status
        if self.indexes:
            status = "matched"
        elif relationship is not None and relationship.type == "unknown":
            status = "needs_relationship"
        return AnchorIndexResult(
            keywords=list(self.keywords),
            used_keyword=used,
            indexes=list(self.indexes),
            status=status,
            conflict=self.conflict,
        )
