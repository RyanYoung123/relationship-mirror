"""API tests for health, preflight validation, and the analysis happy path."""

from tests.support.fake_llm import FakeLLMClient


def test_healthz(client):
    assert client.get("/healthz").json() == {"status": "ok"}


def test_validate_ok_does_not_call_llm(client, fake_llm: FakeLLMClient):
    response = client.post(
        "/api/intake/validate",
        json={"facts": "我发了三条消息", "thoughts": "我很难受"},
    )
    assert response.json() == {"status": "ok"}
    assert fake_llm.calls == []


def test_analyze_happy_path_sets_cookie(client, fake_llm, queue_happy):
    queue_happy()

    response = client.post(
        "/api/analyses",
        json={
            "facts": "我发了三条消息，对方没有回复",
            "thoughts": "我觉得他不在乎我",
        },
    )

    body = response.json()
    assert response.status_code == 200
    assert body["status"] == "ok"
    assert body["analysis_id"].startswith("an_")
    assert [fact["id"] for fact in body["facts"]] == ["E-001", "E-002"]
    assert len(body["perspectives"]) == 2
    assert body["action"]["text"] == "你看到消息的时候，当时在忙什么？"
    assert body["boundary_notice"] == "这是基于有限信息的推演，不是事实。"
    assert "mirror_session" in response.cookies


def test_analyze_without_cookie_creates_session(client, fake_llm, queue_happy):
    queue_happy()

    response = client.post(
        "/api/analyses",
        json={"facts": "我发了三条消息", "thoughts": ""},
    )

    assert response.status_code == 200
    assert "mirror_session" in response.cookies


def test_analysis_id_is_unique_per_request(client, fake_llm, queue_happy):
    queue_happy(times=2)

    first = client.post(
        "/api/analyses", json={"facts": "第一件事", "thoughts": ""}
    ).json()
    second = client.post(
        "/api/analyses", json={"facts": "第二件事", "thoughts": ""}
    ).json()

    assert first["analysis_id"] != second["analysis_id"]


def test_cookie_is_httponly(client, fake_llm, queue_happy):
    queue_happy()

    response = client.post(
        "/api/analyses", json={"facts": "我发了三条消息", "thoughts": ""}
    )

    header = response.headers["set-cookie"]
    assert "httponly" in header.lower()
    assert "samesite=lax" in header.lower()
