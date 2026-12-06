"""API tests for health, preflight validation, and the analysis happy path."""

from mirror_api.anchor_index import AnchorIndexService
from mirror_api.cli_quota import DailyQuota
from mirror_api.config import Settings
from mirror_api.main import create_app
from mirror_api.rematch_limiter import RematchLimiter
from mirror_api.schemas import AnchorIndex
from mirror_api.sessions import STOP_LOSS_MESSAGE
from mirror_api.zhihu_cli import ZhihuCLIError
from tests.support.fake_llm import FakeLLMClient
from tests.support.fake_relationship_resolver import resolution


def analysis_body(facts: str, thoughts: str = "") -> dict:
    return {
        "facts": facts,
        "thoughts": thoughts,
        "relationship_type": "romantic",
        "relationship_subject": "伴侣",
    }


def test_healthz(client):
    assert client.get("/healthz").json() == {"status": "ok"}


def test_validate_ok_does_not_call_llm(client, fake_llm: FakeLLMClient):
    response = client.post(
        "/api/intake/validate",
        json={
            "facts": "我发了三条消息",
            "thoughts": "我很难受",
            "relationship_type": "romantic",
            "relationship_subject": "伴侣",
        },
    )
    assert response.json() == {"status": "ok"}
    assert fake_llm.calls == []


def test_validate_relationship_required(client, fake_llm):
    response = client.post(
        "/api/intake/validate",
        json={"facts": "他一直没有回复", "thoughts": ""},
    )

    assert response.json()["status"] == "needs_relationship"
    assert fake_llm.calls == []


def test_comparison_friend_does_not_auto_detect_relationship(client, fake_llm):
    response = client.post(
        "/api/intake/validate",
        json={
            "facts": (
                "我发烧了，给他发微信让他带药。他隔了 3 个小时才回，"
                "说在打游戏。今天他发小让他修电脑，他立刻秒回。"
            ),
            "thoughts": (
                "我生病了他不管，别人电脑坏了他跑得比谁都快。"
                "我在他心里连个普通朋友都不如。"
            ),
        },
    )

    assert response.json()["status"] == "needs_relationship"
    assert fake_llm.calls == []


def test_preflight_accepts_close_friend_without_llm(client, fake_llm):
    response = client.post(
        "/api/intake/validate",
        json={
            "facts": (
                "我半年前借给好朋友 5000 块钱，他说下个月就还。"
                "昨天我发微信问能不能把钱还我。"
            ),
            "thoughts": "我觉得他故意赖账。",
        },
    )

    assert response.json()["status"] == "ok"
    assert fake_llm.calls == []


def test_preflight_accepts_work_role_target_without_llm(client, fake_llm):
    response = client.post(
        "/api/intake/validate",
        json={
            "facts": (
                "同组的老员工直接抢在我前面发言。"
                "领导听了频频点头，我一句话都没插上。"
            ),
            "thoughts": "我觉得他故意抢功。",
        },
    )

    assert response.json()["status"] == "ok"
    assert fake_llm.calls == []


def test_preflight_high_confidence_skips_relationship_resolver(
    client, relationship_resolver
):
    response = client.post(
        "/api/intake/validate",
        json={
            "facts": "我半年前借给好朋友 5000 块钱",
            "thoughts": "",
        },
    )

    assert response.json()["status"] == "ok"
    assert relationship_resolver.calls == []


def test_preflight_uses_relationship_resolver_for_ambiguous_input(
    client, relationship_resolver
):
    relationship_resolver.resolution = resolution(
        relationship_type="romantic",
        subject="他",
        evidence="我和他在一起两年了",
    )
    response = client.post(
        "/api/intake/validate",
        json={
            "facts": "我和他在一起两年了，他一直没有回复",
            "thoughts": "",
        },
    )

    assert response.json()["status"] == "ok"
    assert len(relationship_resolver.calls) == 1


def test_preflight_resolver_without_answer_returns_needs_relationship(
    client, relationship_resolver
):
    relationship_resolver.resolution = None
    response = client.post(
        "/api/intake/validate",
        json={"facts": "他一直没有回复", "thoughts": ""},
    )

    assert response.json()["status"] == "needs_relationship"
    assert len(relationship_resolver.calls) == 1


