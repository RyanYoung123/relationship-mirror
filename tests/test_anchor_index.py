"""Index sanitization and the anchor index service."""

import logging
from collections.abc import Sequence
from typing import Any

import pytest

from mirror_api.anchor_index import (
    AnchorCandidate,
    AnchorIndexService,
    parse_candidates,
    sanitize_results,
)
from mirror_api.cli_quota import DailyQuota
from mirror_api.relationship import RelationshipContext
from mirror_api.schemas import AnchorIndex, Fact, Perspective
from mirror_api.zhihu_cli import ZhihuCLIError

AUTHOR = "林一"
TITLE = "伴侣冷暴力怎么办"
URL = "https://www.zhihu.com/question/123/answer/456"


def item(**overrides: Any) -> dict[str, Any]:
    row: dict[str, Any] = {
        "author_name": AUTHOR,
        "question_title": TITLE,
        "answer_url": URL,
        "ContentType": "Answer",
        "ContentText": "不应出现",
        "Content": "不应出现的正文",
    }
    row.update(overrides)
    return row


def fact(text: str) -> Fact:
    return Fact(id="E-001", fact=text)


def perspective(scene_tags: list[str]) -> Perspective:
    return Perspective(
        id="P-001",
        text="对方可能只是需要一些空间",
        evidence_ids=["E-001"],
        confidence="medium",
        unsupported=False,
        scene_tags=scene_tags,
        boundary_notice="这是基于有限信息的推演，不是事实。",
    )


def test_keeps_only_three_index_fields():
    indexes = sanitize_results([item()])

    assert indexes == [AnchorIndex(author_name=AUTHOR, question_title=TITLE, answer_url=URL)]
    assert indexes[0].model_dump() == {
        "author_name": AUTHOR,
        "question_title": TITLE,
        "answer_url": URL,
    }


@pytest.mark.parametrize("envelope", ["items", "data", "results", "answers"])
def test_accepts_common_envelopes(envelope: str):
    assert sanitize_results([item()]) == sanitize_results({envelope: [item()]})


def test_accepts_nested_data_items():
    assert sanitize_results({"data": {"items": [item()]}}) == sanitize_results([item()])


def test_accepts_nested_author_and_title_variants():
    raw = [
        {
            "Author": {"Name": " 林一 "},
            "Title": "<b>伴侣冷暴力怎么办</b>",
            "Url": URL,
            "ContentType": "Answer",
        },
        {
            "author": {"name": "周舟"},
            "question": {"title": "如何沟通"},
            "url": URL + "?x=1",
            "ContentType": "Answer",
        },
    ]

    indexes = sanitize_results(raw)

    assert indexes[0].author_name == AUTHOR
    assert indexes[0].question_title == TITLE
    assert indexes[1].author_name == "周舟"
    assert indexes[1].question_title == "如何沟通"


def test_strips_html_entities_and_collapses_whitespace():
    raw = [
        item(
            author_name="<b>林一</b>",
            question_title="伴侣&nbsp;冷暴力\n怎么办",
        )
    ]

    index = sanitize_results(raw)[0]

    assert index.author_name == AUTHOR
    assert index.question_title == "伴侣 冷暴力 怎么办"


def test_parse_candidates_keeps_content_text_for_rerank():
    raw = {
        "Code": 0,
        "Data": {
            "Items": [
                {
                    "Title": "伴侣冷暴力怎么办",
                    "ContentText": "工作太忙，几天没回消息，但并不是不在乎。",
                    "Url": URL,
                    "AuthorName": "张三",
                    "ContentType": "Answer",
                },
                {
                    "Title": "相亲对象不回消息",
                    "ContentText": "对方觉得我太烦。",
                    "Url": URL + "/article",
                    "AuthorName": "李四",
                    "ContentType": "Article",
                },
            ]
        },
    }

    candidates = parse_candidates(raw)

    assert candidates == [
        AnchorCandidate(
            id=0,
            author_name="张三",
            question_title="伴侣冷暴力怎么办",
            content_text="工作太忙，几天没回消息，但并不是不在乎。",
            answer_url=URL,
            content_type="Answer",
        )
    ]


def test_parse_candidates_truncates_rerank_text():
    raw = {
        "Data": {
            "Items": [
                {
                    "Title": "题" * 300,
                    "ContentText": "文" * 600,
                    "Url": URL,
                    "AuthorName": "张三",
                    "ContentType": "Answer",
                }
            ]
        }
    }

    candidate = parse_candidates(raw)[0]

    assert len(candidate.question_title) == 200
    assert len(candidate.content_text) == 500


