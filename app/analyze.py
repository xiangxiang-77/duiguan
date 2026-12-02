"""Cluster community and web excerpts into contrasting viewpoints.

The default path is deterministic and runs without any paid key.
Optional Zhihu 直答 or an OpenAI-compatible model can refine names and briefing.
"""

from __future__ import annotations

import json
import re
from collections import defaultdict

from .config import OPENAI_API_KEY, OPENAI_BASE_URL, OPENAI_MODEL, ZHIHU_USE_ZHIDA
from .models import (
    AnalyzeResult,
    Document,
    Evidence,
    PathStep,
    Tension,
    Viewpoint,
)

# Lightweight cue lexicons for Chinese opinion splitting. Not a classifier of truth.
CAMP_CUES: list[tuple[str, tuple[str, ...]]] = [
    (
        "先实践",
        ("先就业", "先工作", "先上手", "项目经历", "业务能力", "不如先", "先入行", "实践"),
    ),
    (
        "先深造",
        ("先考研", "读研", "学历门槛", "研究生", "院校背景", "再就业", "学术", "科研"),
    ),
    (
        "看条件",
        ("取决于", "因人而异", "分情况", "看目标", "不是单选题", "匹配", "路径", "具体问题"),
    ),
    (
        "岗位会变",
        ("会被取代", "岗位变少", "初级开发", "重复劳动", "效率提升", "淘汰", "危机"),
    ),
    (
        "岗位升级",
        ("不会取代", "要求变高", "会用工具的人", "杠杆", "协作", "新分工", "更需要"),
    ),
    (
        "去湾区",
        ("大湾区", "深圳", "广州", "机会多", "产业密", "薪资", "跳槽"),
    ),
    (
        "慎重前往",
        ("压力大", "房租", "内卷", "不一定适合", "二三线", "生活成本", "慎重"),
    ),
]


def _tokens(text: str) -> set[str]:
    words = re.findall(r"[\u4e00-\u9fff]{2,}|[A-Za-z][A-Za-z0-9+.#-]{1,}", text.lower())
    stop = {"这个", "一个", "我们", "他们", "以及", "如果", "还是", "不是", "可以", "需要", "因为", "所以", "问题", "回答"}
    return {w for w in words if w not in stop}


def _score_camps(text: str) -> dict[str, int]:
    scores: dict[str, int] = defaultdict(int)
    for name, cues in CAMP_CUES:
        for cue in cues:
            if cue.lower() in text.lower():
                scores[name] += 2 if len(cue) >= 3 else 1
    return dict(scores)


def _pick_quote(doc: Document, limit: int = 90) -> str:
    text = (doc.excerpt or doc.title).replace("\n", " ").strip()
    sentences = re.split(r"(?<=[。！？.!?])\s*", text)
    sentences = [s.strip() for s in sentences if 8 <= len(s.strip()) <= 160]
    if not sentences:
        return text[:limit]
    return sentences[0][:limit]


def _cluster(documents: list[Document]) -> list[tuple[str, list[Document], dict[str, int]]]:
    buckets: dict[str, list[Document]] = defaultdict(list)
    bucket_scores: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    leftovers: list[Document] = []
    for doc in documents:
        text = f"{doc.title} {doc.excerpt}"
        scores = _score_camps(text)
        if scores:
            name = max(scores, key=scores.get)
            buckets[name].append(doc)
            for k, v in scores.items():
                bucket_scores[name][k] += v
        else:
            leftovers.append(doc)

    # Merge leftovers into the most lexically similar bucket, or a residual camp.
    if leftovers:
        if buckets:
            for doc in leftovers:
                toks = _tokens(f"{doc.title} {doc.excerpt}")
                best, best_score = None, -1
                for name, docs in buckets.items():
                    pool = _tokens(" ".join(d.title + " " + d.excerpt for d in docs))
                    score = len(toks & pool)
                    if score > best_score:
                        best, best_score = name, score
                buckets[best or "补充观察"].append(doc)
        else:
            buckets["主要讨论"] = leftovers

    # Drop tiny buckets into the largest if we have too many.
    ordered = sorted(buckets.items(), key=lambda kv: -len(kv[1]))
    if len(ordered) > 4:
        keep, rest = ordered[:4], ordered[4:]
        main_name = keep[0][0]
        for name, docs in rest:
            buckets[main_name].extend(docs)
            del buckets[name]
    return [(name, docs, dict(bucket_scores.get(name, {}))) for name, docs in buckets.items() if docs]


