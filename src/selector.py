"""Post selector — step 2 of the pipeline.

Drops posts that must never get a note, and scores the rest for
“does this post make a checkable claim that a note could help with?”

Rules taken from the official guide / contest rules:
- skip possibly_sensitive posts (adult/graphic content is not
  filtered from the feed, so the writer must filter it);
- skip empty / media-only posts (nothing checkable in text);
- skip posts already seen (state file), so we never write twice
  on the same post (one note per post).
"""
from __future__ import annotations

import re

from .data_models import Post

# Words that usually signal a verifiable factual claim (number, date,
# causal claim, quote, statistic). Heuristic only — the LLM in the
# researcher/writer makes the final WRITE / NO NOTE decision.
_CLAIM_HINTS = re.compile(
    r"\b(\d+%|\d+\s*(million|billion|thousand)|in \d{4}|study|"
    r"research|data|report|said|announced|banned|illegal|causes?|"
    r"proves?|shows?|percent|survey|election|vote|court|law)\b",
    re.IGNORECASE,
)
_OPINION_ONLY = re.compile(
    r"^(i think|i feel|imo|in my opinion|lol|haha|wow|amazing|love this)",
    re.IGNORECASE,
)


def should_skip(post: Post, seen_post_ids: set[str]) -> str | None:
    """Return a skip reason, or None if the post is eligible to consider."""
    if post.possibly_sensitive:
        return "possibly_sensitive"
    if post.post_id in seen_post_ids:
        return "already_seen"
    if not post.text.strip():
        return "empty_text"
    if len(post.text.strip()) < 20:
        return "too_short"
    return None


def score_post(post: Post) -> float:
    """0.0-1.0 helpfulness-potential score. Higher = more worth researching."""
    text = post.text.strip()
    score = 0.35  # base: it is in the eligible feed, someone requested a note
    if _CLAIM_HINTS.search(text):
        score += 0.30
    if re.search(r"\d", text):
        score += 0.10
    if post.quoted_text.strip():
        score += 0.10  # quoted / replied-to context often carries the claim
    if _OPINION_ONLY.search(text):
        score -= 0.25
    if post.has_media and not _CLAIM_HINTS.search(text):
        score -= 0.10  # media-only posts are harder to verify from text
    return max(0.0, min(1.0, score))


def select_posts(
    posts: list[Post], seen_post_ids: set[str], min_score: float = 0.5
) -> tuple[list[tuple[Post, float]], list[tuple[Post, str]]]:
    """Split posts into (selected, with score) and (skipped, with reason)."""
    selected: list[tuple[Post, float]] = []
    skipped: list[tuple[Post, str]] = []
    for post in posts:
        reason = should_skip(post, seen_post_ids)
        if reason:
            skipped.append((post, reason))
            continue
        score = score_post(post)
        if score < min_score:
            skipped.append((post, f"low_score={score:.2f}"))
        else:
            selected.append((post, score))
    # Most promising first, so a daily quota is spent on the best posts.
    selected.sort(key=lambda pair: pair[1], reverse=True)
    return selected, skipped
