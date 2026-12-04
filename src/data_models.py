"""Pydantic models for posts, research results and notes."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class Post(BaseModel):
    """One post from the AI Note Writer feed.

    Mirrors the fields the official API returns for
    GET /2/notes/search/posts_eligible_for_notes, plus the
    possibly_sensitive flag the official guide says to use to skip
    adult/graphic content.
    """

    post_id: str
    text: str = ""
    author_handle: str = ""
    possibly_sensitive: bool = False
    has_media: bool = False
    # Optional quoted / replied-to post text, when the API provides it.
    quoted_text: str = ""
    lang: str = "en"


class Source(BaseModel):
    url: str
    title: str = ""


class ResearchResult(BaseModel):
    post_id: str
    # What the post claims, in neutral terms.
    claims: list[str] = Field(default_factory=list)
    sources: list[Source] = Field(default_factory=list)
    # Short factual summary the writer can cite.
    evidence_summary: str = ""
    # True only when sources actually support / contradict a claim.
    has_verifiable_evidence: bool = False
    # True in dry-run / no-key mode: result is a stub, not real research.
    stub: bool = False


class Note(BaseModel):
    post_id: str
    text: str
    sources: list[Source] = Field(default_factory=list)
    decision: Literal["WRITE NOTE", "NO NOTE NEEDED", "NOT ENOUGH EVIDENCE"] = (
        "WRITE NOTE"
    )
    # 0.0-1.0 estimate that raters across viewpoints will find it helpful.
    helpfulness_estimate: float = 0.0


class SubmissionRecord(BaseModel):
    post_id: str
    note_text: str
    mode: Literal["dry-run", "test", "live"]
    submitted: bool = False
    note_id: str | None = None
    error: str | None = None