SUMMARIES = {
    "先实践": "主张先进入真实业务，用项目经历和反馈再决定要不要深造。",
    "先深造": "主张先补学历或研究训练，认为门槛和方向决定了起步位置。",
    "看条件": "反对一刀切，强调目标城市、岗位类型和个人约束条件。",
    "岗位会变": "担心重复性初级工作会被工具压缩，强调危机和转型。",
    "岗位升级": "认为工具提高下限，真正被取代的是不会使用工具的工作方式。",
    "去湾区": "看重大湾区的产业密度、薪酬与流动机会。",
    "慎重前往": "提醒生活成本、节奏和匹配度，不一定所有人都该去。",
    "主要讨论": "材料尚未形成鲜明对立，先按主题归纳现有说法。",
    "补充观察": "未能归入主对立面的补充材料。",
}


def _heuristic_briefing(query: str, viewpoints: list[Viewpoint], tensions: list[Tension]) -> str:
    if not viewpoints:
        return "目前收集到的材料还不够形成对照。可以换一个更具体的问题，或接入知乎开放平台后再试。"
    names = "、".join(v.name for v in viewpoints)
    tension_txt = tensions[0].note if tensions else "各说法的前提条件并不相同。"
    return (
        f"围绕「{query}」，现有材料至少能分出 {len(viewpoints)} 种立场：{names}。"
        f"{tension_txt}"
        "对观不会把这些立场合成一句“都可以”，而是把各自的证据和适用条件摊开，便于继续追问。"
    )


def _tensions(viewpoints: list[Viewpoint]) -> list[Tension]:
    if len(viewpoints) < 2:
        return []
    pairs = []
    for i, a in enumerate(viewpoints):
        for b in viewpoints[i + 1 :]:
            pairs.append(
                Tension(
                    topic="适用条件是否相同",
                    left=a.name,
                    right=b.name,
                    note=(
                    f"「{a.name}」{a.summary.rstrip('。')}。"
                    f"「{b.name}」则{b.summary.rstrip('。')}。"
                    "二者的前提往往不可互换。"
                ),
                )
            )
    return pairs[:3]


def _learning_path(documents: list[Document], viewpoints: list[Viewpoint]) -> list[PathStep]:
    steps: list[PathStep] = []
    # Start with the most evidenced camps, then a dissenting or web source.
    for idx, vp in enumerate(viewpoints[:3], start=1):
        ev = vp.evidence[0] if vp.evidence else None
        steps.append(
            PathStep(
                order=idx,
                title=f"先读「{vp.name}」的代表性材料",
                why=vp.summary,
                document_id=ev.document_id if ev else "",
                url=ev.url if ev else "",
            )
        )
    web_docs = [d for d in documents if d.source == "web"]
    if web_docs:
        d = web_docs[0]
        steps.append(
            PathStep(
                order=len(steps) + 1,
                title="对照一条站外来源",
                why="把社区经验放到机构、报道或官方表述旁边，检查是否只在知乎语境里成立。",
                document_id=d.id,
                url=d.url,
            )
        )
    return steps


