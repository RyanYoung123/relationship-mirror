"""Tests for the offline Zhihu anchor fetch script."""

from __future__ import annotations

import json

import pytest
import requests

from scripts.fetch_zhihu_anchors import (
    API_URL,
    AUTH_ERROR_MESSAGE,
    MISSING_SECRET_MESSAGE,
    MISSING_TARGET_MESSAGE,
    RATE_LIMIT_MESSAGE,
    SEARCH_FALLBACK_MESSAGE,
    SEARCH_URL,
    SSL_ERROR_MESSAGE,
    build_records,
    main,
    parse_question_ids,
    strip_html,
    zhihu_search,
)

QUESTION_URL = "https://www.zhihu.com/question/123456/answer/789"


class FakeResponse:
    def __init__(self, status_code: int, payload: object | Exception) -> None:
        self.status_code = status_code
        self._payload = payload

    def json(self) -> object:
        if isinstance(self._payload, Exception):
            raise self._payload
        return self._payload


def success_payload(count: int = 4, key: str = "Items") -> dict[str, object]:
    return {
        key: [
            {
                "Author": {"Name": f"作者{index}"},
                "Url": f"https://www.zhihu.com/question/1/answer/{index}",
                "Content": f"<p>正文 {index}</p>",
            }
            for index in range(count)
        ]
    }


