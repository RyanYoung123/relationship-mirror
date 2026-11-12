"""Static lived-experience anchors with a hard license boundary.

Anchors point at real people's accounts of similar situations. The MVP never
retrieves or generates them at runtime: a fixed JSON file is loaded into an
:class:`AnchorRepository`, and only entries whose ``license_status`` is
``licensed`` may ever leave that repository. Unlicensed and pending entries
stay visible to reviewers but never reach an API response or a rendered card.
"""

import json
from collections.abc import Sequence
from datetime import date
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from mirror_api.interpretation import SCENE_TAGS
from mirror_api.schemas import AnchorCard, AnchorMatch, Perspective

__all__ = [
    "LICENSED",
    "AnchorEntry",
    "AnchorRepository",
    "LicenseBoundaryError",
    "match_anchors",
    "to_card",
]

LICENSED: Literal["licensed"] = "licensed"

LicenseStatus = Literal["licensed", "unlicensed", "pending"]


class AnchorEntry(BaseModel):
    """One curated anchor as stored on disk, including review metadata."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str = Field(min_length=1)
    excerpt: str = Field(min_length=1)
    author: str = Field(min_length=1)
    source_url: str = Field(min_length=1)
    published_at: date
    upvotes: int = Field(ge=0)
    license_status: LicenseStatus
    scene_tags: tuple[str, ...]
    consultation_open: bool
    reviewed_at: date

    @field_validator("scene_tags")
    @classmethod
    def _validate_scene_tags(cls, tags: tuple[str, ...]) -> tuple[str, ...]:
        if not tags:
            raise ValueError("锚点场景标签不能为空。")

        unknown = [tag for tag in tags if tag not in SCENE_TAGS]
        if unknown:
            raise ValueError(
                f"未知场景标签：{'、'.join(unknown)}；"
                f"允许值：{'、'.join(SCENE_TAGS)}。"
            )

        return tags


class LicenseBoundaryError(ValueError):
    """Raised when an entry without a license is about to be rendered."""


class AnchorRepository:
    """Immutable view over the static anchor dataset."""

    def __init__(self, entries: Sequence[AnchorEntry]) -> None:
        self._entries: tuple[AnchorEntry, ...] = tuple(entries)

    @classmethod
    def from_file(cls, path: Path) -> "AnchorRepository":
        data_path = Path(path)
        try:
            raw = json.loads(data_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ValueError(
                f"锚点数据文件不是合法 JSON：{data_path}（{exc}）"
            ) from exc
        if not isinstance(raw, list):
            raise TypeError(f"锚点数据文件必须是 JSON 数组：{data_path}")

        entries: list[AnchorEntry] = []
        for index, item in enumerate(raw):
            try:
                entries.append(AnchorEntry.model_validate(item))
            except ValidationError as exc:
                raise ValueError(
                    f"锚点数据文件 {data_path} 第 {index + 1} 条记录无效：{exc}"
                ) from exc

        first_seen: dict[str, int] = {}
        for index, entry in enumerate(entries):
            if entry.id in first_seen:
                raise ValueError(
                    f"锚点数据文件 {data_path} 第 {index + 1} 条记录与第 "
                    f"{first_seen[entry.id] + 1} 条重复 id：{entry.id}"
                )
            first_seen[entry.id] = index

        return cls(entries)

    @classmethod
    def from_entries(cls, entries: Sequence[AnchorEntry]) -> "AnchorRepository":
        return cls(entries)

    def all_entries(self) -> list[AnchorEntry]:
        """Return a copy for review/debug tooling only.

        Never serialize this to an API response: entries may be ``pending`` or
        ``unlicensed``. Render through :meth:`match` + :func:`to_card` instead.
        """
        return list(self._entries)

    def match(self, scene_tags: Sequence[str], limit: int = 1) -> list[AnchorEntry]:
        """Return licensed anchors sharing a tag, most upvoted first.

        Equal vote counts are ordered by anchor id so results are stable.
        """
        wanted = set(scene_tags)
        if not wanted or limit <= 0:
            return []

        candidates = [
            entry
            for entry in self._entries
            if entry.license_status == LICENSED and wanted.intersection(entry.scene_tags)
        ]
        candidates.sort(key=lambda entry: (-entry.upvotes, entry.id))
        return candidates[:limit]


def to_card(entry: AnchorEntry) -> AnchorCard:
    """Convert a stored entry into the public response contract."""
    if entry.license_status != LICENSED:
        raise LicenseBoundaryError(
            f"锚点 {entry.id} 未取得授权，不得离开仓库边界。"
        )

    return AnchorCard(
        id=entry.id,
        excerpt=entry.excerpt,
        author=entry.author,
        source_url=entry.source_url,
        published_at=entry.published_at,
        upvotes=entry.upvotes,
        license_status=entry.license_status,
        scene_tags=list(entry.scene_tags),
        consultation_open=entry.consultation_open,
    )


def match_anchors(
    perspectives: Sequence[Perspective],
    repo: AnchorRepository,
) -> list[AnchorMatch]:
    """Attach at most one licensed anchor to each perspective."""
    matches: list[AnchorMatch] = []

    for perspective in perspectives:
        found = repo.match(perspective.scene_tags, limit=1)
        if not found:
            continue
        matches.append(
            AnchorMatch(perspective_id=perspective.id, anchor=to_card(found[0]))
        )

    return matches
