"""Structured conflict-domain resolution and deterministic query templates."""

import logging

from mirror_api.conflict_domain import (
    ConflictResolution,
    LLMConflictDomainResolver,
    conflict_from_keywords,
    query_for_conflict,
)
from mirror_api.llm import LLMTransportError
from mirror_api.schemas import Fact, Perspective
from tests.support.fake_llm import FakeLLMClient


def fact(text: str, fact_id: str = "E-001") -> Fact:
    return Fact(id=fact_id, fact=text)


def perspective(
    text: str = "对方可能只是需要一些空间",
    scene_tags: list[str] | None = None,
) -> Perspective:
    return Perspective(
        id="P-001",
        text=text,
        evidence_ids=["E-001"],
        confidence="medium",
        unsupported=False,
        scene_tags=scene_tags or [],
        boundary_notice="这是基于有限信息的推演，不是事实。",
    )


def resolver_payload(
    *,
    domain: str = "debt",
    evidence: str = "借给好朋友 5000 块钱",
    confidence: float = 0.85,
) -> dict[str, object]:
    return {
        "conflict_domain": domain,
        "evidence": evidence,
        "confidence": confidence,
    }


def resolve_with(
    payload: dict[str, object] | str,
    *,
    min_confidence: float = 0.7,
    facts: list[Fact] | None = None,
    perspectives: list[Perspective] | None = None,
) -> tuple[ConflictResolution | None, FakeLLMClient]:
    fake = FakeLLMClient()
    fake.queue("conflict_domain", payload)
    resolver = LLMConflictDomainResolver(
        fake,
        timeout_seconds=2.5,
        min_confidence=min_confidence,
    )
    resolution = resolver.resolve(
        facts if facts is not None else [fact("我半年前借给好朋友 5000 块钱，到现在还没还")],
        perspectives if perspectives is not None else [],
    )
    return resolution, fake


def test_query_templates_use_fixed_behaviors():
    expected = {
        "debt": "同事 借钱不还",
        "work_credit": "同事 抢功",
        "no_reply": "同事 不回消息",
        "belittle": "同事 贬低",
        "control": "同事 控制",
        "boundary": "同事 排挤",
        "jealousy": "同事 猜疑",
        "betrayal": "同事 出轨",
        "avoidance": "同事 冷战",
        "misunderstanding": "同事 误会",
    }

    for domain, query in expected.items():
        assert query_for_conflict(domain, "同事") == query


def test_query_template_refuses_other_domain():
    assert query_for_conflict("other", "同事") is None


def test_query_template_normalizes_subject_aliases():
    assert query_for_conflict("debt", "好朋友") == "朋友 借钱不还"
    assert query_for_conflict("work_credit", "老员工") == "同事 抢功"


def test_query_template_without_subject_returns_behavior_only():
    assert query_for_conflict("no_reply", None) == "不回消息"


def test_conflict_from_deterministic_keywords():
    assert conflict_from_keywords(["朋友 借钱不还"]) == "debt"
    assert conflict_from_keywords(["同事 抢功"]) == "work_credit"
    assert conflict_from_keywords(["同事 抢功", "朋友 借钱不还"]) == "debt"
    assert conflict_from_keywords(["伴侣 不回消息"]) is None
    assert conflict_from_keywords([]) is None


def test_accepts_valid_structured_resolution():
    resolution, fake = resolve_with(resolver_payload())

    assert resolution == ConflictResolution(
        domain="debt",
        evidence="借给好朋友 5000 块钱",
        confidence=0.85,
    )
    request = fake.calls[0]
    assert request.stage == "conflict_domain"
    assert request.timeout_seconds == 2.5
    assert '"fact": "我半年前借给好朋友 5000 块钱，到现在还没还"' in request.user
    assert "thoughts" not in request.user


def test_accepts_evidence_from_perspective_text():
    resolution, _ = resolve_with(
        resolver_payload(
            domain="no_reply",
            evidence="对方可能只是需要一些空间",
        ),
        facts=[fact("他一直没有回复")],
        perspectives=[perspective()],
    )

    assert resolution is not None
    assert resolution.domain == "no_reply"


def test_rejects_evidence_not_present_in_sources():
    resolution, _ = resolve_with(
        resolver_payload(evidence="从未出现过的证据"),
    )

    assert resolution is None


def test_rejects_low_confidence():
    resolution, _ = resolve_with(resolver_payload(confidence=0.69))

    assert resolution is None


def test_accepts_confidence_at_threshold():
    resolution, _ = resolve_with(resolver_payload(confidence=0.7))

    assert resolution is not None


def test_rejects_other_domain():
    resolution, _ = resolve_with(
        resolver_payload(domain="other", evidence="借给好朋友 5000 块钱"),
    )

    assert resolution is None


def test_rejects_unknown_domain():
    resolution, _ = resolve_with(
        resolver_payload(domain="unknown_domain", evidence="借给好朋友 5000 块钱"),
    )

    assert resolution is None


def test_rejects_malformed_json():
    resolution, _ = resolve_with('{"conflict_domain": "debt"')

    assert resolution is None


def test_transport_error_returns_none_without_leaking(caplog):
    class FailingLLM:
        def complete(self, request):
            raise LLMTransportError("借给好朋友 5000 块钱 SECRET")

    with caplog.at_level(logging.WARNING, logger="mirror_api.conflict_domain"):
        resolution = LLMConflictDomainResolver(FailingLLM()).resolve(
            [fact("我半年前借给好朋友 5000 块钱")],
            [],
        )

    assert resolution is None
    assert "SECRET" not in caplog.text
    assert "借给好朋友" not in caplog.text
    assert "conflict domain resolver unavailable" in caplog.text
