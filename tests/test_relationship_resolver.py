from __future__ import annotations

import logging

from mirror_api.llm import LLMRequest
from mirror_api.relationship import (
    RelationshipContext,
    RelationshipResolution,
    resolve_relationship,
)
from mirror_api.relationship_resolver import LLMRelationshipResolver
from tests.support.fake_llm import FakeLLMClient
from tests.support.fake_relationship_resolver import (
    FakeRelationshipResolver,
    resolution,
)


def test_high_confidence_relationship_does_not_call_resolver():
    resolver = FakeRelationshipResolver(resolution())

    context = resolve_relationship(
        facts="我借给好朋友 5000 块钱",
        thoughts="",
        relationship_type=None,
        relationship_subject=None,
        resolver=resolver,
    )

    assert context == RelationshipContext("friend", "好朋友")
    assert resolver.calls == []


def test_low_confidence_relationship_calls_resolver_once():
    resolver = FakeRelationshipResolver(
        resolution(evidence="我借给好朋友 5000 块钱", confidence=0.92)
    )

    context = resolve_relationship(
        facts="他一直没有回复",
        thoughts="",
        relationship_type=None,
        relationship_subject=None,
        resolver=resolver,
    )

    assert context == RelationshipContext("friend", "好朋友")
    assert len(resolver.calls) == 1


def test_resolver_without_answer_falls_back_to_user_choice():
    resolver = FakeRelationshipResolver(None)

    context = resolve_relationship(
        facts="他一直没有回复",
        thoughts="",
        relationship_type=None,
        relationship_subject=None,
        resolver=resolver,
    )

    assert context is None
    assert len(resolver.calls) == 1


def test_llm_resolver_returns_grounded_resolution():
    fake_llm = FakeLLMClient()
    fake_llm.queue(
        "relationship",
        {
            "relationship_type": "friend",
            "relationship_subject": "好朋友",
            "evidence": "我半年前借给好朋友 5000 块钱",
            "confidence": 0.9,
        },
    )
    resolver = LLMRelationshipResolver(fake_llm, min_confidence=0.7)

    result = resolver.resolve("我半年前借给好朋友 5000 块钱", "")

    assert result == RelationshipResolution(
        RelationshipContext("friend", "好朋友"),
        evidence="我半年前借给好朋友 5000 块钱",
        confidence=0.9,
    )
    assert len(fake_llm.calls) == 1
    assert fake_llm.calls[0].stage == "relationship"


def test_llm_resolver_rejects_ungrounded_evidence():
    fake_llm = FakeLLMClient()
    fake_llm.queue(
        "relationship",
        {
            "relationship_type": "friend",
            "relationship_subject": "好朋友",
            "evidence": "不存在于原文的证据",
            "confidence": 0.9,
        },
    )
    resolver = LLMRelationshipResolver(fake_llm)

    assert resolver.resolve("我借给好朋友 5000 块钱", "") is None


def test_llm_resolver_rejects_low_confidence():
    fake_llm = FakeLLMClient()
    fake_llm.queue(
        "relationship",
        {
            "relationship_type": "friend",
            "relationship_subject": "好朋友",
            "evidence": "我借给好朋友 5000 块钱",
            "confidence": 0.4,
        },
    )
    resolver = LLMRelationshipResolver(fake_llm, min_confidence=0.7)

    assert resolver.resolve("我借给好朋友 5000 块钱", "") is None


def test_llm_resolver_rejects_invalid_json():
    fake_llm = FakeLLMClient()
    fake_llm.queue("relationship", "not json")
    resolver = LLMRelationshipResolver(fake_llm)

    assert resolver.resolve("我借给好朋友 5000 块钱", "") is None


def test_resolver_exception_falls_back_without_leaking(caplog):
    class ExplodingResolver:
        def resolve(self, facts: str, thoughts: str) -> RelationshipResolution | None:
            raise RuntimeError("SECRET resolver failure")

    with caplog.at_level(logging.WARNING, logger="mirror_api.relationship"):
        context = resolve_relationship(
            facts="他一直没有回复",
            thoughts="",
            relationship_type=None,
            relationship_subject=None,
            resolver=ExplodingResolver(),
        )

    assert context is None
    assert "SECRET" not in caplog.text
    assert "他一直没有回复" not in caplog.text


def test_llm_resolver_timeout_does_not_leak_input(caplog):
    class TimeoutLLM:
        def complete(self, request: LLMRequest) -> str:
            raise TimeoutError("SECRET facts and thoughts")

    resolver = LLMRelationshipResolver(TimeoutLLM())

    with caplog.at_level(logging.WARNING, logger="mirror_api.relationship_resolver"):
        result = resolver.resolve("机密事实", "机密想法")

    assert result is None
    assert "机密事实" not in caplog.text
    assert "机密想法" not in caplog.text
    assert "SECRET" not in caplog.text
