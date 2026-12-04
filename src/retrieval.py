"""Strong retrieval — compensating for a small (3B-active) model.

A 3B-active open-weight model is weaker than a frontier closed model at
raw knowledge, so this module does the heavy lifting BEFORE the LLM
sees the post:

1. X search — recent posts on the same claim (via X API v2 recent
   search when X_BEARER_TOKEN is set; otherwise skipped, not faked).
2. Open web search — Tavily when TAVILY_API_KEY is set, otherwise
   DuckDuckGo HTML search (no key needed). Returns URLs + snippets.
3. Source verification — every candidate URL is checked with a
   HEAD/GET request (must return HTTP 200, UrlValidity >=95% high
   is an admission requirement). Unreachable URLs are dropped.
4. Trust ranking — primary / wire / .gov / .edu / established
   outlets rank above blogs, forums and aggregators. A note needs
   at least one verified, trusted source; ideally two independent
   sources saying the same thing.

Retrieval APIs (web search, URL fetching) are explicitly allowed
for bonus teams in the official FAQ (Q7). General QA / deep-research
APIs that run a closed model behind the scenes are NOT used here.
"""
from __future__ import annotations

import re
import urllib.parse

from .data_models import Source

TRUSTED_DOMAINS = (
    # Wire / major outlets
    "reuters.com", "apnews.com", "bbc.com", "bbc.co.uk", "nytimes.com",
    "washingtonpost.com", "theguardian.com", "bloomberg.com",
    "wsj.com", "ft.com", "npr.org", "abcnews.go.com", "cbsnews.com",
    "nbcnews.com", "cnn.com", "aljazeera.com", "dw.com", "france24.com",
    # Fact-checkers
    "snopes.com", "factcheck.org", "politifact.com", "reuters.com/fact-check",
    # Official / academic
    ".gov", ".edu", "who.int", "cdc.gov", "nih.gov", "nasa.gov",
    "europa.eu", "un.org", "worldbank.org", "imf.org",
    # Reference
    "wikipedia.org", "britannica.com",
)

LOW_TRUST_HINTS = ("blogspot.", "wordpress.com", "medium.com", "reddit.com",
                   "quora.com", "tiktok.com", "facebook.com")


def _domain(url: str) -> str:
    try:
        return urllib.parse.urlparse(url).netloc.lower().removeprefix("www.")
    except Exception:
        return ""


def trust_score(url: str) -> int:
    """0-3. 3 = trusted primary/wire/official, 0 = low-trust / unknown."""
    domain = _domain(url)
    if any(domain.endswith(t) or t in domain for t in TRUSTED_DOMAINS):
        return 3
    if any(h in domain for h in LOW_TRUST_HINTS):
        return 0
    if domain.endswith((".gov", ".edu", ".org")):
        return 2
    return 1


def verify_sources(sources: list[Source], timeout: int = 10) -> list[Source]:
    """Keep only URLs that return HTTP 200. Rank trusted sources first.

    Uses requests if available; on any network error the source is
    dropped (a dead link hurts UrlValidity, so never keep it).
    """
    try:
        import requests
    except Exception:
        return sources
    verified: list[Source] = []
    seen: set[str] = set()
    for src in sources:
        url = src.url.strip()
        if not url.startswith("http") or url in seen:
            continue
        seen.add(url)
        try:
            resp = requests.head(url, timeout=timeout, allow_redirects=True)
            if resp.status_code >= 400:
                resp = requests.get(url, timeout=timeout, allow_redirects=True,
                                    stream=True)
            if resp.status_code < 400:
                verified.append(src)
        except Exception:
            continue
    verified.sort(key=lambda s: trust_score(s.url), reverse=True)
    return verified


def search_web(query: str, api_key: str = "", max_results: int = 5) -> list[Source]:
    """Open web search. Tavily if a key is set, else DuckDuckGo (no key).

    Returns Source(url, title) — snippets are folded into the title
    field for the LLM prompt; no claim is invented.
    """
    if api_key:
        try:
            import requests
            resp = requests.post(
                "https://api.tavily.com/search",
                json={"query": query, "max_results": max_results,
                      "search_depth": "advanced",
                      "include_answer": False},
                headers={"Authorization": f"Bearer {api_key}"},
                timeout=30,
            )
            resp.raise_for_status()
            out = []
            for item in resp.json().get("results", []) or []:
                url = str(item.get("url", ""))
                if url.startswith("http"):
                    out.append(Source(url=url, title=str(item.get("title", ""))[:200]))
            return out[:max_results]
        except Exception:
            pass  # fall through to DuckDuckGo
    # DuckDuckGo HTML endpoint — no key, no account.
    try:
        import requests
        resp = requests.get(
            "https://html.duckduckgo.com/html/",
            params={"q": query},
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=30,
        )
        resp.raise_for_status()
        links = re.findall(
            r'result__a[^>]*href="([^"]+)"[^>]*>(.*?)</a>',
            resp.text, re.DOTALL)
        out: list[Source] = []
        for href, title_html in links:
            url = urllib.parse.unquote(href)
            # DuckDuckGo wraps results in /l/?uddg=<encoded url>
            m = re.search(r"uddg=([^&]+)", url)
            if m:
                url = urllib.parse.unquote(m.group(1))
            title = re.sub(r"<[^>]+>", "", title_html).strip()
            if url.startswith("http") and url not in [s.url for s in out]:
                out.append(Source(url=url, title=title[:200]))
            if len(out) >= max_results:
                break
        return out
    except Exception:
        return []


def search_x(query: str, bearer_token: str = "", max_results: int = 5) -> list[Source]:
    """X search (recent tweets) — only when a bearer token is provided.

    Returns links to matching tweets as sources; the LLM may cite
    them as corroboration, never as the sole source for a factual claim.
    Without a token this returns [] (not faked).
    """
    if not bearer_token:
        return []
    try:
        import requests
        resp = requests.get(
            "https://api.x.com/2/tweets/search/recent",
            params={"query": query, "max_results": max(10, min(max_results, 100))},
            headers={"Authorization": f"Bearer {bearer_token}"},
            timeout=30,
        )
        resp.raise_for_status()
        out: list[Source] = []
        for item in resp.json().get("data", []) or []:
            tweet_id = str(item.get("id", ""))
            if tweet_id:
                out.append(Source(
                    url=f"https://x.com/i/status/{tweet_id}",
                    title=str(item.get("text", ""))[:200]))
        return out[:max_results]
    except Exception:
        return []
