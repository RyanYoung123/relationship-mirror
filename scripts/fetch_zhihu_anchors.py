"""从知乎开放平台拉取锚点数据（离线脚本）。

只在开发者显式运行时访问知乎 API；FastAPI 运行时不导入本模块。
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import requests

API_URL = "https://developer.zhihu.com/api/v1/content/question_answers"
SEARCH_URL = "https://developer.zhihu.com/api/v1/content/zhihu_search"
DEFAULT_OUTPUT = Path(__file__).resolve().parents[1] / "data" / "anchor_library.json"
MAX_CONTENT_CHARS = 300
PAGE_LIMIT = 5
SEARCH_LIMIT = 5
MAX_QUESTION_IDS = 3

MISSING_SECRET_MESSAGE = (
    "[错误] 缺失 ZHIHU_ACCESS_SECRET 环境变量，无法请求知乎 API。"
)
MISSING_TARGET_MESSAGE = (
    "[错误] 缺失目标问题链接/问题 ID/关键词，请通过 --question-url、"
    "--question-id 或 --keyword 提供。"
)
AUTH_ERROR_MESSAGE = "API Key 无效或额度耗尽"
RATE_LIMIT_MESSAGE = (
    "[警告] API 调用受限，请检查额度。将使用本地已有的数据文件。"
)
SSL_ERROR_MESSAGE = (
    "[错误] SSL 证书校验失败；本地测试可加 --insecure 关闭校验。"
)
FALLBACK_MESSAGE = "[警告] 无法获取知乎数据，将使用本地已有的数据文件。"
SEARCH_FALLBACK_MESSAGE = (
    "[警告] 搜索失败，回退到 ZHIHU_QUESTION_ID 直接拉取。"
)
SEARCH_NO_FALLBACK_MESSAGE = (
    "[警告] 搜索失败且未配置 ZHIHU_QUESTION_ID，将使用本地已有的数据文件。"
)

QUESTION_ID_PATTERN = re.compile(r"question/(\d+)/answer")

HttpGet = Callable[..., requests.Response]


def read_setting(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if value:
        return value

    env_path = Path(".env")
    if not env_path.exists():
        return ""
    for line in env_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, raw = stripped.split("=", 1)
        if key.strip() == name:
            return raw.strip().strip('"').strip("'")
    return ""


def auth_headers(secret: str) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {secret}",
        "X-Request-Timestamp": str(int(time.time())),
    }


def strip_html(content: str, limit: int = MAX_CONTENT_CHARS) -> str:
    return re.sub(r"<[^>]+>", "", content or "")[:limit]


def build_records(payload: Any) -> list[dict[str, Any]]:
    if not isinstance(payload, dict):
        return []
    items = payload.get("Data")
    if not isinstance(items, list):
        items = payload.get("Items")
    if not isinstance(items, list):
        return []

    records: list[dict[str, Any]] = []
    for item in items[:3]:
        if not isinstance(item, dict):
            continue
        author = item.get("Author")
        author_name = str(author.get("Name") or "") if isinstance(author, dict) else ""
        records.append(
            {
                "author_name": author_name,
                "post_url": str(item.get("Url") or ""),
                "content": strip_html(str(item.get("Content") or "")),
                "is_consult_open": False,
                "consult_url": "",
            }
        )
    return records


def parse_question_ids(payload: Any) -> list[str]:
    if not isinstance(payload, dict):
        return []
    items = payload.get("Items")
    if not isinstance(items, list):
        return []

    question_ids: list[str] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        match = QUESTION_ID_PATTERN.search(str(item.get("Url") or ""))
        if not match:
            continue
        question_id = match.group(1)
        if question_id in question_ids:
            continue
        question_ids.append(question_id)
        if len(question_ids) >= MAX_QUESTION_IDS:
            break
    return question_ids


def write_atomic(path: Path, records: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    try:
        temporary.write_text(
            json.dumps(records, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def _report_status(status: int) -> int | None:
    if status in (401, 403):
        print(AUTH_ERROR_MESSAGE, file=sys.stderr)
        return 0
    if status == 429:
        print(RATE_LIMIT_MESSAGE, file=sys.stderr)
        return 0
    if status >= 400:
        print(FALLBACK_MESSAGE, file=sys.stderr)
        return 0
    return None


def request_answers(
    *,
    secret: str,
    question_url: str | None,
    question_id: str | None,
    http_get: HttpGet,
    verify: bool,
) -> tuple[int, Any]:
    params: dict[str, Any] = {"Limit": PAGE_LIMIT}
    if question_id:
        params["QuestionId"] = question_id
    elif question_url:
        params["QuestionUrl"] = question_url

    response = http_get(
        API_URL,
        params=params,
        headers=auth_headers(secret),
        timeout=20,
        verify=verify,
    )
    if response.status_code >= 400:
        return response.status_code, None
    try:
        return response.status_code, response.json()
    except ValueError:
        return response.status_code, None


def zhihu_search(
    keyword: str,
    *,
    secret: str,
    http_get: HttpGet = requests.get,
    verify: bool = True,
) -> tuple[int, list[str]]:
    response = http_get(
        SEARCH_URL,
        params={"Query": keyword, "Count": SEARCH_LIMIT},
        headers=auth_headers(secret),
        timeout=20,
        verify=verify,
    )
    if response.status_code >= 400:
        return response.status_code, []
    try:
        payload = response.json()
    except ValueError:
        return response.status_code, []
    return response.status_code, parse_question_ids(payload)


def _write_records(output: Path, records: list[dict[str, Any]]) -> int:
    if not records:
        print(FALLBACK_MESSAGE, file=sys.stderr)
        return 0
    write_atomic(output, records)
    print("生成成功")
    return 0


def fetch(
    *,
    secret: str,
    question_url: str | None,
    question_id: str | None,
    output: Path,
    verify: bool = True,
    http_get: HttpGet = requests.get,
) -> int:
    try:
        status, payload = request_answers(
            secret=secret,
            question_url=question_url,
            question_id=question_id,
            http_get=http_get,
            verify=verify,
        )
    except requests.exceptions.SSLError:
        print(SSL_ERROR_MESSAGE, file=sys.stderr)
        return 1
    except requests.RequestException:
        print(FALLBACK_MESSAGE, file=sys.stderr)
        return 0

    failure = _report_status(status)
    if failure is not None:
        return failure
    return _write_records(output, build_records(payload))


def _fallback_to_question_id(
    *,
    fallback_question_id: str | None,
    secret: str,
    output: Path,
    verify: bool,
    http_get: HttpGet,
) -> int:
    if not fallback_question_id:
        print(SEARCH_NO_FALLBACK_MESSAGE, file=sys.stderr)
        return 0
    print(SEARCH_FALLBACK_MESSAGE, file=sys.stderr)
    return fetch(
        secret=secret,
        question_url=None,
        question_id=fallback_question_id,
        output=output,
        verify=verify,
        http_get=http_get,
    )


def fetch_by_keyword(
    *,
    keyword: str,
    secret: str,
    output: Path,
    fallback_question_id: str | None = None,
    verify: bool = True,
    http_get: HttpGet = requests.get,
) -> int:
    try:
        status, question_ids = zhihu_search(
            keyword, secret=secret, http_get=http_get, verify=verify
        )
    except requests.exceptions.SSLError:
        print(SSL_ERROR_MESSAGE, file=sys.stderr)
        return _fallback_to_question_id(
            fallback_question_id=fallback_question_id,
            secret=secret,
            output=output,
            verify=verify,
            http_get=http_get,
        )
    except requests.RequestException:
        print(FALLBACK_MESSAGE, file=sys.stderr)
        return _fallback_to_question_id(
            fallback_question_id=fallback_question_id,
            secret=secret,
            output=output,
            verify=verify,
            http_get=http_get,
        )

    if status >= 400:
        _report_status(status)
        return _fallback_to_question_id(
            fallback_question_id=fallback_question_id,
            secret=secret,
            output=output,
            verify=verify,
            http_get=http_get,
        )
    if not question_ids:
        return _fallback_to_question_id(
            fallback_question_id=fallback_question_id,
            secret=secret,
            output=output,
            verify=verify,
            http_get=http_get,
        )

    records: list[dict[str, Any]] = []
    seen_urls: set[str] = set()

    for question_id in question_ids:
        try:
            answer_status, payload = request_answers(
                secret=secret,
                question_url=f"https://www.zhihu.com/question/{question_id}",
                question_id=None,
                http_get=http_get,
                verify=verify,
            )
        except (requests.exceptions.SSLError, requests.RequestException):
            continue
        if answer_status >= 400:
            continue

        for record in build_records(payload):
            post_url = record["post_url"]
            if post_url in seen_urls:
                continue
            seen_urls.add(post_url)
            records.append(record)
            if len(records) >= 3:
                return _write_records(output, records)

    return _write_records(output, records)


def main(
    argv: list[str] | None = None,
    *,
    http_get: HttpGet = requests.get,
) -> int:
    parser = argparse.ArgumentParser(
        description="从知乎开放平台拉取锚点数据到 data/anchor_library.json"
    )
    target = parser.add_argument_group("target")
    target.add_argument(
        "--question-url",
        default=None,
        help="目标知乎问题链接；也可通过 ZHIHU_QUESTION_URL 提供",
    )
    target.add_argument(
        "--question-id",
        default=None,
        help="目标知乎问题 ID；也可通过 ZHIHU_QUESTION_ID 提供",
    )
    target.add_argument(
        "--keyword",
        default=None,
        help="关系关键词；先搜索发现 Question ID，再拉取回答",
    )
    parser.add_argument(
        "--insecure",
        action="store_true",
        help="仅供本地测试：关闭 SSL 证书校验（verify=False）",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="输出文件路径（默认 data/anchor_library.json）",
    )
    args = parser.parse_args(argv)

    if args.keyword and (args.question_id or args.question_url):
        parser.error("--keyword 不能与 --question-id 或 --question-url 同时使用")

    secret = read_setting("ZHIHU_ACCESS_SECRET")
    if not secret:
        print(MISSING_SECRET_MESSAGE, file=sys.stderr)
        return 2

    if args.keyword:
        return fetch_by_keyword(
            keyword=args.keyword,
            secret=secret,
            output=args.output,
            fallback_question_id=read_setting("ZHIHU_QUESTION_ID"),
            verify=not args.insecure,
            http_get=http_get,
        )

    question_id = args.question_id or read_setting("ZHIHU_QUESTION_ID")
    question_url = args.question_url or read_setting("ZHIHU_QUESTION_URL")
    if not question_id and not question_url:
        print(MISSING_TARGET_MESSAGE, file=sys.stderr)
        return 2

    return fetch(
        secret=secret,
        question_url=question_url,
        question_id=question_id,
        output=args.output,
        verify=not args.insecure,
        http_get=http_get,
    )


if __name__ == "__main__":
    raise SystemExit(main())
