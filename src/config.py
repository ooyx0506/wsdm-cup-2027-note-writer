"""Config via env vars only. No hardcoded secrets.

Env names for X match the official starter template
(https://github.com/haiwen-li/competition-starter-writer).

MODEL: Nemotron-3-Nano-Omni-30B-A3B, open-weight, 3B active / 30B total — see
src/model_declaration.py. Do NOT point LLM_MODEL at Grok, Claude,
GPT, Gemini or any other closed model: that voids both bonus prizes.
"""
from __future__ import annotations

import os
from dataclasses import dataclass

from .model_declaration import (
    MODEL_ACTIVE_PARAMS_B,
    MODEL_ID,
    MODEL_TOTAL_PARAMS_B,
    bonus_eligible,
)


def _getenv(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def _getint(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, str(default)).strip())
    except ValueError:
        return default


def _getfloat(name: str, default: float) -> float:
    try:
        return float(os.environ.get(name, str(default)).strip())
    except ValueError:
        return default


def _getbool(name: str, default: bool) -> bool:
    return os.environ.get(name, str(default)).strip().lower() in {
        "1", "true", "yes", "y",
    }


@dataclass(frozen=True)
class Config:
    # X OAuth 2.0 User Context — the live auth for apps created
    # on or after 2026-12-01 (OAuth 1.0a is not available for them).
    x_client_id: str = ""
    x_client_secret: str = ""
    x_oauth2_access_token: str = ""
    x_oauth2_refresh_token: str = ""
    # Legacy OAuth1 fields, kept for back-compat only. Not usable
    # with apps created on or after 2026-12-01.
    x_api_key: str = ""
    x_api_key_secret: str = ""
    x_access_token: str = ""
    x_access_token_secret: str = ""
    # X Bearer token — optional, only for X search in retrieval.
    x_bearer_token: str = ""
    # LLM — OPEN-WEIGHT ONLY. Default: Nemotron-3-Nano-Omni-30B-A3B via OpenRouter.
    # The provider must serve the open-weight model itself; do not
    # substitute a closed model behind the same endpoint.
    llm_api_key: str = ""
    llm_base_url: str = "https://openrouter.ai/api/v1"
    llm_model: str = MODEL_ID
    model_active_params_b: int = MODEL_ACTIVE_PARAMS_B
    model_total_params_b: int = MODEL_TOTAL_PARAMS_B
    model_open_weight: bool = True
    # Retrieval — Tavily is optional; without it DuckDuckGo is used.
    tavily_api_key: str = ""
    # Mode: keep True until X admits the writer.
    test_mode: bool = True
    # Quotas: new writers start at 10/day, competition cap 65/day.
    daily_start_cap: int = 10
    daily_max_cap: int = 65
    selector_min_score: float = 0.5
    # Paths (relative to repo root).
    state_path: str = "data/state.json"
    log_dir: str = "logs"

    @property
    def has_x_credentials(self) -> bool:
        return bool(self.x_oauth2_access_token)

    @property
    def has_x_oauth2_credentials(self) -> bool:
        return bool(self.x_oauth2_access_token)

    @property
    def has_llm_key(self) -> bool:
        return bool(self.llm_api_key)

    def bonus_check(self) -> tuple[bool, list[str]]:
        return bonus_eligible(
            self.llm_model,
            self.model_active_params_b,
            self.model_total_params_b,
            self.model_open_weight,
        )


def load_config() -> Config:
    """Load from environment, optionally from a .env file in the repo root."""
    try:
        from dotenv import load_dotenv  # type: ignore

        load_dotenv()
    except Exception:
        pass
    # Back-compat: an old .env may still carry XAI_API_KEY. Refuse to
    # use it — Grok is closed-source and voids the bonuses.
    if _getenv("XAI_API_KEY"):
        raise RuntimeError(
            "XAI_API_KEY is set but Grok is a closed model and voids "
            "both bonus prizes. Remove it and set LLM_API_KEY to an "
            "open-weight Nemotron-3-Nano-Omni-30B-A3B endpoint instead (see .env.example)."
        )
    return Config(
        x_client_id=_getenv("X_CLIENT_ID"),
        x_client_secret=_getenv("X_CLIENT_SECRET"),
        x_oauth2_access_token=_getenv("X_OAUTH2_ACCESS_TOKEN"),
        x_oauth2_refresh_token=_getenv("X_OAUTH2_REFRESH_TOKEN"),
        x_api_key=_getenv("X_API_KEY"),
        x_api_key_secret=_getenv("X_API_KEY_SECRET"),
        x_access_token=_getenv("X_ACCESS_TOKEN"),
        x_access_token_secret=_getenv("X_ACCESS_TOKEN_SECRET"),
        x_bearer_token=_getenv("X_BEARER_TOKEN"),
        llm_api_key=_getenv("LLM_API_KEY"),
        llm_base_url=_getenv("LLM_BASE_URL", "https://openrouter.ai/api/v1"),
        llm_model=_getenv("LLM_MODEL", MODEL_ID),
        model_active_params_b=_getint(
            "MODEL_ACTIVE_PARAMS_B", MODEL_ACTIVE_PARAMS_B
        ),
        model_total_params_b=_getint(
            "MODEL_TOTAL_PARAMS_B", MODEL_TOTAL_PARAMS_B
        ),
        model_open_weight=_getbool("MODEL_OPEN_WEIGHT", True),
        tavily_api_key=_getenv("TAVILY_API_KEY"),
        test_mode=_getbool("TEST_MODE", True),
        daily_start_cap=_getint("DAILY_START_CAP", 10),
        daily_max_cap=_getint("DAILY_MAX_CAP", 65),
        selector_min_score=_getfloat("SELECTOR_MIN_SCORE", 0.5),
    )