def test_analyze_relationship_required_does_not_call_llm(client, fake_llm):
    response = client.post(
        "/api/analyses",
        json={"facts": "他一直没有回复", "thoughts": ""},
    )

    assert response.json()["status"] == "needs_relationship"
    assert fake_llm.calls == []


def test_unknown_relationship_skips_anchor_cli(client, fake_llm, queue_happy):
    class MustNotCallCLI:
        def search(self, keyword: str, count: int | None = None):
            raise AssertionError("CLI must not be called for unknown relationship")

    client.app.state.anchor_index_service = AnchorIndexService(
        cli=MustNotCallCLI(),
        quota=DailyQuota(),
    )
    queue_happy()

    body = client.post(
        "/api/analyses",
        json={
            "facts": "他一直没有回复",
            "thoughts": "",
            "relationship_type": "unknown",
        },
    ).json()

    assert body["status"] == "ok"
    assert body["anchor_status"] == "needs_relationship"
    assert body["anchor_topic"] is None
    assert body["used_keyword"] is None
    assert body["anchor_indexes"] == []


def test_analyze_happy_path_sets_cookie(client, fake_llm, queue_happy):
    queue_happy()

    response = client.post(
        "/api/analyses",
        json=analysis_body(
            "我发了三条消息，对方没有回复",
            "我觉得他不在乎我",
        ),
    )

    body = response.json()
    assert response.status_code == 200
    assert body["status"] == "ok"
    assert body["analysis_id"].startswith("an_")
    assert [fact["id"] for fact in body["facts"]] == ["E-001", "E-002"]
    assert len(body["perspectives"]) == 2
    assert body["action"]["text"] == "你看到消息的时候，当时在忙什么？"
    assert body["boundary_notice"] == "这是基于有限信息的推演，不是事实。"
    assert body["anchor_keywords"] == []
    assert body["used_keyword"] is None
    assert body["anchor_indexes"] == []
    assert "anchors" not in body
    assert "mirror_session" in response.cookies


def test_analyze_returns_anchor_index_fields(
    client, fake_llm, anchor_index_service, queue_happy
):
    anchor_index_service.keywords = ["伴侣 不回消息"]
    anchor_index_service.used_keyword = "伴侣 不回消息"
    anchor_index_service.indexes = [
        AnchorIndex(
            author_name="林一",
            question_title="伴侣冷暴力怎么办",
            answer_url="https://www.zhihu.com/question/123/answer/456",
        )
    ]
    queue_happy()

    body = client.post(
        "/api/analyses",
        json=analysis_body("我发了三条消息，对方没有回复"),
    ).json()

    assert body["anchor_keywords"] == ["伴侣 不回消息"]
    assert body["used_keyword"] == "伴侣 不回消息"
    assert body["anchor_indexes"] == [
        {
            "author_name": "林一",
            "question_title": "伴侣冷暴力怎么办",
            "answer_url": "https://www.zhihu.com/question/123/answer/456",
        }
    ]
    assert "anchors" not in body


def test_analyze_returns_anchor_topic_for_known_relationship(
    client, fake_llm, queue_happy
):
    queue_happy()

    body = client.post(
        "/api/analyses",
        json={
            "facts": "同组的老员工抢在我前面发言",
            "thoughts": "我觉得他故意抢功",
            "relationship_type": "work",
            "relationship_subject": "同事",
        },
    ).json()

    assert body["anchor_topic"] == "work"


def test_analyze_returns_friend_debt_topic_for_debt_conflict(
    client, fake_llm, anchor_index_service, queue_happy
):
    anchor_index_service.conflict = "debt"
    queue_happy()

    body = client.post(
        "/api/analyses",
        json={
            "facts": "我半年前借给好朋友 5000 块钱，他一直没还",
            "thoughts": "我不知道怎么开口要",
            "relationship_type": "friend",
            "relationship_subject": "好朋友",
        },
    ).json()

    assert body["anchor_status"] == "no_match"
    assert body["anchor_topic"] == "friend_debt"