def test_missing_secret_exits_without_network(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("ZHIHU_ACCESS_SECRET", raising=False)
    called = False

    def forbidden_get(*args, **kwargs):
        nonlocal called
        called = True
        raise AssertionError("must not call requests.get")

    result = main(
        [
            "--question-url",
            QUESTION_URL,
            "--output",
            str(tmp_path / "out.json"),
        ],
        http_get=forbidden_get,
    )

    assert result == 2
    assert called is False
    assert MISSING_SECRET_MESSAGE in capsys.readouterr().err


def test_missing_target_exits_without_network(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("ZHIHU_ACCESS_SECRET", "secret")
    called = False

    def forbidden_get(*args, **kwargs):
        nonlocal called
        called = True
        raise AssertionError("must not call requests.get")

    result = main(
        ["--output", str(tmp_path / "out.json")],
        http_get=forbidden_get,
    )

    assert result == 2
    assert called is False
    assert MISSING_TARGET_MESSAGE in capsys.readouterr().err


def test_secret_can_come_from_dotenv(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("ZHIHU_ACCESS_SECRET", raising=False)
    (tmp_path / ".env").write_text(
        "ZHIHU_ACCESS_SECRET=from-dotenv\n", encoding="utf-8"
    )
    captured: dict[str, object] = {}

    def fake_get(url, **kwargs):
        captured.update(kwargs)
        return FakeResponse(200, success_payload())

    result = main(
        [
            "--question-url",
            QUESTION_URL,
            "--output",
            str(tmp_path / "out.json"),
        ],
        http_get=fake_get,
    )

    assert result == 0
    assert captured["headers"]["Authorization"] == "Bearer from-dotenv"
    assert captured["headers"]["X-Request-Timestamp"].isdigit()


def test_request_uses_bearer_header_question_url_and_limit(
    tmp_path, monkeypatch
):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("ZHIHU_ACCESS_SECRET", "secret")
    captured: dict[str, object] = {}

    def fake_get(url, **kwargs):
        captured["url"] = url
        captured.update(kwargs)
        return FakeResponse(200, success_payload())

    result = main(
        [
            "--question-url",
            QUESTION_URL,
            "--output",
            str(tmp_path / "out.json"),
        ],
        http_get=fake_get,
    )

    assert result == 0
    assert captured["url"] == API_URL
    assert captured["params"] == {"Limit": 5, "QuestionUrl": QUESTION_URL}
    assert captured["headers"]["Authorization"] == "Bearer secret"
    assert captured["headers"]["X-Request-Timestamp"].isdigit()
    assert captured["verify"] is True


def test_question_id_is_preferred_over_question_url(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("ZHIHU_ACCESS_SECRET", "secret")
    captured: dict[str, object] = {}

    def fake_get(url, **kwargs):
        captured.update(kwargs)
        return FakeResponse(200, success_payload())

    result = main(
        [
            "--question-id",
            "123456",
            "--question-url",
            QUESTION_URL,
            "--output",
            str(tmp_path / "out.json"),
        ],
        http_get=fake_get,
    )

    assert result == 0
    assert captured["params"] == {"Limit": 5, "QuestionId": "123456"}


def test_data_key_is_supported(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("ZHIHU_ACCESS_SECRET", "secret")
    output = tmp_path / "out.json"

    result = main(
        ["--question-url", QUESTION_URL, "--output", str(output)],
        http_get=lambda *args, **kwargs: FakeResponse(
            200, success_payload(key="Data")
        ),
    )

    assert result == 0
    assert len(json.loads(output.read_text(encoding="utf-8"))) == 3


def test_mapping_limits_to_three_and_strips_html():
    records = build_records(success_payload(count=4))

    assert len(records) == 3
    assert records[0] == {
        "author_name": "作者0",
        "post_url": "https://www.zhihu.com/question/1/answer/0",
        "content": "正文 0",
        "is_consult_open": False,
        "consult_url": "",
    }
    assert all("license_status" not in record for record in records)


def test_content_is_truncated_to_300_characters():
    content = "字" * 400
    assert strip_html(content) == "字" * 300
    assert len(strip_html(content)) == 300


def test_strip_html_removes_tags():
    assert strip_html("<p>你好<br/>世界</p>") == "你好世界"


def test_success_writes_atomic_json_file_and_prints_success(
    tmp_path, monkeypatch, capsys
):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("ZHIHU_ACCESS_SECRET", "secret")
    output = tmp_path / "data" / "anchor_library.json"

    result = main(
        ["--question-url", QUESTION_URL, "--output", str(output)],
        http_get=lambda *args, **kwargs: FakeResponse(200, success_payload()),
    )

    assert result == 0
    assert "生成成功" in capsys.readouterr().out
    records = json.loads(output.read_text(encoding="utf-8"))
    assert len(records) == 3
    assert records[0]["is_consult_open"] is False
    assert records[0]["consult_url"] == ""
    assert not (output.parent / "anchor_library.json.tmp").exists()


@pytest.mark.parametrize("status", [401, 403])
def test_invalid_key_keeps_existing_file(
    tmp_path, monkeypatch, capsys, status
):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("ZHIHU_ACCESS_SECRET", "secret")
    output = tmp_path / "anchor_library.json"
    output.write_text('[{"keep": true}]', encoding="utf-8")

    result = main(
        ["--question-url", QUESTION_URL, "--output", str(output)],
        http_get=lambda *args, **kwargs: FakeResponse(status, {}),
    )

    assert result == 0
    assert AUTH_ERROR_MESSAGE in capsys.readouterr().err
    assert output.read_text(encoding="utf-8") == '[{"keep": true}]'


def test_rate_limit_keeps_existing_file(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("ZHIHU_ACCESS_SECRET", "secret")
    output = tmp_path / "anchor_library.json"
    output.write_text('[{"keep": true}]', encoding="utf-8")

    result = main(
        ["--question-url", QUESTION_URL, "--output", str(output)],
        http_get=lambda *args, **kwargs: FakeResponse(429, {}),
    )

    assert result == 0
    assert RATE_LIMIT_MESSAGE in capsys.readouterr().err
    assert output.read_text(encoding="utf-8") == '[{"keep": true}]'


def test_network_error_keeps_existing_file(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("ZHIHU_ACCESS_SECRET", "secret")
    output = tmp_path / "anchor_library.json"
    output.write_text('[{"keep": true}]', encoding="utf-8")

    def failing_get(*args, **kwargs):
        raise requests.ConnectionError("boom")

    result = main(
        ["--question-url", QUESTION_URL, "--output", str(output)],
        http_get=failing_get,
    )

    assert result == 0
    assert "将使用本地已有的数据文件" in capsys.readouterr().err
    assert output.read_text(encoding="utf-8") == '[{"keep": true}]'


def test_ssl_error_suggests_insecure_flag(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("ZHIHU_ACCESS_SECRET", "secret")

    def failing_get(*args, **kwargs):
        raise requests.exceptions.SSLError("bad certificate")

    result = main(
        [
            "--question-url",
            QUESTION_URL,
            "--output",
            str(tmp_path / "out.json"),
        ],
        http_get=failing_get,
    )

    assert result == 1
    assert SSL_ERROR_MESSAGE in capsys.readouterr().err


def test_insecure_flag_disables_verification(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("ZHIHU_ACCESS_SECRET", "secret")
    captured: dict[str, object] = {}

    def fake_get(url, **kwargs):
        captured.update(kwargs)
        return FakeResponse(200, success_payload())

    result = main(
        [
            "--question-url",
            QUESTION_URL,
            "--insecure",
            "--output",
            str(tmp_path / "out.json"),
        ],
        http_get=fake_get,
    )

    assert result == 0
    assert captured["verify"] is False


def test_empty_items_do_not_overwrite(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("ZHIHU_ACCESS_SECRET", "secret")
    output = tmp_path / "anchor_library.json"
    output.write_text('[{"keep": true}]', encoding="utf-8")

    result = main(
        ["--question-url", QUESTION_URL, "--output", str(output)],
        http_get=lambda *args, **kwargs: FakeResponse(200, {"Items": []}),
    )

    assert result == 0
    assert "将使用本地已有的数据文件" in capsys.readouterr().err
    assert output.read_text(encoding="utf-8") == '[{"keep": true}]'


def answer_item(url: str, author: str = "作者") -> dict[str, str]:
    return {"Author": {"Name": author}, "Url": url, "Content": "<p>正文</p>"}


def test_parse_question_ids_dedupes_and_limits_to_three():
    payload = {
        "Items": [
            {"Url": "https://www.zhihu.com/question/111/answer/1"},
            {"Url": "https://www.zhihu.com/question/111/answer/2"},
            {"Url": "https://www.zhihu.com/question/222/answer/1"},
            {"Url": "https://www.zhihu.com/question/333/answer/1"},
            {"Url": "https://www.zhihu.com/question/444/answer/1"},
            {"Url": "https://www.zhihu.com/question/not-a-number/answer/1"},
        ]
    }

    assert parse_question_ids(payload) == ["111", "222", "333"]
    assert parse_question_ids({"Items": []}) == []
    assert parse_question_ids({}) == []


def test_zhihu_search_uses_query_count_bearer_and_timestamp():
    captured: dict[str, object] = {}

    def fake_get(url, **kwargs):
        captured["url"] = url
        captured.update(kwargs)
        return FakeResponse(
            200,
            {
                "Items": [
                    {"Url": "https://www.zhihu.com/question/123/answer/1"}
                ]
            },
        )

    status, question_ids = zhihu_search(
        "冷暴力", secret="secret", http_get=fake_get
    )

    assert status == 200
    assert question_ids == ["123"]
    assert captured["url"] == SEARCH_URL
    assert captured["params"] == {"Query": "冷暴力", "Count": 5}
    assert captured["headers"]["Authorization"] == "Bearer secret"
    assert captured["headers"]["X-Request-Timestamp"].isdigit()


def test_keyword_mode_end_to_end(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("ZHIHU_ACCESS_SECRET", "secret")
    output = tmp_path / "data" / "anchor_library.json"
    calls: list[tuple[str, dict[str, object]]] = []

    def fake_get(url, **kwargs):
        calls.append((url, kwargs))
        if url == SEARCH_URL:
            return FakeResponse(
                200,
                {
                    "Items": [
                        {
                            "Url": "https://www.zhihu.com/question/123456789/answer/1"
                        }
                    ]
                },
            )
        return FakeResponse(
            200,
            {
                "Items": [
                    answer_item("https://www.zhihu.com/answer/1"),
                    answer_item("https://www.zhihu.com/answer/2"),
                    answer_item("https://www.zhihu.com/answer/3"),
                ]
            },
        )

    result = main(
        ["--keyword", "冷暴力", "--output", str(output)],
        http_get=fake_get,
    )

    assert result == 0
    assert "生成成功" in capsys.readouterr().out
    records = json.loads(output.read_text(encoding="utf-8"))
    assert len(records) == 3

    answer_calls = [call for call in calls if call[0] == API_URL]
    assert answer_calls
    assert answer_calls[0][1]["params"] == {
        "Limit": 5,
        "QuestionUrl": "https://www.zhihu.com/question/123456789",
    }


def test_keyword_mode_aggregates_multiple_ids_with_dedupe(
    tmp_path, monkeypatch
):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("ZHIHU_ACCESS_SECRET", "secret")
    output = tmp_path / "out.json"

    def fake_get(url, **kwargs):
        if url == SEARCH_URL:
            return FakeResponse(
                200,
                {
                    "Items": [
                        {
                            "Url": "https://www.zhihu.com/question/111/answer/1"
                        },
                        {
                            "Url": "https://www.zhihu.com/question/222/answer/1"
                        },
                    ]
                },
            )
        question_url = kwargs["params"]["QuestionUrl"]
        if question_url.endswith("/111"):
            items = [
                answer_item("https://www.zhihu.com/answer/u1"),
                answer_item("https://www.zhihu.com/answer/u2"),
            ]
        else:
            items = [
                answer_item("https://www.zhihu.com/answer/u2"),
                answer_item("https://www.zhihu.com/answer/u3"),
            ]
        return FakeResponse(200, {"Items": items})

    result = main(
        ["--keyword", "冷暴力", "--output", str(output)],
        http_get=fake_get,
    )

    assert result == 0
    records = json.loads(output.read_text(encoding="utf-8"))
    assert [record["post_url"] for record in records] == [
        "https://www.zhihu.com/answer/u1",
        "https://www.zhihu.com/answer/u2",
        "https://www.zhihu.com/answer/u3",
    ]


def test_keyword_mode_empty_search_keeps_existing_file(
    tmp_path, monkeypatch, capsys
):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("ZHIHU_ACCESS_SECRET", "secret")
    monkeypatch.delenv("ZHIHU_QUESTION_ID", raising=False)
    output = tmp_path / "anchor_library.json"
    output.write_text('[{"keep": true}]', encoding="utf-8")

    result = main(
        ["--keyword", "冷暴力", "--output", str(output)],
        http_get=lambda *args, **kwargs: FakeResponse(200, {"Items": []}),
    )

    assert result == 0
    assert "将使用本地已有的数据文件" in capsys.readouterr().err
    assert output.read_text(encoding="utf-8") == '[{"keep": true}]'


def test_keyword_search_auth_error_keeps_existing_file(
    tmp_path, monkeypatch, capsys
):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("ZHIHU_ACCESS_SECRET", "secret")
    monkeypatch.delenv("ZHIHU_QUESTION_ID", raising=False)
    output = tmp_path / "anchor_library.json"
    output.write_text('[{"keep": true}]', encoding="utf-8")

    result = main(
        ["--keyword", "冷暴力", "--output", str(output)],
        http_get=lambda *args, **kwargs: FakeResponse(401, {}),
    )

    assert result == 0
    assert AUTH_ERROR_MESSAGE in capsys.readouterr().err
    assert output.read_text(encoding="utf-8") == '[{"keep": true}]'


def test_keyword_mode_continues_after_one_id_failure(
    tmp_path, monkeypatch
):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("ZHIHU_ACCESS_SECRET", "secret")
    output = tmp_path / "out.json"

    def fake_get(url, **kwargs):
        if url == SEARCH_URL:
            return FakeResponse(
                200,
                {
                    "Items": [
                        {
                            "Url": "https://www.zhihu.com/question/111/answer/1"
                        },
                        {
                            "Url": "https://www.zhihu.com/question/222/answer/1"
                        },
                    ]
                },
            )
        question_url = kwargs["params"]["QuestionUrl"]
        if question_url.endswith("/111"):
            return FakeResponse(500, {})
        return FakeResponse(
            200, {"Items": [answer_item("https://www.zhihu.com/answer/ok")]}
        )

    result = main(
        ["--keyword", "冷暴力", "--output", str(output)],
        http_get=fake_get,
    )

    assert result == 0
    records = json.loads(output.read_text(encoding="utf-8"))
    assert [record["post_url"] for record in records] == [
        "https://www.zhihu.com/answer/ok"
    ]


def test_keyword_and_question_id_are_mutually_exclusive(
    tmp_path, monkeypatch
):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("ZHIHU_ACCESS_SECRET", "secret")
    called = False

    def forbidden_get(*args, **kwargs):
        nonlocal called
        called = True
        raise AssertionError("must not call requests.get")

    with pytest.raises(SystemExit) as excinfo:
        main(
            ["--keyword", "冷暴力", "--question-id", "123"],
            http_get=forbidden_get,
        )

    assert excinfo.value.code == 2
    assert called is False


def test_keyword_empty_search_falls_back_to_question_id(
    tmp_path, monkeypatch, capsys
):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("ZHIHU_ACCESS_SECRET", "secret")
    monkeypatch.setenv("ZHIHU_QUESTION_ID", "999")
    output = tmp_path / "out.json"
    calls: list[tuple[str, dict[str, object]]] = []

    def fake_get(url, **kwargs):
        calls.append((url, kwargs))
        if url == SEARCH_URL:
            return FakeResponse(200, {"Items": []})
        return FakeResponse(
            200,
            {
                "Items": [
                    answer_item("https://www.zhihu.com/answer/f1"),
                    answer_item("https://www.zhihu.com/answer/f2"),
                    answer_item("https://www.zhihu.com/answer/f3"),
                ]
            },
        )

    result = main(
        ["--keyword", "冷暴力", "--output", str(output)],
        http_get=fake_get,
    )

    assert result == 0
    assert SEARCH_FALLBACK_MESSAGE in capsys.readouterr().err
    assert len(json.loads(output.read_text(encoding="utf-8"))) == 3
    answer_calls = [call for call in calls if call[0] == API_URL]
    assert answer_calls[0][1]["params"] == {"Limit": 5, "QuestionId": "999"}


@pytest.mark.parametrize("status", [403, 429])
def test_keyword_search_status_falls_back_to_question_id(
    tmp_path, monkeypatch, capsys, status
):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("ZHIHU_ACCESS_SECRET", "secret")
    monkeypatch.setenv("ZHIHU_QUESTION_ID", "999")
    output = tmp_path / "out.json"

    def fake_get(url, **kwargs):
        if url == SEARCH_URL:
            return FakeResponse(status, {})
        return FakeResponse(
            200, {"Items": [answer_item("https://www.zhihu.com/answer/f1")]}
        )

    result = main(
        ["--keyword", "冷暴力", "--output", str(output)],
        http_get=fake_get,
    )

    captured = capsys.readouterr()
    assert result == 0
    assert SEARCH_FALLBACK_MESSAGE in captured.err
    assert len(json.loads(output.read_text(encoding="utf-8"))) == 1


def test_keyword_parse_failure_falls_back_to_question_id(
    tmp_path, monkeypatch, capsys
):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("ZHIHU_ACCESS_SECRET", "secret")
    monkeypatch.setenv("ZHIHU_QUESTION_ID", "999")
    output = tmp_path / "out.json"

    def fake_get(url, **kwargs):
        if url == SEARCH_URL:
            return FakeResponse(
                200, {"Items": [{"Url": "https://www.zhihu.com/not-a-question"}]}
            )
        return FakeResponse(
            200, {"Items": [answer_item("https://www.zhihu.com/answer/f1")]}
        )

    result = main(
        ["--keyword", "冷暴力", "--output", str(output)],
        http_get=fake_get,
    )

    assert result == 0
    assert SEARCH_FALLBACK_MESSAGE in capsys.readouterr().err
    assert len(json.loads(output.read_text(encoding="utf-8"))) == 1


def test_keyword_fallback_failure_keeps_existing_file(
    tmp_path, monkeypatch
):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("ZHIHU_ACCESS_SECRET", "secret")
    monkeypatch.setenv("ZHIHU_QUESTION_ID", "999")
    output = tmp_path / "anchor_library.json"
    output.write_text('[{"keep": true}]', encoding="utf-8")

    def fake_get(url, **kwargs):
        if url == SEARCH_URL:
            return FakeResponse(429, {})
        return FakeResponse(500, {})

    result = main(
        ["--keyword", "冷暴力", "--output", str(output)],
        http_get=fake_get,
    )

    assert result == 0
    assert output.read_text(encoding="utf-8") == '[{"keep": true}]'
