"""Feed poller — step 1 of the pipeline.

Live: GET /2/notes/search/posts_eligible_for_notes via xurl
(the official starter's transport; OAuth1, so it uses the four
X_* env vars through xurl's stored auth, never in code).
Dry-run / no credentials: reads a local JSON feed file instead,
so the pipeline can be tested with no keys and no network call to X.

The API returns posts people have requested notes on, with any
quoted / replied-to posts. This module normalises them to Post.
"""
from __future__ import annotations

import json
import subprocess

from ..config import Config
from ..data_models import Post

FEED_ENDPOINT = "/2/notes/search/posts_eligible_for_notes"


def _posts_from_json(items: list[dict]) -> list[Post]:
    posts: list[Post] = []
    for item in items:
        # The API nests the post under "post" in some responses; accept
        # both a bare post dict and a {"post": {...}} wrapper.
        raw = item.get("post", item) if isinstance(item, dict) else {}
        if not isinstance(raw, dict):
            continue
        tweet_fields = raw.get("tweet_fields", {}) or {}
        posts.append(
            Post(
                post_id=str(
                    raw.get("id") or raw.get("post_id") or ""
                ),
                text=str(raw.get("text", "")),
                author_handle=str(
                    raw.get("author_handle")
                    or raw.get("author", {}).get("username", "")
                    if isinstance(raw.get("author"), dict)
                    else raw.get("author_handle", "")
                ),
                possibly_sensitive=bool(
                    raw.get("possibly_sensitive")
                    or tweet_fields.get("possibly_sensitive")
                ),
                has_media=bool(raw.get("has_media") or raw.get("media")),
                quoted_text=str(raw.get("quoted_text", "")),
                lang=str(raw.get("lang", "en")),
            )
        )
    return [p for p in posts if p.post_id]


def load_feed_from_file(path: str) -> list[Post]:
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    items = data if isinstance(data, list) else data.get("posts", [])
    return _posts_from_json(items)


def fetch_eligible_posts(config: Config, limit: int = 200) -> list[Post]:
    """Live fetch via xurl. Raises a clear error if xurl / auth is missing.

    This is intentionally NOT called in dry-run mode.
    """
    cmd = [
        "xurl",
        "get",
        FEED_ENDPOINT,
        "--params",
        f"tweet.fields=possibly_sensitive&max_results={max(1, min(limit, 200))}",
    ]
    try:
        proc = subprocess.run(
            cmd, capture_output=True, text=True, timeout=60, check=False
        )
    except FileNotFoundError as exc:
        raise RuntimeError(
            "xurl is not installed. Install it per the README "
            "(brew / npm / curl installer), then run "
            "`xurl auth oauth1 ...` with your X keys."
        ) from exc
    if proc.returncode != 0:
        raise RuntimeError(f"xurl failed: {proc.stderr.strip()[:500]}")
    try:
        data = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError("xurl returned non-JSON output") from exc
    items = data.get("data", []) if isinstance(data, dict) else []
    return _posts_from_json(items)
