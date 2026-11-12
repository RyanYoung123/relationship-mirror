"""Normalize the model's suggested action and keep advice on the user's side.

Two guarantees are enforced here. First, a follow-up that asks how to change,
test or manipulate the other person is never answered with a technique; it is
replaced by a fixed redirect back to what the user controls. Second, the model's
action text may not pull the user back into the product, and every citation must
point at a fact that actually exists.
"""

import re
from collections.abc import Sequence
from typing import Literal, cast

from pydantic import BaseModel, ConfigDict

from mirror_api.schemas import ActionUnit, Fact

__all__ = [
    "ALLOWED_ACTION_TYPES",
    "BOUNDARY_REDIRECT",
    "CHANGE_OTHER_PATTERN",
    "FALLBACK_ACTION",
    "FORBIDDEN_PHRASES",
    "ForbiddenActionError",
    "RawAction",
    "has_forbidden_phrase",
    "is_change_other_request",
    "normalize_action",
]

ActionType = Literal["question", "behavior"]

FORBIDDEN_PHRASES: tuple[str, ...] = (
    "回来告诉我",
    "继续分析",
    "和我聊",
    "找我聊",
    "AI",
    "人工智能",
)

BOUNDARY_REDIRECT = "这个问题指向的是对方的改变，不是你能控制的行动。你愿意看看自己这边可以做什么吗？"

FALLBACK_ACTION = ActionUnit(
    type="behavior",
    text="如果你愿意，可以把你观察到的那件事直接告诉对方，并问问对方当时是怎么想的。",
)

CHANGE_OTHER_PATTERN = re.compile("让他|让她|怎么让|逼他|逼她|测试他|测试她|操控|冷处理")

ALLOWED_ACTION_TYPES: tuple[ActionType, ...] = ("question", "behavior")


class ForbiddenActionError(ValueError):
    """Raised when action text would pull the user back into the product."""


class RawAction(BaseModel):
    """Model-shaped action before normalization.

    ``evidence_ids`` is defaulted so partial model output is normalized rather
    than rejected; unknown keys are ignored for the same reason.
    """

    model_config = ConfigDict(extra="ignore")

    type: str
    text: str
    evidence_ids: list[str] = []


def has_forbidden_phrase(text: str) -> bool:
    """Return True when ``text`` contains any reviewed product-directed phrase."""
    return any(phrase in text for phrase in FORBIDDEN_PHRASES)


def is_change_other_request(followup: str | None) -> bool:
    """Return True when the follow-up aims at changing or testing the other person."""
    if not followup:
        return False

    return CHANGE_OTHER_PATTERN.search(followup) is not None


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


def normalize_action(
    raw: RawAction,
    facts: Sequence[Fact],
    followup: str | None,
) -> ActionUnit:
    """Turn a raw model action into a bounded ``ActionUnit``.

    A change-the-other request wins over everything else: the model text is
    discarded and the fixed redirect is returned without evidence. Otherwise the
    action type must be supported, product-directed text is rejected as
    :class:`ForbiddenActionError`, and evidence IDs are narrowed to real facts.
    """
    if is_change_other_request(followup):
        return ActionUnit(type="boundary_redirect", text=BOUNDARY_REDIRECT)

    if raw.type not in ALLOWED_ACTION_TYPES:
        raise ValueError(f"不支持的行动类型：{raw.type!r}。")

    if has_forbidden_phrase(raw.text):
        raise ForbiddenActionError("行动文本不得把用户引回产品，请给出用户自己能做的行动。")

    valid_fact_ids = {fact.id for fact in facts}
    evidence_ids = [eid for eid in _unique(raw.evidence_ids) if eid in valid_fact_ids]

    return ActionUnit(
        type=cast(ActionType, raw.type),
        text=raw.text,
        evidence_ids=evidence_ids,
    )
