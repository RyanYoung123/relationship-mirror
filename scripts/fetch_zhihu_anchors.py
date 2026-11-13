"""从知乎开放平台拉取锚点数据（离线脚本）。

只在开发者显式运行时访问知乎 API；FastAPI 运行时不导入本模块。
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import requests

API_URL = "https://developer.zhihu.com/api/v1/content/question_answers"
DEFAULT_OUTPUT = Path(__file__).resolve().parents[1] / "data" / "anchor_library.json"
MAX_CONTENT_CHARS = 300
PAGE_LIMIT = 5

MISSING_SECRET_MESSAGE = (
    "[错误] 缺失 ZHIHU_ACCESS_SECRET 环境变量，无法请求知乎 API。"
)
MISSING_TARGET_MESSAGE = (
    "[错误] 缺失目标问题链接/问题 ID，请通过 --question-url、--question-id "
    "或环境变量提供。"
)
AUTH_ERROR_MESSAGE = "API Key 无效或额度耗尽"
RATE_LIMIT_MESSAGE = (
    "[警告] API 调用受限，请检查额度。将使用本地已有的数据文件。"
)
SSL_ERROR_MESSAGE = (
    "[错误] SSL 证书校验失败；本地测试可加 --insecure 关闭校验。"
)
FALLBACK_MESSAGE = "[警告] 无法获取知乎数据，将使用本地已有的数据文件。"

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


def fetch(
    *,
    secret: str,
    question_url: str | None,
    question_id: str | None,
    output: Path,
    verify: bool = True,
    http_get: HttpGet = requests.get,
) -> int:
    params: dict[str, Any] = {"Limit": PAGE_LIMIT}
    if question_id:
        params["QuestionId"] = question_id
    elif question_url:
        params["QuestionUrl"] = question_url

    try:
        response = http_get(
            API_URL,
            params=params,
            headers={"Authorization": f"Bearer {secret}"},
            timeout=20,
            verify=verify,
        )
    except requests.exceptions.SSLError:
        print(SSL_ERROR_MESSAGE, file=sys.stderr)
        return 1
    except requests.RequestException:
        print(FALLBACK_MESSAGE, file=sys.stderr)
        return 0

    if response.status_code in (401, 403):
        print(AUTH_ERROR_MESSAGE, file=sys.stderr)
        return 0
    if response.status_code == 429:
        print(RATE_LIMIT_MESSAGE, file=sys.stderr)
        return 0
    if response.status_code >= 400:
        print(FALLBACK_MESSAGE, file=sys.stderr)
        return 0

    try:
        payload = response.json()
    except ValueError:
        print(FALLBACK_MESSAGE, file=sys.stderr)
        return 0

    records = build_records(payload)
    if not records:
        print(FALLBACK_MESSAGE, file=sys.stderr)
        return 0

    write_atomic(output, records)
    print("生成成功")
    return 0


def main(
    argv: list[str] | None = None,
    *,
    http_get: HttpGet = requests.get,
) -> int:
    parser = argparse.ArgumentParser(
        description="从知乎开放平台拉取锚点数据到 data/anchor_library.json"
    )
    parser.add_argument(
        "--question-url",
        default=None,
        help="目标知乎问题链接；也可通过 ZHIHU_QUESTION_URL 提供",
    )
    parser.add_argument(
        "--question-id",
        default=None,
        help="目标知乎问题 ID；Demo 优先使用该参数，也可通过 ZHIHU_QUESTION_ID 提供",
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

    secret = read_setting("ZHIHU_ACCESS_SECRET")
    if not secret:
        print(MISSING_SECRET_MESSAGE, file=sys.stderr)
        return 2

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
