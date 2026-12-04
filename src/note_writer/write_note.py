"""Note writer — step 4 of the pipeline.

Drafts a Community Note in a neutral, BRIDGING tone: it must address
the post's claims without opinion or speculation (that is what the
ClaimOpinion evaluator scores), must not read as harassment/abuse,
and must include at least one source URL that returns HTTP 200
(UrlValidity).

Bridging means: a reader who disagrees with the post AND a reader
who agrees with it can both find the note helpful, because it only
states what is documented, with a source. No "you're wrong", no
partisan framing, no loaded adjectives, no speculation about motive.

Length rule (official): a note is 1–280 characters, and URLs do not
count toward the 280. validate_note() enforces exactly that.

CRH strategy for a small model: the note's quality comes from
retrieval, not from the model's eloquence — 2 independent verified
sources agreeing > 1 source > 0 sources (never write on 0).
helpfulness_estimate reflects that: 0.85 with >=2 trusted sources,
0.70 with 1 trusted source, 0.0 with none.
"""
from __future__ import annotations

import re

from ..data_models import Note, Post, ResearchResult, Source
from ..retrieval import trust_score

MAX_NOTE_CHARS = 280
_URL_RE = re.compile(r"https?://[^\s\)\]]+")

# Phrases that push a note toward opinion / speculation / partisanship
# — the writer must not emit them. Safety net, not a substitute for
# a good prompt / verified sources.
_OPINION_MARKERS = re.compile(
    r"\b(i think|i believe|in my opinion|obviously|clearly (?:this is )?"
    r"(?:a lie|fake|stupid|terrible|amazing)|shame on|disgusting|"
    r"you'?re wrong|debunked|hoax|scam)\b",
    re.IGNORECASE,
)


def chars_excluding_urls(text: str) -> int:
    """Character count with URLs removed (URLs do not count)."""
    return len(_URL_RE.sub("", text).strip())


def validate_note(note: Note) -> list[str]:
    """Return a list of validation problems; empty means the note is OK."""
    problems: list[str] = []
    body = note.text.strip()
    if not body:
        problems.append("empty_note")
    if chars_excluding_urls(body) > MAX_NOTE_CHARS:
        problems.append(
            f"too_long:{chars_excluding_urls(body)}_chars_excl_urls"
        )
    if not note.sources and not _URL_RE.search(body):
        problems.append("missing_source_url")
    if _OPINION_MARKERS.search(body):
        problems.append("opinion_marker")
    return problems


def _dry_run_note(post: Post, research: ResearchResult) -> Note:
    """Deterministic dry-run draft (marked in the text, never submitted
    as a real note — live mode with Qwen3-32B + retrieval replaces this)."""
    source = research.sources[0] if research.sources else Source(
        url="https://example.com/dry-run-source"
    )
    body = (
        "Additional context: this claim has not been verified from a "
        "primary source in this dry-run. See the linked source for "
        "what is actually documented."
    )
    text = f"{body} {source.url}"
    return Note(
        post_id=post.post_id,
        text=text,
        sources=[source],
        decision="WRITE NOTE",
        helpfulness_estimate=0.5,
    )


def write_note(post: Post, research: ResearchResult) -> Note:
    """Decide and (if warranted) draft a note for one post.

    Decisions mirror the official starter:
    WRITE NOTE / NO NOTE NEEDED / NOT ENOUGH EVIDENCE.
    """
    if research.stub:
        note = _dry_run_note(post, research)
        note.helpfulness_estimate = 0.5
        return note

    if not research.has_verifiable_evidence or not research.sources:
        return Note(
            post_id=post.post_id,
            text="",
            sources=[],
            decision="NOT ENOUGH EVIDENCE",
            helpfulness_estimate=0.0,
        )
    if not research.claims:
        return Note(
            post_id=post.post_id,
            text="",
            sources=[],
            decision="NO NOTE NEEDED",
            helpfulness_estimate=0.0,
        )

    # Live path: compose a short, neutral, bridging note from verified
    # evidence. Prefer the most trusted source as the cited link.
    trusted = sorted(research.sources, key=lambda s: trust_score(s.url),
                     reverse=True)
    source = trusted[0]
    trusted_count = sum(1 for s in trusted if trust_score(s.url) >= 2)
    summary = research.evidence_summary.strip()
    if not summary:
        summary = "See the linked source for additional context."
    body = summary
    if chars_excluding_urls(body) > 240:
        body = body[:237].rsplit(" ", 1)[0] + "…"
    text = f"{body} {source.url}"
    # 2+ trusted independent sources agreeing = strongest CRH signal.
    estimate = 0.85 if trusted_count >= 2 else 0.70
    note = Note(
        post_id=post.post_id,
        text=text,
        sources=trusted,
        decision="WRITE NOTE",
        helpfulness_estimate=estimate,
    )
    if validate_note(note):
        return Note(
            post_id=post.post_id,
            text="",
            sources=[],
            decision="NOT ENOUGH EVIDENCE",
            helpfulness_estimate=0.0,
        )
    return note
