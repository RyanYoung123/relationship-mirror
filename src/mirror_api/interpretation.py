"""Normalize model perspectives and ground every claim in supplied evidence.

The analysis model returns free-form perspectives. Before they reach the
response contract this module enforces the MVP guarantees: at least two and at
most three perspectives, citations narrowed to facts that actually exist,
whitelisted scene tags only, and a fixed boundary notice on every perspective.
"""

from collections.abc import Sequence
from typing import Literal

from pydantic import BaseModel, ConfigDict

from mirror_api.schemas import Fact, Perspective

__all__ = [
    "BOUNDARY_NOTICE",
    "SCENE_TAGS",
    "InterpretationShapeError",
    "RawPerspective",
    "normalize_perspectives",
]

SCENE_TAGS: tuple[str, ...] = (
    "冷暴力",
    "已读不回",
    "长期忽视",
    "争吵后沉默",
    "边界不清",
    "反复猜疑",
)

BOUNDARY_NOTICE = "这是基于有限信息的推演，不是事实。"

MIN_PERSPECTIVES = 2
MAX_PERSPECTIVES = 3

PERSPECTIVE_ID_PREFIX = "P"


class InterpretationShapeError(ValueError):
    """Raised when the model returns too few perspectives to analyse."""


class RawPerspective(BaseModel):
    """Model-shaped perspective before evidence grounding.

    Options are defaulted so partial model output is normalized instead of
    rejected; unknown keys are ignored for the same reason.
    """

    model_config = ConfigDict(extra="ignore")

    text: str
    evidence_ids: list[str] = []
    confidence: Literal["high", "medium", "low"] = "medium"
    unsupported: bool = False
    scene_tags: list[str] = []


def _unique(values: Sequence[str]) -> list[str]:
    """De-duplicate while preserving first-occurrence order."""
    seen: set[str] = set()
    result: list[str] = []

    for value in values:
        if value in seen:
            continue
        seen.add(value)
        result.append(value)

    return result


def normalize_perspectives(
    raw: Sequence[RawPerspective],
    facts: Sequence[Fact],
) -> list[Perspective]:
    """Turn raw model perspectives into grounded ``Perspective`` objects.

    Raises :class:`InterpretationShapeError` when fewer than two perspectives
    are supplied so the caller can retry the model. Extra perspectives beyond
    three are dropped in input order.
    """
    if len(raw) < MIN_PERSPECTIVES:
        raise InterpretationShapeError(
            f"至少需要 {MIN_PERSPECTIVES} 个视角，实际收到 {len(raw)} 个。"
        )

    valid_fact_ids = {fact.id for fact in facts}
    perspectives: list[Perspective] = []

    for index, item in enumerate(raw[:MAX_PERSPECTIVES], start=1):
        evidence_ids = [eid for eid in _unique(item.evidence_ids) if eid in valid_fact_ids]
        scene_tags = [tag for tag in _unique(item.scene_tags) if tag in SCENE_TAGS]

        perspectives.append(
            Perspective(
                id=f"{PERSPECTIVE_ID_PREFIX}-{index:03d}",
                text=item.text,
                evidence_ids=evidence_ids,
                confidence=item.confidence,
                unsupported=item.unsupported or not evidence_ids,
                scene_tags=scene_tags,
                boundary_notice=BOUNDARY_NOTICE,
            )
        )

    return perspectives
