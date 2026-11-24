"""Detect and normalize the user's relationship context.

The detector only uses explicit relationship nouns. It never infers a romantic
relationship from pronouns or behaviour, and it returns ``None`` when the input
is ambiguous so the caller can ask the user.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

__all__ = [
    "NEEDS_RELATIONSHIP_MESSAGE",
    "RelationshipContext",
    "RelationshipInputType",
    "RelationshipType",
    "canonical_subject",
    "detect_relationship",
    "map_other_relationship",
    "resolve_relationship",
]

RelationshipType = Literal[
    "romantic",
    "family",
    "work",
    "friend",
    "stranger",
    "unknown",
]

RelationshipInputType = Literal[
    "romantic",
    "family",
    "work",
    "friend",
    "stranger",
    "unknown",
    "other",
]

NEEDS_RELATIONSHIP_MESSAGE = "请补充你和对方的关系，这样我才能更精准地匹配相似经历。"


@dataclass(frozen=True, slots=True)
class RelationshipContext:
    type: RelationshipType
    subject: str | None


_TERMS: tuple[tuple[str, RelationshipType], ...] = tuple(
    sorted(
        (
            ("前男友", "romantic"),
            ("前女友", "romantic"),
            ("男朋友", "romantic"),
            ("女朋友", "romantic"),
            ("暧昧对象", "romantic"),
            ("伴侣", "romantic"),
            ("配偶", "romantic"),
            ("老公", "romantic"),
            ("老婆", "romantic"),
            ("对象", "romantic"),
            ("父母", "family"),
            ("妈妈", "family"),
            ("爸爸", "family"),
            ("爸妈", "family"),
            ("家人", "family"),
            ("子女", "family"),
            ("孩子", "family"),
            ("婆婆", "family"),
            ("岳父", "family"),
            ("岳母", "family"),
            ("公公", "family"),
            ("亲戚", "family"),
            ("同事", "work"),
            ("领导", "work"),
            ("老板", "work"),
            ("上司", "work"),
            ("客户", "work"),
            ("朋友", "friend"),
            ("闺蜜", "friend"),
            ("兄弟", "friend"),
            ("同学", "friend"),
            ("房东", "stranger"),
            ("邻居", "stranger"),
            ("陌生人", "stranger"),
        ),
        key=lambda item: len(item[0]),
        reverse=True,
    )
)

_CANONICAL_SUBJECTS: dict[RelationshipType, str] = {
    "romantic": "伴侣",
    "family": "家人",
    "work": "同事",
    "friend": "朋友",
    "stranger": "陌生人",
}


def _matches(text: str) -> list[tuple[int, int, str, RelationshipType]]:
    found: list[tuple[int, int, str, RelationshipType]] = []
    occupied: list[tuple[int, int]] = []
    for term, relation_type in _TERMS:
        start = text.find(term)
        if start < 0:
            continue
        end = start + len(term)
        if any(start < taken_end and end > taken_start for taken_start, taken_end in occupied):
            continue
        occupied.append((start, end))
        found.append((start, -len(term), term, relation_type))
    return found


def _context_from_text(text: str) -> RelationshipContext | None:
    matches = _matches(text)
    if not matches:
        return None

    types = {match[3] for match in matches}
    if len(types) > 1:
        return None

    start, _, subject, relation_type = min(matches)
    del start
    return RelationshipContext(relation_type, subject)


def detect_relationship(
    facts: str,
    thoughts: str,
) -> RelationshipContext | None:
    """Use facts first; fall back to explicit relationship nouns in thoughts."""
    from_facts = _context_from_text(facts)
    if from_facts is not None:
        return from_facts
    return _context_from_text(thoughts)


def canonical_subject(relationship_type: RelationshipType) -> str | None:
    return _CANONICAL_SUBJECTS.get(relationship_type)


def map_other_relationship(label: str) -> RelationshipType:
    text = label.strip()
    if not text:
        return "unknown"
    for term, relation_type in _TERMS:
        if term in text:
            return relation_type
    return "unknown"


def resolve_relationship(
    *,
    facts: str,
    thoughts: str,
    relationship_type: RelationshipInputType | None,
    relationship_subject: str | None,
) -> RelationshipContext | None:
    """Resolve explicit input or detect it; ``None`` means ask the user."""
    subject = (relationship_subject or "").strip()
    if len(subject) > 20:
        subject = subject[:20]

    if relationship_type is None:
        return detect_relationship(facts, thoughts)

    if relationship_type == "unknown":
        return RelationshipContext("unknown", subject or None)

    if relationship_type == "other":
        if not subject:
            return None
        return RelationshipContext(map_other_relationship(subject), subject)

    return RelationshipContext(
        relationship_type,
        subject or canonical_subject(relationship_type),
    )
