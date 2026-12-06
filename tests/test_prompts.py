"""Contract tests for the three isolated stage prompts and the fake client."""

import json
from dataclasses import FrozenInstanceError

import pytest

from mirror_api.anchor_index import AnchorCandidate
from mirror_api.llm import LLMRequest
from mirror_api.prompts import (
    build_action_request,
    build_anchor_rerank_request,
    build_conflict_domain_request,
    build_fact_request,
    build_interpretation_request,
)
from mirror_api.schemas import Fact, Perspective
from tests.support.fake_llm import FakeLLMClient


def perspective(pid: str, evidence_ids: list[str]) -> Perspective:
    return Perspective(
        id=pid,
        text="对方可能只是忙于其他事情",
        evidence_ids=evidence_ids,
        confidence="medium",
        unsupported=False,
        scene_tags=["冷暴力"],
        boundary_notice="这是基于有限信息的推演，不是事实。",
    )


def test_fact_request_contains_only_facts_text():
    req = build_fact_request("我发了三条消息")
    assert req.stage == "fact"
    assert "我发了三条消息" in req.user
    assert req.system


def test_fact_request_does_not_contain_thoughts():
    req = build_fact_request("我发了三条消息")
    assert "我觉得他不在乎我" not in req.user
    assert "E-001" not in req.user


def test_correction_adds_an_instruction():
    plain = build_fact_request("我发了三条消息")
    corrected = build_fact_request("我发了三条消息", correction=True)
    assert corrected.user.startswith(plain.user)
    assert corrected.user != plain.user
    assert corrected.system == plain.system


def test_interpretation_request_contains_facts_and_thoughts():
    req = build_interpretation_request(
        [Fact(id="E-001", fact="对方未回复")], "我觉得他不在乎我"
    )
    assert req.stage == "interpretation"
    assert "E-001" in req.user
    assert "我觉得他不在乎我" in req.user


def test_action_request_contains_perspectives_and_followup():
    facts = [Fact(id="E-001", fact="对方未回复")]
    perspectives = [perspective("P-001", ["E-001"])]
    req = build_action_request(facts, perspectives, "我该怎么让他更在乎我")
    assert req.stage == "action"
    assert "P-001" in req.user
    assert "我该怎么让他更在乎我" in req.user


def test_action_request_without_followup_is_still_valid():
    req = build_action_request(
        [Fact(id="E-001", fact="对方未回复")], [perspective("P-001", ["E-001"])], None
    )
    assert req.stage == "action"
    assert json.loads(req.user)["followup"] is None


def test_requests_do_not_share_history():
    fact = build_fact_request("事实甲")
    interpretation = build_interpretation_request(
        [Fact(id="E-001", fact="事实甲")], "想法乙"
    )
    action = build_action_request(
        [Fact(id="E-001", fact="事实甲")], [perspective("P-001", ["E-001"])], None
    )
    assert len({fact.system, interpretation.system, action.system}) == 3
    assert "想法乙" not in fact.user
    assert "想法乙" not in action.user


def test_user_payload_is_json():
    req = build_interpretation_request(
        [Fact(id="E-001", fact="对方未回复")], "我很难受"
    )
    assert json.loads(req.user)["thoughts"] == "我很难受"


def test_anchor_rerank_request_contains_facts_and_candidates_without_thoughts():
    candidates = [
        AnchorCandidate(
            id=0,
            author_name="张三",
            question_title="伴侣忙碌没回消息",
            content_text="工作太忙，几天没回消息。",
            answer_url="https://www.zhihu.com/answer/1",
            content_type="Answer",
        )
    ]

    req = build_anchor_rerank_request(
        [Fact(id="E-001", fact="对象因为太忙而没回消息")],
        candidates,
        timeout_seconds=5.0,
    )
    payload = json.loads(req.user)

    assert req.stage == "anchor_rerank"
    assert req.timeout_seconds == 5.0
    assert payload["facts"] == [
        {"id": "E-001", "fact": "对象因为太忙而没回消息"}
    ]
    assert payload["candidates"] == [
        {
            "id": 0,
            "title": "伴侣忙碌没回消息",
            "content_text": "工作太忙，几天没回消息。",
        }
    ]
    assert "thoughts" not in req.user
    assert "answer_url" not in req.user


def test_conflict_domain_request_contains_only_cleaned_sources():
    req = build_conflict_domain_request(
        [Fact(id="E-001", fact="我半年前借给好朋友 5000 块钱")],
        [perspective("P-001", ["E-001"])],
        timeout_seconds=2.0,
    )
    payload = json.loads(req.user)

    assert req.stage == "conflict_domain"
    assert req.timeout_seconds == 2.0
    assert payload["facts"] == [
        {"id": "E-001", "fact": "我半年前借给好朋友 5000 块钱"}
    ]
    assert payload["perspectives"] == [
        {
            "id": "P-001",
            "text": "对方可能只是忙于其他事情",
            "scene_tags": ["冷暴力"],
        }
    ]
    assert "thoughts" not in req.user
    assert "answer_url" not in req.user



def test_llm_request_is_frozen():
    req = LLMRequest(stage="fact", system="s", user="u")
    with pytest.raises(FrozenInstanceError):
        req.user = "changed"  # type: ignore[misc]


def test_fake_llm_records_and_returns_queued_payload():
    fake = FakeLLMClient()
    fake.queue("fact", {"facts": [{"fact": "对方未回复"}]})
    result = fake.complete(build_fact_request("x"))
    assert '"facts"' in result
    assert len(fake.calls) == 1
    assert fake.calls[0].stage == "fact"


def test_fake_llm_queues_are_per_stage():
    fake = FakeLLMClient()
    fake.queue("fact", {"facts": []})
    fake.queue("interpretation", {"perspectives": []})
    assert '"facts"' in fake.complete(build_fact_request("x"))
    assert '"perspectives"' in fake.complete(
        build_interpretation_request([], "")
    )


def test_fake_llm_returns_string_payload_verbatim():
    fake = FakeLLMClient()
    fake.queue("fact", "not json")
    assert fake.complete(build_fact_request("x")) == "not json"


def test_fake_llm_empty_queue_raises():
    fake = FakeLLMClient()
    with pytest.raises(AssertionError):
        fake.complete(build_fact_request("x"))
