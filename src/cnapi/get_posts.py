"""Feed poller — step 1 of the pipeline.

Live: GET /2/notes/search/posts_eligible_for_notes via OAuth 2.0
User Context (src/cnapi/x_client.py). Apps created on or after
2026-12-01 do not get OAuth 1.0a, so the old xurl / OAuth1 flow
is retired. The App must also be attached to a Project in the
Developer Portal, otherwise X returns 403 client-not-enrolled.
Dry-run / no credentials: reads a local JSON feed file instead,
so the pipeline can be tested with no keys and no network call to X.

The API returns posts people have requested notes on, with any
quoted / replied-to posts. This module normalises them to Post.
"""
from __future__ import annotations

import json

from ..config import Config
from ..data_models import Post
from .x_client import call_x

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
    """Live fetch via OAuth 2.0. Raises a clear error if auth is missing.

    This is intentionally NOT called in dry-run mode.
    """
    data = call_x(
        config,
        "GET",
        FEED_ENDPOINT,
        params={
            "tweet.fields": "possibly_sensitive",
            "max_results": max(1, min(limit, 200)),
        },
    )
    items = data.get("data", []) if isinstance(data, dict) else []
    return _posts_from_json(items)
