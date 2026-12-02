from __future__ import annotations

import json
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .analyze import analyze_documents
from .config import FIXTURE_PATH, ROOT
from .models import AnalyzeRequest, Document
from .zhihu_client import ZhihuAPIError, has_secret, hot_list, search_global, search_zhihu

app = FastAPI(title="对观", version="0.1.0")
STATIC = ROOT / "static"


def _load_fixtures() -> list[dict]:
    data = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    return data.get("topics") or []


def _fixture_topic(topic_id: str = "", query: str = "") -> dict | None:
    topics = _load_fixtures()
    if topic_id:
        for topic in topics:
            if topic["id"] == topic_id:
                return topic
    if query:
        for topic in topics:
            if query.strip() in topic["query"] or topic["query"] in query.strip():
                return topic
        # fuzzy: shared keywords
        qset = set(query)
        best, score = None, 0
        for topic in topics:
            overlap = len(set(topic["query"]) & qset)
            if overlap > score:
                best, score = topic, overlap
        if best and score >= 6:
            return best
    return None


@app.get("/api/health")
def health():
    return {
        "ok": True,
        "product": "对观",
        "zhihu_configured": has_secret(),
        "demo_topics": len(_load_fixtures()),
    }


@app.get("/api/demo-topics")
def demo_topics():
    return {
        "topics": [
            {"id": t["id"], "query": t["query"], "why": t.get("why", "")}
            for t in _load_fixtures()
        ]
    }


@app.get("/api/hot")
def hot():
    if not has_secret():
        return {
            "mode": "demo",
            "note": "未配置知乎 Access Secret，热榜接口不可用。下面是演示问题，可直接进入对照。",
            "items": [
                {"title": t["query"], "topic_id": t["id"], "excerpt": t.get("why", "")}
                for t in _load_fixtures()
            ],
        }
    try:
        items = hot_list(12)
    except ZhihuAPIError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return {"mode": "live", "note": "来自知乎开放平台热榜。", "items": items}


@app.post("/api/analyze")
def analyze(req: AnalyzeRequest):
    query = (req.query or "").strip()
    warnings: list[str] = []
    fixture = _fixture_topic(req.topic_id, query)

    use_live = req.mode == "live" or (req.mode == "auto" and has_secret() and not req.topic_id)
    if req.mode == "live" and not has_secret():
        raise HTTPException(status_code=400, detail="尚未配置 ZHIHU_ACCESS_SECRET，无法使用实时检索。请改用演示样本，或在服务器环境变量中配置密钥。")

    documents: list[Document] = []
    mode = "demo"
    mode_note = ""

    if use_live:
        mode = "live"
        mode_note = "已调用知乎搜索与全网搜索。请注意开放平台有调用次数上限，结果已在服务端去重。"
        q = query or (fixture["query"] if fixture else "")
        if not q:
            raise HTTPException(status_code=400, detail="请输入一个具体问题。")
        try:
            documents.extend(search_zhihu(q, 10))
        except ZhihuAPIError as exc:
            warnings.append(f"知乎搜索暂不可用：{exc}")
        try:
            documents.extend(search_global(q, 8))
        except ZhihuAPIError as exc:
            warnings.append(f"全网搜索暂不可用：{exc}")
        if not documents and fixture:
            warnings.append("实时检索没有返回可用材料，已回退到演示样本，便于继续完整体验。")
            documents = [Document(**item) for item in fixture["documents"]]
            mode = "demo"
            mode_note = "实时检索失败，当前展示的是演示样本，不是线上检索结果。"
        elif not documents:
            raise HTTPException(status_code=502, detail="开放平台没有返回可用材料。" + ("；".join(warnings)))
        query = q
    else:
        if not fixture:
            if has_secret() and query:
                # auto without topic: try live if no fixture match
                return analyze(AnalyzeRequest(query=query, mode="live"))
            if query and req.mode == "demo":
                fixture = _load_fixtures()[0]
                warnings.append(
                    f"演示模式没有与「{query}」完全对应的样本，已改用「{fixture['query']}」展示对照流程。下面不是针对你输入问题的检索结果。"
                )
            elif query:
                raise HTTPException(
                    status_code=404,
                    detail="当前未配置知乎 Access Secret，只能完整体验内置演示样本。请点选页面上的演示问题，或配置密钥后再对任意问题做实时对照。",
                )
            else:
                fixture = _load_fixtures()[0]
        documents = [Document(**item) for item in fixture["documents"]]
        query = fixture["query"]
        mode = "demo"
        mode_note = "当前为演示样本：文本由项目编写，用于展示对照流程，不是知乎或第三方网站的原文抓取。"

    # de-duplicate by title+excerpt
    seen = set()
    unique: list[Document] = []
    for doc in documents:
        key = (doc.title.strip(), doc.excerpt[:80])
        if key in seen:
            continue
        seen.add(key)
        unique.append(doc)

    return analyze_documents(query, unique, mode, mode_note, warnings)


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
