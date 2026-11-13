"""Tests for loading flat Zhihu sync data and legacy anchor files."""

from __future__ import annotations

import json
import logging
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from mirror_api.anchors import (
    AnchorRepository,
    LicenseBoundaryError,
    load_repository_with_fallback,
    to_card,
)
from mirror_api.config import Settings
from mirror_api.main import BUILTIN_ANCHOR_DATA_PATH, create_app

LEGACY_FIXTURE = Path(__file__).parent / "fixtures" / "anchors_licensed.json"
ZHIHU_FIXTURE = Path(__file__).parent / "fixtures" / "zhihu_anchor_library.json"


def write_rows(tmp_path, rows):
    path = tmp_path / "anchor_library.json"
    path.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    return path


def flat_row(**overrides):
    row = {
        "author_name": "林间有风",
        "post_url": "https://www.zhihu.com/question/1/answer/2",
        "content": "那段时间我每天盯着手机。",
    }
    row.update(overrides)
    return row


def test_flat_format_is_detected_and_maps_every_field(tmp_path):
    path = write_rows(
        tmp_path,
        [
            flat_row(
                is_consult_open=True,
                consult_url="https://www.zhihu.com/consult/demo",
                license_status="licensed",
                scene_tags=["冷暴力"],
                published_at="2024-01-01",
                upvotes=1284,
                reviewed_at="2024-02-02",
            )
        ],
    )

    entry = AnchorRepository.from_file(path).all_entries()[0]

    assert entry.id == "zhihu-1"
    assert entry.excerpt == "那段时间我每天盯着手机。"
    assert entry.author == "林间有风"
    assert entry.source_url == "https://www.zhihu.com/question/1/answer/2"
    assert entry.published_at == date(2024, 1, 1)
    assert entry.upvotes == 1284
    assert entry.license_status == "licensed"
    assert entry.scene_tags == ("冷暴力",)
    assert entry.consultation_open is True
    assert entry.is_consult_open is True
    assert entry.consult_url == "https://www.zhihu.com/consult/demo"
    assert entry.reviewed_at == date(2024, 2, 2)


def test_flat_defaults_for_missing_optional_fields(tmp_path):
    path = write_rows(tmp_path, [flat_row()])

    entry = AnchorRepository.from_file(path).all_entries()[0]

    assert entry.license_status == "pending"
    assert entry.scene_tags == ()
    assert entry.published_at == date.today()
    assert entry.upvotes == 0
    assert entry.reviewed_at == date.today()
    assert entry.consultation_open is False
    assert entry.is_consult_open is False
    assert entry.consult_url == ""


def test_flat_blank_dates_use_today(tmp_path):
    path = write_rows(
        tmp_path,
        [flat_row(published_at="", reviewed_at="")],
    )

    entry = AnchorRepository.from_file(path).all_entries()[0]

    assert entry.published_at == date.today()
    assert entry.reviewed_at == date.today()


def test_flat_pending_is_never_returned_by_match(tmp_path):
    path = write_rows(
        tmp_path,
        [
            flat_row(
                post_url="https://www.zhihu.com/question/1/answer/1",
                license_status="licensed",
                scene_tags=["冷暴力"],
            ),
            flat_row(
                post_url="https://www.zhihu.com/question/2/answer/1",
                license_status="pending",
                scene_tags=["冷暴力"],
            ),
        ],
    )
    repo = AnchorRepository.from_file(path)

    matched = repo.match(["冷暴力"])
    assert [entry.id for entry in matched] == ["zhihu-1"]
    with pytest.raises(LicenseBoundaryError):
        to_card(repo.all_entries()[1])


def test_flat_empty_scene_tags_are_allowed_but_match_nothing(tmp_path):
    path = write_rows(
        tmp_path, [flat_row(license_status="licensed", scene_tags=[])]
    )
    repo = AnchorRepository.from_file(path)

    assert repo.all_entries()[0].scene_tags == ()
    assert repo.match(["冷暴力"]) == []


def test_flat_unknown_scene_tag_is_rejected(tmp_path):
    path = write_rows(
        tmp_path, [flat_row(scene_tags=["读心术"])]
    )

    with pytest.raises(ValueError, match="读心术"):
        AnchorRepository.from_file(path)


@pytest.mark.parametrize("field", ["author_name", "post_url", "content"])
def test_flat_missing_required_field_is_rejected(tmp_path, field):
    row = flat_row()
    row.pop(field)
    path = write_rows(tmp_path, [row])

    with pytest.raises(ValueError, match="扁平记录无效"):
        AnchorRepository.from_file(path)


