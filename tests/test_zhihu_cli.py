"""Official Zhihu CLI runner: argv construction, timeout, and safe failures."""

import json
import subprocess

import pytest

from mirror_api.zhihu_cli import ZhihuCLIClient, ZhihuCLIError, ZhihuCLITimeout

EXE = r"C:\Users\luffy\AppData\Local\ZhihuCLI\current\zhihu-cli.exe"


def client(**kwargs) -> ZhihuCLIClient:
    kwargs.setdefault("env", {})
    kwargs.setdefault("executable", EXE)
    return ZhihuCLIClient(**kwargs)


def test_builds_exe_subcommand_query_and_count():
    argv = client(count=5).build_argv("冷暴力")

    assert argv == [EXE, "search", "zhihu", "--query", "冷暴力", "--count", "5"]


def test_keyword_with_spaces_stays_one_argv_element():
    argv = client().build_argv("职场 冲突")

    assert argv.count("职场 冲突") == 1
    assert "--query" in argv


def test_executable_reads_from_env():
    runner = ZhihuCLIClient(env={"ZHIHU_CLI_COMMAND": EXE})

    assert runner.build_argv("冷暴力")[0] == EXE


def test_empty_command_falls_back_to_zhihu_cli_and_warns(caplog):
    with caplog.at_level("WARNING", logger="mirror_api.zhihu_cli"):
        runner = ZhihuCLIClient(env={})

    assert runner.build_argv("冷暴力")[0] == "zhihu-cli"
    assert "ZHIHU_CLI_COMMAND" in caplog.text


def test_count_defaults_to_five():
    assert client().build_argv("冷暴力")[-1] == "5"


@pytest.mark.parametrize("count", [1, 5, 10])
def test_count_accepts_one_to_ten(count: int):
    assert client().build_argv("冷暴力", count=count)[-1] == str(count)


@pytest.mark.parametrize("count", [0, 11])
def test_count_out_of_range_is_rejected(count: int):
    with pytest.raises(ValueError):
        client().build_argv("冷暴力", count=count)


def test_search_uses_argv_shell_false_and_timeout(monkeypatch):
    captured: dict[str, object] = {}

    def fake_run(argv, **kwargs):
        captured["argv"] = argv
        captured.update(kwargs)
        return subprocess.CompletedProcess(argv, 0, stdout="[]", stderr="")

    monkeypatch.setattr("mirror_api.zhihu_cli.subprocess.run", fake_run)

    result = client(timeout_seconds=3).search("冷暴力")

    assert result == []
    assert captured["argv"] == [EXE, "search", "zhihu", "--query", "冷暴力", "--count", "5"]
    assert captured["shell"] is False
    assert captured["timeout"] == 3
    assert captured["capture_output"] is True
    assert captured["text"] is True
    assert captured["encoding"] == "utf-8"
    assert captured["errors"] == "replace"
    assert captured["check"] is False


def test_search_parses_json(monkeypatch):
    payload = [{"author_name": "林一"}]

    def fake_run(argv, **kwargs):
        return subprocess.CompletedProcess(argv, 0, stdout=json.dumps(payload), stderr="")

    monkeypatch.setattr("mirror_api.zhihu_cli.subprocess.run", fake_run)

    assert client().search("冷暴力") == payload


def test_nonzero_exit_raises_without_leaking_output(monkeypatch):
    def fake_run(argv, **kwargs):
        return subprocess.CompletedProcess(
            argv, 2, stdout="机密关键词与正文", stderr="secret stack trace"
        )

    monkeypatch.setattr("mirror_api.zhihu_cli.subprocess.run", fake_run)

    with pytest.raises(ZhihuCLIError) as excinfo:
        client().search("冷暴力")

    message = str(excinfo.value)
    assert "机密关键词与正文" not in message
    assert "secret stack trace" not in message
    assert "冷暴力" not in message


def test_timeout_raises(monkeypatch):
    def fake_run(argv, **kwargs):
        raise subprocess.TimeoutExpired(argv, kwargs["timeout"])

    monkeypatch.setattr("mirror_api.zhihu_cli.subprocess.run", fake_run)

    with pytest.raises(ZhihuCLITimeout):
        client().search("冷暴力")


def test_missing_executable_raises(monkeypatch):
    def fake_run(argv, **kwargs):
        raise FileNotFoundError(argv[0])

    monkeypatch.setattr("mirror_api.zhihu_cli.subprocess.run", fake_run)

    with pytest.raises(ZhihuCLIError):
        client().search("冷暴力")


def test_invalid_json_raises(monkeypatch):
    def fake_run(argv, **kwargs):
        return subprocess.CompletedProcess(argv, 0, stdout="not json", stderr="")

    monkeypatch.setattr("mirror_api.zhihu_cli.subprocess.run", fake_run)

    with pytest.raises(ZhihuCLIError):
        client().search("冷暴力")