def test_sanitize_results_does_not_expose_content_text():
    indexes = sanitize_results([item()])

    assert indexes[0].model_dump() == {
        "author_name": AUTHOR,
        "question_title": TITLE,
        "answer_url": URL,
    }


def test_parses_real_cli_data_items_author_name():
    raw = {
        "Code": 0,
        "Data": {
            "Items": [
                {
                    "Title": "伴侣冷暴力怎么办",
                    "ContentText": "不应出现的摘要",
                    "Url": URL,
                    "AuthorName": "张三",
                    "ContentType": "Answer",
                }
            ]
        },
    }

    index = sanitize_results(raw)[0]

    assert index.author_name == "张三"
    assert index.question_title == TITLE
    assert index.answer_url == URL


def test_keeps_only_answer_content_type():
    raw = [
        item(ContentType="Answer", answer_url=URL + "/answer"),
        item(ContentType="Article", answer_url=URL + "/article"),
        item(ContentType="answer", answer_url=URL + "/lower"),
        {**item(answer_url=URL + "/missing"), "ContentType": None},
    ]

    indexes = sanitize_results(raw)

    assert {index.answer_url for index in indexes} == {
        URL + "/answer",
        URL + "/lower",
    }


def test_skips_missing_fields_and_non_zhihu_urls():
    raw = [
        item(answer_url="https://example.com/question/1/answer/2"),
        item(answer_url="javascript:alert(1)"),
        item(answer_url="https://zhihu.com.evil.com/question/1/answer/2"),
        item(author_name=""),
        item(question_title=""),
    ]

    assert sanitize_results(raw) == []


def test_caps_results_at_five_and_dedupes_urls():
    raw = [item(answer_url=f"{URL}?n={index}") for index in range(8)]
    raw.append(item())

    indexes = sanitize_results(raw)

    assert len(indexes) == 5
    assert len({index.answer_url for index in indexes}) == 5


def test_truncates_long_author_and_title():
    index = sanitize_results([item(author_name="a" * 100, question_title="题" * 300)])[0]

    assert len(index.author_name) == 64
    assert len(index.question_title) == 200


@pytest.mark.parametrize("raw", [None, "not json", 42, {"items": "nope"}, {"other": []}])
def test_unrecognized_shapes_return_empty(raw: Any):
    assert sanitize_results(raw) == []


class FakeCLI:
    def __init__(self, payload: Any = None, error: Exception | None = None) -> None:
        self.payload = [item()] if payload is None else payload
        self.error = error
        self.calls: list[tuple[str, int | None]] = []

    def search(self, keyword: str, count: int | None = None) -> Any:
        self.calls.append((keyword, count))
        if self.error is not None:
            raise self.error
        return self.payload


class AllowingQuota:
    def __init__(self, allowed: bool = True) -> None:
        self.allowed = allowed
        self.acquired = 0

    def try_acquire(self) -> bool:
        self.acquired += 1
        return self.allowed


class FakeReranker:
    def __init__(
        self,
        keep_ids: set[int] | None = None,
        error: Exception | None = None,
    ) -> None:
        self.keep_ids = keep_ids
        self.error = error
        self.calls: list[tuple[list[Fact], list[AnchorCandidate]]] = []

    def rerank(
        self,
        facts: Sequence[Fact],
        candidates: Sequence[AnchorCandidate],
        *,
        relationship_type: str | None = None,
        relationship_subject: str | None = None,
    ) -> list[AnchorCandidate]:
        self.calls.append((list(facts), list(candidates)))
        if self.error is not None:
            raise self.error
        keep = self.keep_ids
        if keep is None:
            return list(candidates)
        return [candidate for candidate in candidates if candidate.id in keep]


DEFAULT_RELATIONSHIP = RelationshipContext("romantic", None)


def service(
    cli: FakeCLI,
    quota: Any | None = None,
    reranker: FakeReranker | None = None,
) -> AnchorIndexService:
    return AnchorIndexService(
        cli=cli,
        quota=quota or AllowingQuota(),
        reranker=reranker,
    )


def test_service_returns_keywords_used_keyword_and_indexes():
    cli = FakeCLI()

    result = service(cli).build(
        [fact("对方没有回复")],
        [perspective(["冷暴力", "已读不回"])],
        relationship=DEFAULT_RELATIONSHIP,
    )

    assert result.keywords == ["不回消息", "冷暴力"]
    assert result.used_keyword == "不回消息"
    assert result.indexes[0].author_name == AUTHOR
    assert result.status == "matched"
    assert cli.calls == [("不回消息", 5)]


