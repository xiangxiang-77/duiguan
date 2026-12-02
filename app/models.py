from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


SourceKind = Literal["zhihu", "web", "fixture"]


class Document(BaseModel):
    id: str
    title: str
    excerpt: str
    url: str = ""
    source: SourceKind = "fixture"
    author: str = ""
    badge: str = ""
    vote_up: int = 0
    comments: int = 0
    published_at: str = ""


class Evidence(BaseModel):
    document_id: str
    quote: str
    source: SourceKind
    author: str = ""
    title: str = ""
    url: str = ""


class Viewpoint(BaseModel):
    id: str
    name: str
    summary: str
    stance: str = ""
    support_weight: float = 0
    evidence: list[Evidence] = Field(default_factory=list)


class Tension(BaseModel):
    topic: str
    left: str
    right: str
    note: str


class PathStep(BaseModel):
    order: int
    title: str
    why: str
    document_id: str = ""
    url: str = ""


class AnalyzeRequest(BaseModel):
    query: str = ""
    topic_id: str = ""
    mode: Literal["auto", "demo", "live"] = "auto"


class AnalyzeResult(BaseModel):
    query: str
    mode: Literal["demo", "live"]
    mode_note: str
    warnings: list[str] = Field(default_factory=list)
    briefing: str
    open_questions: list[str] = Field(default_factory=list)
    viewpoints: list[Viewpoint]
    tensions: list[Tension]
    learning_path: list[PathStep]
    documents: list[Document]
    stats: dict[str, int] = Field(default_factory=dict)