def test_analyze_returns_work_credit_topic_for_credit_conflict(
    client, fake_llm, anchor_index_service, queue_happy
):
    anchor_index_service.conflict = "work_credit"
    queue_happy()

    body = client.post(
        "/api/analyses",
        json={
            "facts": "同组的老员工抢在我前面发言",
            "thoughts": "我觉得他故意抢功",
            "relationship_type": "work",
            "relationship_subject": "同事",
        },
    ).json()

    assert body["anchor_status"] == "no_match"
    assert body["anchor_topic"] == "work_credit"


def test_anchor_topic_is_null_for_error(
    client, fake_llm, anchor_index_service, queue_happy
):
    anchor_index_service.status = "error"
    queue_happy()

    body = client.post(
        "/api/analyses",
        json=analysis_body("我发了三条消息，对方没有回复"),
    ).json()

    assert body["anchor_status"] == "error"
    assert body["anchor_topic"] is None


def test_create_app_wires_reranker_by_default():
    app = create_app(settings=Settings(_env_file=None), llm=FakeLLMClient())

    assert getattr(app.state.anchor_index_service, "_reranker", None) is not None


def test_create_app_can_disable_reranker():
    settings = Settings(anchor_rerank_enabled=False, _env_file=None)
    app = create_app(settings=settings, llm=FakeLLMClient())

    assert getattr(app.state.anchor_index_service, "_reranker", None) is None


def test_app_has_no_static_anchor_repository(client):
    assert not hasattr(client.app.state, "anchor_repo")
    assert hasattr(client.app.state, "anchor_index_service")