def test_service_skips_cli_without_keywords():
    cli = FakeCLI()

    result = service(cli).build(
        [], [perspective([])], relationship=DEFAULT_RELATIONSHIP
    )

    assert result.keywords == []
    assert result.used_keyword is None
    assert result.indexes == []
    assert result.status == "no_match"
    assert cli.calls == []


def test_service_skips_cli_when_quota_exhausted():
    cli = FakeCLI()
    quota = AllowingQuota(allowed=False)

    result = service(cli, quota).build(
        [], [perspective(["冷暴力"])], relationship=DEFAULT_RELATIONSHIP
    )

    assert result.keywords == ["冷暴力"]
    assert result.used_keyword is None
    assert result.indexes == []
    assert cli.calls == []
    assert quota.acquired == 1


def test_service_absorbs_cli_errors_without_leaking_content(caplog):
    cli = FakeCLI(error=ZhihuCLIError("冷暴力 SECRET Summary Content"))

    with caplog.at_level(logging.WARNING, logger="mirror_api.anchor_index"):
        result = service(cli).build(
            [], [perspective(["冷暴力"])], relationship=DEFAULT_RELATIONSHIP
        )

    assert result.keywords == ["冷暴力"]
    assert result.used_keyword == "冷暴力"
    assert result.indexes == []
    assert "冷暴力" not in caplog.text
    assert "SECRET" not in caplog.text
    assert "Summary" not in caplog.text
    assert "Content" not in caplog.text


def test_service_applies_reranker_and_hides_content_text():
    cli = FakeCLI(
        payload=[
            item(),
            item(answer_url=URL + "?second", author_name="李四"),
        ]
    )
    reranker = FakeReranker(keep_ids={0})

    result = service(cli, reranker=reranker).build(
        [fact("对象因为太忙而没回消息")],
        [],
        relationship=DEFAULT_RELATIONSHIP,
    )

    assert result.keywords == ["对象 不回消息"]
    assert result.used_keyword == "对象 不回消息"
    assert result.status == "matched"
    assert len(result.indexes) == 1
    assert result.indexes[0].author_name == AUTHOR
    assert set(result.indexes[0].model_dump()) == {
        "author_name",
        "question_title",
        "answer_url",
    }
    assert reranker.calls[0][1][0].content_text == "不应出现"


def test_service_reranker_can_drop_all_candidates():
    cli = FakeCLI()
    reranker = FakeReranker(keep_ids=set())

    result = service(cli, reranker=reranker).build(
        [fact("对象因为太忙而没回消息")],
        [],
        relationship=DEFAULT_RELATIONSHIP,
    )

    assert result.used_keyword == "对象 不回消息"
    assert result.indexes == []
    assert result.status == "no_match"


def test_service_unknown_relationship_skips_cli():
    cli = FakeCLI()

    result = service(cli).build(
        [fact("他一直没有回复")],
        [],
        relationship=RelationshipContext("unknown", None),
    )

    assert result.status == "needs_relationship"
    assert result.keywords == []
    assert result.used_keyword is None
    assert result.indexes == []
    assert cli.calls == []


def test_service_reranker_error_fails_closed_without_leaking(caplog):
    cli = FakeCLI()
    reranker = FakeReranker(error=RuntimeError("机密标题 机密摘要"))

    with caplog.at_level(logging.WARNING, logger="mirror_api.anchor_index"):
        result = service(cli, reranker=reranker).build(
            [fact("对象因为太忙而没回消息")],
            [],
            relationship=DEFAULT_RELATIONSHIP,
        )

    assert result.used_keyword == "对象 不回消息"
    assert result.indexes == []
    assert result.status == "no_match"
    assert "anchor rerank unavailable" in caplog.text
    assert "机密标题" not in caplog.text
    assert "机密摘要" not in caplog.text


def test_service_counts_failed_attempt_against_quota():
    quota = DailyQuota(limit=1)
    cli = FakeCLI(error=ZhihuCLIError("boom"))
    anchor_service = service(cli, quota)

    anchor_service.build(
        [], [perspective(["冷暴力"])], relationship=DEFAULT_RELATIONSHIP
    )
    anchor_service.build(
        [], [perspective(["冷暴力"])], relationship=DEFAULT_RELATIONSHIP
    )

    assert quota.used == 1
    assert len(cli.calls) == 1
