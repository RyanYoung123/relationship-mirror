"""Semantic reranking: surface mismatch vs core match and safe failures."""

import logging

from mirror_api.anchor_index import AnchorCandidate
from mirror_api.anchor_rerank import LLMAnchorReranker
from mirror_api.llm import LLMTransportError
from mirror_api.schemas import Fact
from tests.support.fake_llm import FakeLLMClient


def candidate(
    candidate_id: int = 0,
    *,
    title: str = "伴侣忙碌没回消息",
    content: str = "工作太忙，几天没回消息。",
) -> AnchorCandidate:
    return AnchorCandidate(
        id=candidate_id,
        author_name="张三",
        question_title=title,
        content_text=content,
        answer_url=f"https://www.zhihu.com/answer/{candidate_id}",
        content_type="Answer",
    )


def user_context() -> list[Fact]:
    return [Fact(id="E-001", fact="对象因为太忙而没回消息")]


def response(
    *,
    user_relationship: str = "romantic",
    user_conflict: str = "busy_neglect",
    decisions: list[dict[str, object]] | None = None,
) -> dict[str, object]:
    return {
        "user": {
            "relationship": user_relationship,
            "conflict": user_conflict,
        },
        "decisions": decisions or [],
    }


def decision(
    candidate_id: int = 0,
    *,
    relationship: str = "romantic",
    conflict: str = "busy_neglect",
    keep: bool = True,
) -> dict[str, object]:
    return {
        "id": candidate_id,
        "relationship": relationship,
        "conflict": conflict,
        "keep": keep,
    }


def rerank_with(payload: dict[str, object]) -> list[AnchorCandidate]:
    fake = FakeLLMClient()
    fake.queue("anchor_rerank", payload)
    return LLMAnchorReranker(fake).rerank(user_context(), [candidate()])


def test_surface_mismatch_is_dropped():
    result = rerank_with(
        response(
            decisions=[
                decision(relationship="stranger", conflict="disinterest", keep=False)
            ]
        )
    )

    assert result == []


def test_core_match_is_kept():
    item = candidate()
    fake = FakeLLMClient()
    fake.queue(
        "anchor_rerank",
        response(decisions=[decision()]),
    )

    result = LLMAnchorReranker(fake).rerank(user_context(), [item])

    assert result == [item]
    assert fake.calls[0].stage == "anchor_rerank"
    assert fake.calls[0].timeout_seconds == 5.0


def test_workplace_match_is_kept():
    item = candidate(title="同事抢了我的项目功劳")
    fake = FakeLLMClient()
    fake.queue(
        "anchor_rerank",
        response(
            user_relationship="work",
            user_conflict="boundary",
            decisions=[
                decision(relationship="work", conflict="boundary", keep=True)
            ],
        ),
    )

    result = LLMAnchorReranker(fake).rerank(
        [Fact(id="E-001", fact="同事抢了我的项目功劳")], [item]
    )

    assert result == [item]


def test_relationship_mismatch_is_dropped_even_if_model_says_keep():
    result = rerank_with(
        response(
            decisions=[
                decision(relationship="family", conflict="busy_neglect", keep=True)
            ]
        )
    )

    assert result == []


def test_unknown_labels_are_dropped():
    result = rerank_with(
        response(
            decisions=[
                decision(relationship="unknown", conflict="busy_neglect", keep=True)
            ]
        )
    )

    assert result == []


def test_explicit_relationship_overrides_model_user_label():
    item = candidate()
    fake = FakeLLMClient()
    fake.queue(
        "anchor_rerank",
        response(
            user_relationship="unknown",
            decisions=[decision(relationship="romantic", keep=True)],
        ),
    )

    result = LLMAnchorReranker(fake).rerank(
        user_context(),
        [item],
        relationship_type="romantic",
        relationship_subject="男朋友",
    )

    assert result == [item]
    assert '"user_relationship": "romantic"' in fake.calls[0].user


def test_unknown_relationship_skips_rerank_llm():
    fake = FakeLLMClient()

    result = LLMAnchorReranker(fake).rerank(
        user_context(),
        [candidate()],
        relationship_type="unknown",
    )

    assert result == []
    assert fake.calls == []


def test_malformed_response_returns_empty():
    assert rerank_with({"not": "a valid rerank response"}) == []


def test_transport_error_returns_empty():
    class FailingLLM:
        def complete(self, request):
            raise LLMTransportError("timeout")

    result = LLMAnchorReranker(FailingLLM()).rerank(user_context(), [candidate()])

    assert result == []


def test_log_records_duration_and_counts(caplog):
    fake = FakeLLMClient()
    fake.queue("anchor_rerank", response(decisions=[decision()]))

    with caplog.at_level(logging.INFO, logger="mirror_api.anchor_rerank"):
        result = LLMAnchorReranker(fake).rerank(user_context(), [candidate()])

    assert result
    assert "duration_ms=" in caplog.text
    assert "candidates=1" in caplog.text
    assert "kept=1" in caplog.text


def test_logs_do_not_leak_candidate_content(caplog):
    fake = FakeLLMClient()
    fake.queue("anchor_rerank", '{"broken": "机密标题 机密摘要"}')
    item = candidate(title="机密标题", content="机密摘要")

    with caplog.at_level(logging.WARNING, logger="mirror_api.anchor_rerank"):
        result = LLMAnchorReranker(fake).rerank(user_context(), [item])

    assert result == []
    assert "机密标题" not in caplog.text
    assert "机密摘要" not in caplog.text
    assert "anchor_rerank" in caplog.text


def test_explicit_conflict_overrides_model_user_label():
    item = candidate(title="同事抢了我的项目功劳")
    fake = FakeLLMClient()
    fake.queue(
        "anchor_rerank",
        response(
            user_relationship="work",
            user_conflict="boundary",
            decisions=[
                decision(relationship="work", conflict="work_credit", keep=True)
            ],
        ),
    )

    result = LLMAnchorReranker(fake).rerank(
        [Fact(id="E-001", fact="同事抢了我的项目功劳")],
        [item],
        relationship_type="work",
        conflict="work_credit",
    )

    assert result == [item]
    assert '"user_conflict": "work_credit"' in fake.calls[0].user


def test_debt_conflict_matches_debt_candidate():
    item = candidate(title="朋友借钱不还怎么办", content="借给朋友的钱一直没还。")
    fake = FakeLLMClient()
    fake.queue(
        "anchor_rerank",
        response(
            user_relationship="friend",
            user_conflict="debt",
            decisions=[
                decision(relationship="friend", conflict="debt", keep=True)
            ],
        ),
    )

    result = LLMAnchorReranker(fake).rerank(
        [Fact(id="E-001", fact="朋友借了我的钱一直没还")],
        [item],
        relationship_type="friend",
        conflict="debt",
    )

    assert result == [item]


def test_explicit_conflict_mismatch_is_dropped():
    item = candidate()
    fake = FakeLLMClient()
    fake.queue(
        "anchor_rerank",
        response(
            user_conflict="busy_neglect",
            decisions=[
                decision(
                    relationship="romantic",
                    conflict="busy_neglect",
                    keep=True,
                )
            ],
        ),
    )

    result = LLMAnchorReranker(fake).rerank(
        user_context(),
        [item],
        relationship_type="romantic",
        conflict="debt",
    )

    assert result == []
