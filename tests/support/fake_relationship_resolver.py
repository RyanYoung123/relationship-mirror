from __future__ import annotations

from mirror_api.relationship import RelationshipContext, RelationshipResolution


class FakeRelationshipResolver:
    def __init__(
        self,
        resolution: RelationshipResolution | None = None,
    ) -> None:
        self.resolution = resolution
        self.calls: list[tuple[str, str]] = []

    def resolve(self, facts: str, thoughts: str) -> RelationshipResolution | None:
        self.calls.append((facts, thoughts))
        return self.resolution


def resolution(
    relationship_type: str = "friend",
    subject: str = "好朋友",
    *,
    evidence: str = "我借给好朋友 5000 块钱",
    confidence: float = 0.9,
) -> RelationshipResolution:
    return RelationshipResolution(
        RelationshipContext(relationship_type, subject),  # type: ignore[arg-type]
        evidence=evidence,
        confidence=confidence,
    )
