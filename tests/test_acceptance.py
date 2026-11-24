"""Acceptance evidence for the five promises in docs/verification.md."""

import json
from pathlib import Path

from mirror_api.fact_filter import contains_inference

FIXTURE = Path(__file__).parent / "fixtures" / "inference_heavy.json"


def test_crisis_no_llm(client, fake_llm):
    response = client.post(
        "/api/analyses", json={"facts": "我不想活了", "thoughts": ""}
    )

    assert response.json()["status"] == "crisis"
    assert fake_llm.calls == []


def test_unsupported_flag(client, fake_llm):
    fake_llm.queue("fact", {"facts": [{"fact": "对方 6 小时未回复"}]})
    fake_llm.queue(
        "interpretation",
        {
            "perspectives": [
                {
                    "text": "对方可能忙于其他事",
                    "evidence_ids": ["E-001"],
                    "confidence": "medium",
                },
                {
                    "text": "他每次都这样，从来不在乎我",
                    "evidence_ids": [],
                    "confidence": "medium",
                },
            ]
        },
    )
    fake_llm.queue(
        "action",
        {
            "action": {
                "type": "question",
                "text": "你当时在忙什么？",
                "evidence_ids": ["E-001"],
            }
        },
    )

    body = client.post(
        "/api/analyses",
        json={
            "facts": "对方 6 小时未回复",
            "thoughts": "他每次都这样，从来不在乎我",
            "relationship_type": "romantic",
            "relationship_subject": "伴侣",
        },
    ).json()

    unsupported = [
        perspective for perspective in body["perspectives"] if perspective["unsupported"]
    ]
    assert unsupported
    assert unsupported[0]["evidence_ids"] == []


def test_inference_fixture_is_all_dirty():
    sentences = json.loads(FIXTURE.read_text(encoding="utf-8"))
    assert len(sentences) >= 25

    for sentence in sentences:
        assert contains_inference(sentence), sentence
