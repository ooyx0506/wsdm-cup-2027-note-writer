"""Researcher — step 3 of the pipeline (open-weight version).

Model: Nemotron-3-Nano-Omni-30B-A3B (open-weight, 3B active / 30B total) via an
OpenAI-compatible endpoint (default OpenRouter). NO Grok, NO closed
models — see src/model_declaration.py.

Because a 3B-active model is weaker than a frontier model, retrieval does
the heavy lifting FIRST (src/retrieval.py):
  1. X search (recent tweets on the claim, if a bearer token is set)
  2. Open web search (Tavily if keyed, else DuckDuckGo, no key)
  3. Source verification — every URL must return HTTP 200, trusted
     sources ranked first; dead links are dropped.
Only then does Nemotron get the post + verified sources and decide
whether the evidence actually supports / contradicts a claim.
A note needs >=1 verified trusted source; 2 independent sources
agreeing is the bar for a high helpfulness estimate.

Without an LLM key (dry-run): returns a clearly-marked stub so the
pipeline can be tested offline without spending credits.
"""
from __future__ import annotations

import json

from .config import Config
from .data_models import Post, ResearchResult, Source
from .retrieval import search_web, search_x, trust_score, verify_sources

RESEARCH_PROMPT = """You are researching a post for a Community Note.
You are Nemotron-3-Nano-Omni-30B-A3B, an open-weight model. You have ALREADY been given
verified sources below — use ONLY those sources. Do not invent facts,
URLs, or statistics.

Return JSON only, with keys: claims (list of strings, neutral wording),
sources (list of {url, title} — copy them from the sources given),
evidence_summary (string, <=400 chars), has_verifiable_evidence (bool).

Rules:
- has_verifiable_evidence is true ONLY if at least one verified source
  actually supports or contradicts a specific claim in the post.
  One source is enough to write a note; two independent sources
  agreeing makes the evidence strong.
- If the sources do not verify the claim, set it to false.
- Neutral, bridging tone: state what is documented, not what you think.
  No opinion, no speculation, no partisan framing, no harassment.
- Keep evidence_summary factual.

Post:
{text}

Verified sources:
{sources}
"""


def _stub_research(post: Post) -> ResearchResult:
    """Dry-run stub. Explicitly marked stub=True; not real research."""
    return ResearchResult(
        post_id=post.post_id,
        claims=[post.text.strip()[:200]],
        sources=[
            Source(
                url="https://example.com/dry-run-source",
                title="Dry-run placeholder — replace with a real source",
            )
        ],
        evidence_summary=(
            "DRY-RUN STUB: no live research was done. "
            "Set LLM_API_KEY (Nemotron free endpoint) to use real retrieval + LLM."
        ),
        has_verifiable_evidence=False,
        stub=True,
    )


def research_post(post: Post, config: Config) -> ResearchResult:
    """Research one post: retrieve + verify first, then Nemotron judges."""
    # 1) Retrieval first — this is what compensates for the small model.
    query = post.text.strip()[:200]
    web_sources = search_web(query, api_key=config.tavily_api_key)
    x_sources = search_x(query, bearer_token=config.x_bearer_token)
    candidates = web_sources + x_sources
    verified = verify_sources(candidates) if candidates else []

    if not config.has_llm_key:
        # No LLM key: still return the retrieval result so the caller
        # can see what was found, but mark it as a stub for the writer.
        stub = _stub_research(post)
        stub.sources = verified or stub.sources
        return stub

    # 2) Nemotron judges the verified evidence (OpenAI-compatible).
    import requests  # local import so dry-run needs no extra deps

    sources_text = "\n".join(
        f"- {s.title} — {s.url} (trust {trust_score(s.url)}/3)"
        for s in verified
    ) or "(no verified sources found)"
    try:
        resp = requests.post(
            f"{config.llm_base_url.rstrip('/')}/chat/completions",
            headers={
                "Authorization": f"Bearer {config.llm_api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": config.llm_model,
                "messages": [
                    {
                        "role": "user",
                        "content": RESEARCH_PROMPT.format(
                            text=post.text, sources=sources_text
                        ),
                    }
                ],
                "temperature": 0.0,
                "max_tokens": 1024,
                "response_format": {"type": "json_object"},
            },
            timeout=90,
        )
        resp.raise_for_status()
        content = resp.json()["choices"][0]["message"]["content"]
        data = json.loads(content)
    except Exception:
        return ResearchResult(
            post_id=post.post_id,
            claims=[post.text.strip()[:200]],
            sources=verified,
            evidence_summary="LLM call failed; no evidence judgement obtained.",
            has_verifiable_evidence=False,
            stub=False,
        )

    sources = []
    for item in data.get("sources", []) or []:
        url = str(item.get("url", "")).strip()
        if url.startswith("http"):
            sources.append(
                Source(url=url, title=str(item.get("title", ""))[:200])
            )
    # Only keep sources the LLM cited that were actually verified.
    verified_urls = {s.url for s in verified}
    sources = [s for s in sources if s.url in verified_urls] or verified
    return ResearchResult(
        post_id=post.post_id,
        claims=[str(c)[:300] for c in data.get("claims", []) or []],
        sources=sources,
        evidence_summary=str(data.get("evidence_summary", ""))[:400],
        has_verifiable_evidence=bool(data.get("has_verifiable_evidence"))
        and bool(sources),
        stub=False,
    )