def test_flat_consult_fields_are_exposed_on_card(tmp_path):
    path = write_rows(
        tmp_path,
        [
            flat_row(
                license_status="licensed",
                scene_tags=["冷暴力"],
                is_consult_open=True,
                consult_url="https://www.zhihu.com/consult/demo",
            )
        ],
    )
    entry = AnchorRepository.from_file(path).all_entries()[0]

    card = to_card(entry)

    assert card.consultation_open is True
    assert card.is_consult_open is True
    assert card.consult_url == "https://www.zhihu.com/consult/demo"


def test_legacy_format_still_loads():
    repo = AnchorRepository.from_file(LEGACY_FIXTURE)

    assert len(repo.all_entries()) == 5
    assert repo.all_entries()[0].excerpt
    assert repo.all_entries()[0].license_status in {
        "licensed",
        "unlicensed",
        "pending",
    }


def test_zhihu_fixture_loads_three_entries():
    repo = AnchorRepository.from_file(ZHIHU_FIXTURE)
    entries = repo.all_entries()

    assert len(entries) == 3
    assert entries[0].license_status == "licensed"
    assert entries[0].is_consult_open is True
    assert entries[0].consult_url == "https://www.zhihu.com/people/linjian-youfeng"
    assert entries[0].scene_tags == ("冷暴力", "已读不回")

    assert entries[1].license_status == "licensed"
    assert entries[1].is_consult_open is False
    assert entries[1].consult_url == ""
    assert entries[1].scene_tags == ()

    assert entries[2].license_status == "pending"
    assert entries[2].scene_tags == ("冷暴力",)


def test_pending_fixture_entry_never_matches():
    repo = AnchorRepository.from_file(ZHIHU_FIXTURE)

    matched = repo.match(["冷暴力"])
    assert [entry.id for entry in matched] == ["zhihu-1"]

    pending = [
        entry for entry in repo.all_entries() if entry.license_status == "pending"
    ]
    assert len(pending) == 1
    with pytest.raises(LicenseBoundaryError):
        to_card(pending[0])


def test_loader_falls_back_to_builtin_on_corrupt_primary(tmp_path, caplog):
    primary = tmp_path / "anchor_library.json"
    primary.write_text("{not valid json", encoding="utf-8")

    with caplog.at_level(logging.ERROR, logger="mirror_api.anchors"):
        repo = load_repository_with_fallback(primary, LEGACY_FIXTURE)

    assert len(repo.all_entries()) == 5
    assert str(primary) in caplog.text


def test_loader_returns_empty_when_both_sources_fail(tmp_path, caplog):
    primary = tmp_path / "missing-primary.json"
    fallback = tmp_path / "missing-fallback.json"

    with caplog.at_level(logging.ERROR, logger="mirror_api.anchors"):
        repo = load_repository_with_fallback(primary, fallback)

    assert repo.all_entries() == []
    assert str(primary) in caplog.text
    assert str(fallback) in caplog.text


def test_create_app_falls_back_to_builtin(tmp_path, caplog):
    primary = tmp_path / "anchor_library.json"
    primary.write_text("{not valid json", encoding="utf-8")
    settings = Settings(anchor_data_path=primary, _env_file=None)

    with caplog.at_level(logging.ERROR, logger="mirror_api.anchors"):
        app = create_app(settings=settings)

    client = TestClient(app)
    assert client.get("/healthz").status_code == 200
    assert len(app.state.anchor_repo.all_entries()) == len(
        AnchorRepository.from_file(BUILTIN_ANCHOR_DATA_PATH).all_entries()
    )
    assert str(primary) in caplog.text


def test_create_app_starts_with_empty_repo_when_builtin_missing(
    tmp_path, monkeypatch, caplog
):
    monkeypatch.setattr(
        "mirror_api.main.BUILTIN_ANCHOR_DATA_PATH",
        tmp_path / "missing-builtin.json",
    )
    primary = tmp_path / "missing-primary.json"
    settings = Settings(anchor_data_path=primary, _env_file=None)

    with caplog.at_level(logging.ERROR, logger="mirror_api.anchors"):
        app = create_app(settings=settings)

    client = TestClient(app)
    assert client.get("/healthz").status_code == 200
    assert app.state.anchor_repo.all_entries() == []