def analyze_documents(query: str, documents: list[Document], mode: str, mode_note: str, warnings: list[str]) -> AnalyzeResult:
    clusters = _cluster(documents)
    viewpoints: list[Viewpoint] = []
    total = max(len(documents), 1)
    for i, (name, docs, _scores) in enumerate(clusters, start=1):
        evidence = [
            Evidence(
                document_id=doc.id,
                quote=_pick_quote(doc),
                source=doc.source,
                author=doc.author,
                title=doc.title,
                url=doc.url,
            )
            for doc in docs[:4]
        ]
        viewpoints.append(
            Viewpoint(
                id=f"v{i}",
                name=name,
                summary=SUMMARIES.get(name, "这一组材料共享相近的判断或前提。"),
                stance=name,
                support_weight=round(len(docs) / total, 3),
                evidence=evidence,
            )
        )
    viewpoints.sort(key=lambda v: -v.support_weight)
    tensions = _tensions(viewpoints)
    briefing = _heuristic_briefing(query, viewpoints, tensions)
    refined = _maybe_refine(query, documents, viewpoints, briefing)
    if refined:
        briefing = refined.get("briefing") or briefing
        if refined.get("open_questions"):
            open_questions = refined["open_questions"]
        else:
            open_questions = _default_questions(viewpoints)
        if refined.get("viewpoints"):
            name_map = {item["id"]: item for item in refined["viewpoints"] if "id" in item}
            for vp in viewpoints:
                extra = name_map.get(vp.id)
                if extra:
                    vp.name = extra.get("name") or vp.name
                    vp.summary = extra.get("summary") or vp.summary
    else:
        open_questions = _default_questions(viewpoints)

    stats = {
        "documents": len(documents),
        "zhihu": sum(1 for d in documents if d.source == "zhihu"),
        "web": sum(1 for d in documents if d.source == "web"),
        "fixture": sum(1 for d in documents if d.source == "fixture"),
        "viewpoints": len(viewpoints),
    }
    return AnalyzeResult(
        query=query,
        mode=mode,  # type: ignore[arg-type]
        mode_note=mode_note,
        warnings=warnings,
        briefing=briefing,
        open_questions=open_questions,
        viewpoints=viewpoints,
        tensions=tensions,
        learning_path=_learning_path(documents, viewpoints),
        documents=documents,
        stats=stats,
    )


def _default_questions(viewpoints: list[Viewpoint]) -> list[str]:
    if len(viewpoints) < 2:
        return ["还缺哪一类来源，才能判断这些说法是普遍经验还是个例？"]
    return [
        f"「{viewpoints[0].name}」成立的前提，在什么情况下会失效？",
        f"「{viewpoints[1].name}」引用的证据，是否只适用于特定城市或岗位？",
        "有没有同时被社区高赞、又被站外来源支持或反驳的关键事实？",
    ]


def _maybe_refine(query: str, documents: list[Document], viewpoints: list[Viewpoint], briefing: str) -> dict | None:
    payload = {
        "query": query,
        "briefing": briefing,
        "viewpoints": [{"id": v.id, "name": v.name, "summary": v.summary} for v in viewpoints],
        "snippets": [
            {"id": d.id, "source": d.source, "title": d.title, "excerpt": d.excerpt[:240]}
            for d in documents[:12]
        ],
    }
    prompt = (
        "你在帮助一个观点对照产品做归纳。不要和稀泥，不要给出唯一正确答案。"
        "根据材料，用 JSON 返回：briefing（不超过 120 字）、"
        "viewpoints（数组，含 id、name、summary）、open_questions（3 条）。"
        "name 要像立场名称，不要写成文章标题。只返回 JSON。\n"
        + json.dumps(payload, ensure_ascii=False)
    )
    text = ""
    try:
        if ZHIHU_USE_ZHIDA:
            from .zhihu_client import zhida_complete

            text = zhida_complete(prompt)
        elif OPENAI_API_KEY:
            text = _openai_complete(prompt)
    except Exception:
        return None
    if not text:
        return None
    return _extract_json(text)


def _openai_complete(prompt: str) -> str:
    import json as jsonlib
    from urllib.request import Request, urlopen

    body = jsonlib.dumps(
        {
            "model": OPENAI_MODEL,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.3,
        }
    ).encode("utf-8")
    req = Request(
        f"{OPENAI_BASE_URL}/chat/completions",
        data=body,
        headers={
            "Authorization": f"Bearer {OPENAI_API_KEY}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with urlopen(req, timeout=40) as resp:
        payload = jsonlib.loads(resp.read().decode("utf-8"))
    return payload["choices"][0]["message"]["content"]


def _extract_json(text: str) -> dict | None:
    text = text.strip()
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        data = json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None
