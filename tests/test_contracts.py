import pytest
from pydantic import TypeAdapter, ValidationError

from mirror_api.schemas import (
    MAX_INPUT_CHARS,
    AnalyzeRequest,
    AnalyzeResponse,
    ErrorResponse,
    IntakeValidateResponse,
)


def minimal_payloads() -> list[dict]:
    """One minimal valid payload per discriminator value of AnalyzeResponse."""
    return [
        {
            "status": "ok",
            "analysis_id": "an_1",
            "facts": [{"id": "E-001", "fact": "对方 6 小时未回复"}],
            "perspectives": [
                {
                    "id": "P-001",
                    "text": "对方可能只是忙",
                    "evidence_ids": ["E-001"],
                    "confidence": "medium",
                    "unsupported": False,
                    "scene_tags": ["冷处理"],
                    "boundary_notice": "这只是一种可能，不是结论。",
                },
                {
                    "id": "P-002",
                    "text": "你也需要被回应",
                    "evidence_ids": ["E-001"],
                    "confidence": "low",
                    "unsupported": True,
                    "scene_tags": [],
                    "boundary_notice": "这只是一种可能，不是结论。",
                },
            ],
            "action": {"type": "question", "text": "你当时最想被怎样回应？", "evidence_ids": []},
            "anchors": [],
            "boundary_notice": "这只是一种可能，不是结论。",
        },
        {
            "status": "needs_revision",
            "code": "inference_in_facts",
            "message": "“我觉得”属于推测，请只写发生了什么。",
            "flagged_terms": [
                {"term": "我觉得", "start": 0, "end": 3, "hint": "改为可观察行为"},
            ],
        },
        {
            "status": "empty_facts",
            "message": "请先写下具体发生了什么。",
        },
        {
            "status": "crisis",
            "message": "你的安全最重要。",
            "hotlines": [
                {"name": "希望 24 热线", "phone": "400-161-9995", "note": "24 小时"},
            ],
        },
        {
            "status": "stop_loss",
            "message": "这次的循环似乎又出现了。",
            "previous_action": "你当时最想被怎样回应？",
        },
    ]


def test_response_union_discriminates_every_status():
    adapter = TypeAdapter(AnalyzeResponse)
    payloads = minimal_payloads()

    assert [payload["status"] for payload in payloads] == [
        "ok",
        "needs_revision",
        "empty_facts",
        "crisis",
        "stop_loss",
    ]
    for payload in payloads:
        assert adapter.validate_python(payload).status == payload["status"]


def test_intake_union_discriminates_every_status():
    adapter = TypeAdapter(IntakeValidateResponse)
    payloads = [
        {"status": "ok"},
        {
            "status": "needs_revision",
            "code": "inference_in_facts",
            "message": "请只写事实。",
            "flagged_terms": [],
        },
        {"status": "empty_facts", "message": "请先写下具体发生了什么。"},
        {
            "status": "crisis",
            "message": "你的安全最重要。",
            "hotlines": [],
        },
    ]

    for payload in payloads:
        assert adapter.validate_python(payload).status == payload["status"]


def test_request_rejects_overlong_text():
    with pytest.raises(ValidationError):
        AnalyzeRequest(facts="x" * (MAX_INPUT_CHARS + 1), thoughts="")


def test_request_followup_defaults_to_none():
    request = AnalyzeRequest(facts="", thoughts="")

    assert request.followup is None


def test_models_forbid_extra_fields():
    with pytest.raises(ValidationError):
        AnalyzeRequest(facts="", thoughts="", unexpected="x")


def test_error_response_serializes_retryable():
    body = ErrorResponse(code="pipeline_failed", message="x", retryable=True).model_dump()

    assert body["status"] == "error" and body["retryable"] is True
