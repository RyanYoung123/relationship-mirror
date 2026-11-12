"""Pipeline tests: three isolated stages, retries, and no partial results."""

import json

import pytest

from mirror_api.action import FALLBACK_ACTION
from mirror_api.pipeline import PipelineError, run_analysis
from tests.support.fake_llm import FakeLLMClient


def valid_perspective(
    text: str = "对方可能只是忙于其他事情",
    *,
    evidence_ids: list[str] | None = None,
    confidence: str = "medium",
    unsupported: bool = False,
    scene_tags: list[str] | None = None,
) -> dict[str, object]:
    return {
        "text": text,
        "evidence_ids": ["E-001"] if evidence_ids is None else evidence_ids,
        "confidence": confidence,
        "unsupported": unsupported,
        "scene_tags": scene_tags or [],
    }


def queue_facts(fake: FakeLLMClient, texts: list[str]) -> None:
    fake.queue("fact", {"facts": [{"fact": text} for text in texts]})


def queue_perspectives(fake: FakeLLMClient, items: list[dict[str, object]]) -> None:
    fake.queue("interpretation", {"perspectives": items})


def queue_action(fake: FakeLLMClient, text: str, action_type: str = "question") -> None:
    fake.queue(
        "action",
        {
            "action": {
                "type": action_type,
                "text": text,
                "evidence_ids": ["E-001"],
            }
        },
    )


def run_default(
    fake: FakeLLMClient,
    repo,
    *,
    facts_text: str = "我发了三条消息，对方没有回复",
    thoughts_text: str = "我觉得他不在乎我",
    followup: str | None = None,
):
    return run_analysis(
        facts_text=facts_text,
        thoughts_text=thoughts_text,
        followup=followup,
        llm=fake,
        anchors=repo,
        analysis_id="an_1",
    )


def test_happy_path_makes_exactly_three_calls(fake, repo):
    queue_facts(fake, ["我发了三条消息", "对方 6 小时没有回复"])
    queue_perspectives(fake, [valid_perspective(), valid_perspective("另一个视角")])
    queue_action(fake, "你看到消息的时候，当时在忙什么？")

    result = run_default(fake, repo)

    assert [call.stage for call in fake.calls] == ["fact", "interpretation", "action"]
    assert len(result.facts) == 2
    assert result.analysis_id == "an_1"


def test_stage_messages_do_not_contain_other_stage_text(fake, repo):
    queue_facts(fake, ["我发了三条消息"])
    queue_perspectives(fake, [valid_perspective(), valid_perspective("解读原文标记")])
    queue_action(fake, "你当时在忙什么？")

    run_default(fake, repo, thoughts_text="想法标记")

    assert "想法标记" not in fake.calls[0].user
    assert "解读原文标记" not in fake.calls[0].user
    assert "解读原文标记" not in fake.calls[1].user


def test_dirty_fact_payload_with_clean_entries_is_filtered_without_retry(fake, repo):
    queue_facts(fake, ["他很生气", "对方离开房间"])
    queue_perspectives(fake, [valid_perspective(), valid_perspective("另一个视角")])
    queue_action(fake, "你当时在忙什么？")

    result = run_default(fake, repo)

    assert [fact.fact for fact in result.facts] == ["对方离开房间"]
    assert [call.stage for call in fake.calls] == ["fact", "interpretation", "action"]


def test_dirty_fact_retries_once_then_errors(fake, repo):
    queue_facts(fake, ["他很生气"])
    queue_facts(fake, ["他在乎你"])

    with pytest.raises(PipelineError) as excinfo:
        run_default(fake, repo)

    assert excinfo.value.code == "fact_extraction_empty"
    assert [call.stage for call in fake.calls] == ["fact", "fact"]
    assert "上一次输出包含推断" in fake.calls[1].user


def test_malformed_fact_json_retries_once(fake, repo):
    fake.queue("fact", "not json")
    queue_facts(fake, ["对方离开房间"])
    queue_perspectives(fake, [valid_perspective(), valid_perspective("另一个视角")])
    queue_action(fake, "你当时在忙什么？")

    result = run_default(fake, repo)

    assert [fact.fact for fact in result.facts] == ["对方离开房间"]
    assert [call.stage for call in fake.calls][:2] == ["fact", "fact"]


def test_interpretation_failure_is_wrapped(fake, repo):
    queue_facts(fake, ["对方 6 小时未回复"])
    fake.queue("interpretation", "not json")
    fake.queue("interpretation", "still not json")

    with pytest.raises(PipelineError) as excinfo:
        run_default(fake, repo)

    assert excinfo.value.code == "interpretation_failed"


def test_one_perspective_triggers_one_retry(fake, repo):
    queue_facts(fake, ["对方 6 小时未回复"])
    queue_perspectives(fake, [valid_perspective()])
    queue_perspectives(fake, [valid_perspective(), valid_perspective("另一个视角")])
    queue_action(fake, "你当时在忙什么？")

    result = run_default(fake, repo)

    assert len(result.perspectives) == 2
    assert [call.stage for call in fake.calls][:3] == [
        "fact",
        "interpretation",
        "interpretation",
    ]


def test_interpretation_strips_unknown_evidence(fake, repo):
    queue_facts(fake, ["对方 6 小时未回复"])
    queue_perspectives(
        fake,
        [
            valid_perspective(evidence_ids=["E-999"]),
            valid_perspective("另一个视角"),
        ],
    )
    queue_action(fake, "你当时在忙什么？")

    result = run_default(fake, repo)

    assert result.perspectives[0].evidence_ids == []
    assert result.perspectives[0].unsupported is True


def test_forbidden_action_twice_uses_fallback(fake, repo):
    queue_facts(fake, ["对方 6 小时未回复"])
    queue_perspectives(fake, [valid_perspective(), valid_perspective("另一个视角")])
    queue_action(fake, "回来告诉我他的反应")
    queue_action(fake, "我们继续分析")

    result = run_default(fake, repo)

    assert result.action.text == FALLBACK_ACTION.text
    assert result.action is not FALLBACK_ACTION
    assert [call.stage for call in fake.calls][-2:] == ["action", "action"]


def test_action_parse_failure_twice_is_wrapped(fake, repo):
    queue_facts(fake, ["对方 6 小时未回复"])
    queue_perspectives(fake, [valid_perspective(), valid_perspective("另一个视角")])
    fake.queue("action", "not json")
    fake.queue("action", {"nope": True})

    with pytest.raises(PipelineError) as excinfo:
        run_default(fake, repo)

    assert excinfo.value.code == "action_failed"


def test_anchors_are_attached_after_perspective_ids(fake, repo):
    queue_facts(fake, ["对方 6 小时未回复"])
    queue_perspectives(
        fake,
        [
            valid_perspective(scene_tags=["冷暴力"]),
            valid_perspective("另一个视角"),
        ],
    )
    queue_action(fake, "你当时在忙什么？")

    result = run_default(fake, repo)

    assert result.anchors[0].perspective_id == "P-001"
    assert result.anchors[0].anchor.id == "anchor-cold-violence"


def test_result_is_json_serializable(fake, repo):
    queue_facts(fake, ["对方 6 小时未回复"])
    queue_perspectives(fake, [valid_perspective(), valid_perspective("另一个视角")])
    queue_action(fake, "你当时在忙什么？")

    result = run_default(fake, repo)
    payload = json.loads(
        json.dumps(
            {
                "analysis_id": result.analysis_id,
                "facts": [fact.model_dump() for fact in result.facts],
                "action": result.action.model_dump(),
            },
            ensure_ascii=False,
        )
    )

    assert payload["facts"][0]["id"] == "E-001"