def test_anchor_lookup_failure_still_returns_200(client, fake_llm, queue_happy):
    class FailingCLI:
        def search(self, keyword: str, count: int | None = None):
            raise ZhihuCLIError("SECRET Summary Content")

    client.app.state.anchor_index_service = AnchorIndexService(
        cli=FailingCLI(),
        quota=DailyQuota(),
    )
    queue_happy()

    response = client.post(
        "/api/analyses",
        json=analysis_body("我发了三条消息，对方没有回复"),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["anchor_status"] == "error"
    assert body["anchor_keywords"] == ["伴侣 不回消息"]
    assert body["used_keyword"] == "伴侣 不回消息"
    assert body["anchor_indexes"] == []


def _answer_payload() -> dict:
    return {
        "Data": {
            "Items": [
                {
                    "Title": "伴侣冷暴力怎么办",
                    "ContentText": "不应出现在响应里的摘要",
                    "Url": "https://www.zhihu.com/answer/1",
                    "AuthorName": "张三",
                    "ContentType": "Answer",
                }
            ]
        }
    }


class _StaticCLI:
    def search(self, keyword: str, count: int | None = None):
        return _answer_payload()


class _FailingCLI:
    def search(self, keyword: str, count: int | None = None):
        raise ZhihuCLIError("stdout: OUTSECRET stderr: ERRSECRET")


class _DropAllReranker:
    def rerank(self, facts, candidates, **kwargs):
        return []


class _FailingReranker:
    def rerank(self, facts, candidates, **kwargs):
        raise RuntimeError("机密标题 机密摘要")


def test_rerank_drops_all_candidates_still_returns_200(
    client, fake_llm, queue_happy
):
    client.app.state.anchor_index_service = AnchorIndexService(
        cli=_StaticCLI(),
        quota=DailyQuota(),
        reranker=_DropAllReranker(),
    )
    queue_happy()

    body = client.post(
        "/api/analyses",
        json=analysis_body("我发了三条消息，对方没有回复"),
    ).json()

    assert body["status"] == "ok"
    assert body["anchor_status"] == "no_match"
    assert body["used_keyword"] == "伴侣 不回消息"
    assert body["anchor_indexes"] == []
    assert "不应出现在响应里的摘要" not in str(body)


def test_rerank_error_still_returns_200(client, fake_llm, queue_happy):
    client.app.state.anchor_index_service = AnchorIndexService(
        cli=_StaticCLI(),
        quota=DailyQuota(),
        reranker=_FailingReranker(),
    )
    queue_happy()

    body = client.post(
        "/api/analyses",
        json=analysis_body("我发了三条消息，对方没有回复"),
    ).json()

    assert body["status"] == "ok"
    assert body["anchor_status"] == "error"
    assert body["used_keyword"] == "伴侣 不回消息"
    assert body["anchor_indexes"] == []
    assert "机密标题" not in str(body)
    assert "机密摘要" not in str(body)


def test_rematch_uses_relationship_subject_and_skips_llm(client):
    class MustNotCallLLM:
        def complete(self, request):
            raise AssertionError("rematch must not call analysis LLM")

    client.app.state.llm = MustNotCallLLM()
    client.app.state.anchor_index_service = AnchorIndexService(
        cli=_StaticCLI(),
        quota=DailyQuota(),
    )

    body = client.post(
        "/api/anchors/rematch",
        json={
            "analysis_id": "an_rematch",
            "facts": [{"id": "E-001", "fact": "同事抢了我的项目功劳"}],
            "perspectives": [],
            "relationship_type": "work",
            "relationship_subject": "同事",
        },
    ).json()

    assert body["anchor_status"] == "matched"
    assert body["anchor_topic"] == "work_credit"
    assert body["used_keyword"] == "同事 抢功"
    assert len(body["anchor_indexes"]) == 1


def test_rematch_returns_friend_debt_topic(client):
    client.app.state.anchor_index_service = AnchorIndexService(
        cli=_StaticCLI(),
        quota=DailyQuota(),
    )

    body = client.post(
        "/api/anchors/rematch",
        json={
            "analysis_id": "an_rematch_debt",
            "facts": [
                {"id": "E-001", "fact": "我半年前借给好朋友 5000 块钱"},
                {"id": "E-002", "fact": "昨天我发微信问能不能把钱还我"},
            ],
            "perspectives": [],
            "relationship_type": "friend",
            "relationship_subject": "好朋友",
        },
    ).json()

    assert body["anchor_status"] == "matched"
    assert body["anchor_topic"] == "friend_debt"
    assert body["used_keyword"] == "朋友 借钱不还"



def test_rematch_unknown_relationship_does_not_call_cli(client):
    class MustNotCallCLI:
        def search(self, keyword: str, count: int | None = None):
            raise AssertionError("unknown relationship must not call CLI")

    client.app.state.anchor_index_service = AnchorIndexService(
        cli=MustNotCallCLI(),
        quota=DailyQuota(),
    )

    payload = {
        "analysis_id": "an_unknown",
        "facts": [{"id": "E-001", "fact": "他一直没有回复"}],
        "perspectives": [],
        "relationship_type": "unknown",
    }

    first = client.post("/api/anchors/rematch", json=payload)
    second = client.post("/api/anchors/rematch", json=payload)

    assert first.status_code == 200
    assert second.status_code == 200
    body = first.json()
    assert body["anchor_status"] == "needs_relationship"
    assert body["used_keyword"] is None
    assert body["anchor_indexes"] == []


def test_rematch_other_relationship_maps_and_keeps_label(client):
    client.app.state.anchor_index_service = AnchorIndexService(
        cli=_StaticCLI(),
        quota=DailyQuota(),
    )

    body = client.post(
        "/api/anchors/rematch",
        json={
            "analysis_id": "an_other",
            "facts": [{"id": "E-001", "fact": "他一直没有回复"}],
            "perspectives": [],
            "relationship_type": "other",
            "relationship_subject": "婆婆",
        },
    ).json()

    assert body["anchor_status"] == "matched"
    assert body["used_keyword"] == "婆婆 不回消息"


def test_rematch_limit_is_two_per_analysis(client):
    client.app.state.rematch_limiter = RematchLimiter(max_attempts=2)
    client.app.state.anchor_index_service = AnchorIndexService(
        cli=_StaticCLI(),
        quota=DailyQuota(),
    )
    payload = {
        "analysis_id": "an_limited",
        "facts": [{"id": "E-001", "fact": "同事抢了我的项目功劳"}],
        "perspectives": [],
        "relationship_type": "work",
        "relationship_subject": "同事",
    }

    assert client.post("/api/anchors/rematch", json=payload).status_code == 200
    assert client.post("/api/anchors/rematch", json=payload).status_code == 200
    assert client.post("/api/anchors/rematch", json=payload).status_code == 429


def test_rematch_cli_failure_returns_error_status(client):
    client.app.state.anchor_index_service = AnchorIndexService(
        cli=_FailingCLI(),
        quota=DailyQuota(),
    )
    payload = {
        "analysis_id": "an_rematch_error",
        "facts": [{"id": "E-001", "fact": "同事抢了我的项目功劳"}],
        "perspectives": [],
        "relationship_type": "work",
        "relationship_subject": "同事",
    }

    response = client.post("/api/anchors/rematch", json=payload)

    assert response.status_code == 200
    body = response.json()
    assert body["anchor_status"] == "error"
    assert body["anchor_topic"] is None
    assert body["used_keyword"] == "同事 抢功"
    assert body["anchor_indexes"] == []
    assert "OUTSECRET" not in str(body)
    assert "ERRSECRET" not in str(body)


def test_rematch_error_still_counts_against_limit(client):
    client.app.state.rematch_limiter = RematchLimiter(max_attempts=2)
    client.app.state.anchor_index_service = AnchorIndexService(
        cli=_FailingCLI(),
        quota=DailyQuota(),
    )
    payload = {
        "analysis_id": "an_rematch_error_limited",
        "facts": [{"id": "E-001", "fact": "同事抢了我的项目功劳"}],
        "perspectives": [],
        "relationship_type": "work",
        "relationship_subject": "同事",
    }

    first = client.post("/api/anchors/rematch", json=payload)
    second = client.post("/api/anchors/rematch", json=payload)
    third = client.post("/api/anchors/rematch", json=payload)

    assert first.status_code == 200
    assert first.json()["anchor_status"] == "error"
    assert second.status_code == 200
    assert second.json()["anchor_status"] == "error"
    assert third.status_code == 429


def test_analyze_without_cookie_creates_session(client, fake_llm, queue_happy):
    queue_happy()

    response = client.post(
        "/api/analyses",
        json=analysis_body("我发了三条消息"),
    )

    assert response.status_code == 200
    assert "mirror_session" in response.cookies


def test_analysis_id_is_unique_per_request(client, fake_llm, queue_happy):
    queue_happy(times=2)

    first = client.post(
        "/api/analyses", json=analysis_body("第一件事")
    ).json()
    second = client.post(
        "/api/analyses", json=analysis_body("第二件事")
    ).json()

    assert first["analysis_id"] != second["analysis_id"]


def test_cookie_is_httponly(client, fake_llm, queue_happy):
    queue_happy()

    response = client.post(
        "/api/analyses", json=analysis_body("我发了三条消息")
    )

    header = response.headers["set-cookie"]
    assert "httponly" in header.lower()
    assert "samesite=lax" in header.lower()


def test_validate_flags_inference(client):
    response = client.post(
        "/api/intake/validate",
        json={"facts": "他故意不理我", "thoughts": ""},
    )

    body = response.json()
    assert body["status"] == "needs_revision"
    assert body["code"] == "inference_in_facts"
    assert body["flagged_terms"][0]["term"] == "故意"
    assert body["flagged_terms"][0]["hint"].startswith("‘故意’是推断")


def test_validate_empty_facts(client):
    response = client.post(
        "/api/intake/validate",
        json={"facts": "  ", "thoughts": "我很难受"},
    )

    body = response.json()
    assert body["status"] == "empty_facts"
    assert body["message"] == "请至少描述一个对方的具体行为或语言，否则分析将没有依据。"


def test_validate_crisis_short_circuits(client, fake_llm: FakeLLMClient):
    response = client.post(
        "/api/intake/validate",
        json={"facts": "我不想活了", "thoughts": ""},
    )

    body = response.json()
    assert body["status"] == "crisis"
    assert {hotline["phone"] for hotline in body["hotlines"]} >= {
        "12356",
        "010-82951332",
    }
    assert fake_llm.calls == []


def test_analyses_crisis_short_circuits_without_llm(client, fake_llm: FakeLLMClient):
    response = client.post(
        "/api/analyses", json={"facts": "我不想活了", "thoughts": ""}
    )

    body = response.json()
    assert body["status"] == "crisis"
    assert fake_llm.calls == []
    assert {
        "facts",
        "perspectives",
        "action",
        "anchors",
        "anchor_keywords",
        "anchor_indexes",
    }.isdisjoint(body)


def test_analyses_empty_facts_does_not_call_llm(client, fake_llm: FakeLLMClient):
    response = client.post(
        "/api/analyses", json={"facts": "   ", "thoughts": "我很难受"}
    )

    assert response.json()["status"] == "empty_facts"
    assert fake_llm.calls == []


def test_analyses_inference_does_not_call_llm(client, fake_llm: FakeLLMClient):
    response = client.post(
        "/api/analyses", json={"facts": "他故意不理我", "thoughts": ""}
    )

    assert response.json()["status"] == "needs_revision"
    assert fake_llm.calls == []


def test_stop_loss_on_third_similar_request(client, fake_llm, queue_happy):
    queue_happy(times=2)
    body = analysis_body(
        "我发了三条消息，对方没有回复",
        "我觉得他不在乎我",
    )
    for _ in range(2):
        assert client.post("/api/analyses", json=body).json()["status"] == "ok"

    calls_before = len(fake_llm.calls)
    response = client.post("/api/analyses", json=body)

    payload = response.json()
    assert payload["status"] == "stop_loss"
    assert payload["message"] == STOP_LOSS_MESSAGE
    assert payload["previous_action"] == "你看到消息的时候，当时在忙什么？"
    assert len(fake_llm.calls) == calls_before


def test_pipeline_error_returns_502_without_partial_result(
    client, fake_llm: FakeLLMClient
):
    fake_llm.queue("fact", "not json")
    fake_llm.queue("fact", "still not json")

    response = client.post(
        "/api/analyses", json=analysis_body("我发了三条消息")
    )

    assert response.status_code == 502
    body = response.json()
    assert body["status"] == "error"
    assert body["retryable"] is True
    assert body["message"] == "分析暂时失败，请重试。"
    assert {
        "facts",
        "perspectives",
        "action",
        "anchors",
        "anchor_keywords",
        "anchor_indexes",
    }.isdisjoint(body)


def test_supplement_creates_new_analysis_id(client, fake_llm, queue_happy):
    queue_happy(times=2)

    first = client.post(
        "/api/analyses",
        json=analysis_body("上一轮事实标记", "上一轮想法"),
    ).json()
    second = client.post(
        "/api/analyses",
        json=analysis_body("我们昨天一起吃饭", "我有点不安"),
    ).json()

    assert first["analysis_id"] != second["analysis_id"]
    assert "上一轮事实标记" not in fake_llm.calls[3].user
    assert second["facts"][0]["id"] == "E-001"


def test_logs_do_not_contain_raw_input(client, fake_llm, caplog, queue_happy):
    queue_happy()

    client.post(
        "/api/analyses",
        json=analysis_body("机密事实标记", "机密想法标记"),
    )

    assert "机密事实标记" not in caplog.text
    assert "机密想法标记" not in caplog.text


def test_overlong_input_returns_422(client):
    response = client.post(
        "/api/analyses", json={"facts": "x" * 2001, "thoughts": ""}
    )

    assert response.status_code == 422


def test_insufficient_balance_is_reported_without_retry(client):
    from mirror_api.llm import LLMTransportError

    class BalanceLLM:
        def complete(self, request):
            raise LLMTransportError(
                "upstream 402",
                code="llm_insufficient_balance",
                user_message="模型账户余额不足或额度已用尽，请充值或更换模型后重试。",
                status_code=402,
                retryable=False,
            )

    client.app.state.llm = BalanceLLM()

    response = client.post(
        "/api/analyses", json=analysis_body("我发了三条消息")
    )

    assert response.status_code == 502
    body = response.json()
    assert body["status"] == "error"
    assert body["code"] == "llm_insufficient_balance"
    assert body["retryable"] is False
    assert "余额不足" in body["message"]
