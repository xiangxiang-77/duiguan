"""Official Zhihu Open Platform HTTP client. Secrets stay on the server."""

from __future__ import annotations

import time
from typing import Any
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
import json

from .config import ZHIHU_ACCESS_SECRET
from .models import Document

BASE = "https://developer.zhihu.com"


class ZhihuAPIError(RuntimeError):
    def __init__(self, message: str, code: int | None = None):
        super().__init__(message)
        self.code = code


def has_secret() -> bool:
    return bool(ZHIHU_ACCESS_SECRET)


def _headers() -> dict[str, str]:
    if not ZHIHU_ACCESS_SECRET:
        raise ZhihuAPIError("未配置 ZHIHU_ACCESS_SECRET")
    return {
        "Authorization": f"Bearer {ZHIHU_ACCESS_SECRET}",
        "X-Request-Timestamp": str(int(time.time())),
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": "Duiguan/0.1 (hackathon demo; server-side)",
    }


def _request(method: str, path: str, query: dict[str, Any] | None = None, body: dict | None = None) -> dict:
    url = BASE + path
    if query:
        url += "?" + urlencode({k: v for k, v in query.items() if v is not None and v != ""})
    data = None if body is None else json.dumps(body).encode("utf-8")
    req = Request(url, data=data, headers=_headers(), method=method)
    try:
        with urlopen(req, timeout=20) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:400]
        raise ZhihuAPIError(f"开放平台 HTTP {exc.code}: {detail}", exc.code) from exc
    except URLError as exc:
        raise ZhihuAPIError(f"开放平台无法连接: {exc.reason}") from exc
    try:
        payload = json.loads(raw) if raw else {}
    except json.JSONDecodeError as exc:
        raise ZhihuAPIError("开放平台返回了无法解析的内容") from exc
    if isinstance(payload, dict) and payload.get("Code") not in (None, 0, "0"):
        raise ZhihuAPIError(payload.get("Message") or f"开放平台错误码 {payload.get('Code')}", payload.get("Code"))
    return payload if isinstance(payload, dict) else {"Data": payload}


def _item_to_doc(item: dict, source: str, prefix: str, index: int) -> Document:
    content_id = str(item.get("ContentID") or item.get("Id") or index)
    excerpt = (item.get("ContentText") or item.get("Excerpt") or item.get("Summary") or "").strip()
    title = (item.get("Title") or item.get("QuestionTitle") or "未命名").strip()
    return Document(
        id=f"{prefix}-{content_id}",
        title=title,
        excerpt=excerpt[:800],
        url=item.get("Url") or "",
        source="zhihu" if source == "zhihu" else "web",
        author=item.get("AuthorName") or "",
        badge=item.get("AuthorBadgeText") or "",
        vote_up=int(item.get("VoteUpCount") or 0),
        comments=int(item.get("CommentCount") or 0),
    )


def search_zhihu(query: str, count: int = 10) -> list[Document]:
    payload = _request("GET", "/api/v1/content/zhihu_search", {"Query": query, "Count": min(count, 10)})
    items = (payload.get("Data") or {}).get("Items") or []
    return [_item_to_doc(item, "zhihu", "zh", i) for i, item in enumerate(items)]


def search_global(query: str, count: int = 10) -> list[Document]:
    payload = _request("GET", "/api/v1/content/global_search", {"Query": query, "Count": min(count, 20)})
    items = (payload.get("Data") or {}).get("Items") or []
    return [_item_to_doc(item, "web", "web", i) for i, item in enumerate(items)]


def hot_list(limit: int = 15) -> list[dict]:
    payload = _request("GET", "/api/v1/content/hot_list", {"Limit": min(limit, 30)})
    data = payload.get("Data")
    if isinstance(data, dict):
        items = data.get("Items") or data.get("Data") or []
    elif isinstance(data, list):
        items = data
    else:
        items = payload.get("Items") or []
    out = []
    for item in items:
        out.append({
            "title": item.get("Title") or item.get("DisplayTitle") or "",
            "url": item.get("Url") or "",
            "excerpt": item.get("Excerpt") or item.get("ContentText") or "",
        })
    return [x for x in out if x["title"]]


def zhida_complete(prompt: str, model: str = "zhida-fast-1p5") -> str:
    """Optional briefing helper. Uses the official 直答 chat completions API."""
    body = {
        "model": model,
        "stream": False,
        "messages": [{"role": "user", "content": prompt}],
    }
    # Official path from skill docs: /v1/chat/completions (not under /api)
    url = BASE + "/v1/chat/completions"
    data = json.dumps(body).encode("utf-8")
    req = Request(url, data=data, headers=_headers(), method="POST")
    try:
        with urlopen(req, timeout=40) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:400]
        raise ZhihuAPIError(f"直答 HTTP {exc.code}: {detail}", exc.code) from exc
    payload = json.loads(raw)
    choices = payload.get("choices") or []
    if not choices:
        raise ZhihuAPIError(payload.get("Message") or "直答未返回内容")
    message = choices[0].get("message") or {}
    return (message.get("content") or "").strip()
