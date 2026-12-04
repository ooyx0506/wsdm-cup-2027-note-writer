"""Model declaration — BONUS ELIGIBILITY (frozen for the scoring period).

Target: $7,000 ceiling = 1st place $4,000 + open-weight bonus $2,000
(<=50B active) + open-weight bonus $1,000 (<=50B total).

Free route (user chose no spend): OpenRouter free endpoint
nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free, cost $0, verified
2026-12-05 via OpenRouter API. Qwen3-30B-A3B is NOT free on OpenRouter
($0.12/$0.50 per 1M) and Qwen3-32B returns 402 without credits, so the
free Nemotron model replaces Qwen3-32B. Gemma free models returned 429
(rate-limited) on the same account.

Declared model: Nemotron-3-Nano-Omni-30B-A3B (reasoning)
- Open-weight: yes (NVIDIA, Nemotron Open Model License, commercial use allowed)
- Active parameters: 3B  (MoE, ~3B active per token)
- Total parameters: 30B
- Satisfies BOTH bonus conditions: <=50B active AND <=50B total.

HARD RULES (from the official site, noteagents.org):
- Declare model size BEFORE official scoring starts (2026-12-12).
  Bonus registration opened 2026-12-02; must register before 2026-12-12.
- Bonus competitors CANNOT use closed-source models, including Grok.
- To claim a bonus, meet the model-size limit for the ENTIRE official
  scoring period (2026-12-12 – 2027-02-05); the Feb 12 code audit
  verifies model-size compliance.
- You may change to a LARGER model at any time, but you LOSE bonus
  eligibility. Do NOT do that if you are chasing the bonuses.

This module is the single source of truth. main.py refuses live mode
if the configured model does not match this declaration, and logs the
declaration on every run so the audit trail is complete.
"""
from __future__ import annotations

# --- Frozen declaration (do not change during scoring) ---
MODEL_NAME = "Nemotron-3-Nano-Omni-30B-A3B"
MODEL_ID = "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free"  # OpenRouter free endpoint
MODEL_PROVIDER = "OpenRouter (open-weight Nemotron-3-Nano-Omni free endpoint)"
MODEL_OPEN_WEIGHT = True
MODEL_ACTIVE_PARAMS_B = 3
MODEL_TOTAL_PARAMS_B = 30
BONUS_ACTIVE_LIMIT_B = 50
BONUS_TOTAL_LIMIT_B = 50

# Closed-source models that VOID bonus eligibility. Never use these
# for research or writing while chasing the bonuses — not even as a
# fallback, and not for "just one post".
BLOCKED_CLOSED_MODELS = (
    "grok", "claude", "gpt-", "openai", "gemini", "gemma",
    "llama-4-maverick",  # >50B / closed in this competition's terms — do not use
)

# Retrieval APIs are allowed for bonus teams: web search, URL fetching
# and reverse image search are retrieval, not general QA / agentic
# completion. Deep-research / agentic APIs that rely on a closed model
# are NOT allowed (see FAQ Q7 on noteagents.org).


def bonus_eligible(model_id: str, active_b: int, total_b: int,
                   open_weight: bool) -> tuple[bool, list[str]]:
    """Check a configured model against both bonus conditions."""
    problems: list[str] = []
    lowered = model_id.lower()
    for blocked in BLOCKED_CLOSED_MODELS:
        if blocked in lowered:
            problems.append(f"blocked_closed_model:{blocked}")
    if not open_weight:
        problems.append("not_open_weight")
    if active_b > BONUS_ACTIVE_LIMIT_B:
        problems.append(f"active_params_{active_b}B_exceeds_50B")
    if total_b > BONUS_TOTAL_LIMIT_B:
        problems.append(f"total_params_{total_b}B_exceeds_50B")
    return (not problems, problems)


def declaration_dict() -> dict:
    return {
        "model_name": MODEL_NAME,
        "model_id": MODEL_ID,
        "provider": MODEL_PROVIDER,
        "open_weight": MODEL_OPEN_WEIGHT,
        "active_params_b": MODEL_ACTIVE_PARAMS_B,
        "total_params_b": MODEL_TOTAL_PARAMS_B,
        "bonus_active_limit_b": BONUS_ACTIVE_LIMIT_B,
        "bonus_total_limit_b": BONUS_TOTAL_LIMIT_B,
        "bonus_eligible_active_le_50b": MODEL_ACTIVE_PARAMS_B <= BONUS_ACTIVE_LIMIT_B,
        "bonus_eligible_total_le_50b": MODEL_TOTAL_PARAMS_B <= BONUS_TOTAL_LIMIT_B,
        "target_prize_usd": 7000,
        "prize_breakdown_usd": {
            "first_place": 4000,
            "bonus_le_50b_active": 2000,
            "bonus_le_50b_total": 1000,
        },
        "declare_before": "2026-12-12",
        "scoring_period": "2026-12-12 to 2027-02-05",
        "do_not_switch_model_during_scoring": True,
    }
