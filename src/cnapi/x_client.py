"""X API v2 client — OAuth 2.0 User Context (Bearer token).

Apps created on or after 2026-12-01 do NOT get OAuth 1.0a, so the old
xurl / OAuth1 flow does not work for this team. Use the OAuth 2.0
Access Token generated in the Developer Console (Keys & Tokens,
Access Token, Generate, scopes tweet.read, tweet.write, users.read,
offline.access).

Access tokens expire after about 2 hours. refresh_access_token()
exchanges the Refresh Token for a new Access Token using the Client
ID / Client Secret, and saves the new pair to data/x_tokens.json
(never committed, see .gitignore) so the next run picks it up.
"""
from __future__ import annotations

import base64
import json
import os
from pathlib import Path

import requests

API_BASE = "https://api.x.com"
TOKEN_URL = "https://api.x.com/2/oauth2/token"
TOKENS_PATH = Path("data/x_tokens.json")


def _load_saved_tokens() -> dict:
    try:
        return json.loads(TOKENS_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save_tokens(access_token: str, refresh_token: str | None) -> None:
    TOKENS_PATH.parent.mkdir(parents=True, exist_ok=True)
    data = _load_saved_tokens()
    data["access_token"] = access_token
    if refresh_token:
        data["refresh_token"] = refresh_token
    TOKENS_PATH.write_text(json.dumps(data), encoding="utf-8")


def refresh_access_token(client_id: str, client_secret: str, refresh_token: str) -> tuple[str, str | None]:
    """Exchange a Refresh Token for a new Access Token. Returns (access, refresh)."""
    auth = base64.b64encode(f"{client_id}:{client_secret}".encode()).decode()
    resp = requests.post(
        TOKEN_URL,
        headers={
            "Authorization": f"Basic {auth}",
            "Content-Type": "application/x-www-form-urlencoded",
        },
        data={
            "grant_type": "refresh_token",
            "refresh_token": refresh_token,
            "client_id": client_id,
        },
        timeout=60,
    )
    resp.raise_for_status()
    data = resp.json()
    access = str(data["access_token"])
    new_refresh = data.get("refresh_token")
    _save_tokens(access, new_refresh)
    return access, new_refresh


def _get_access_token(config) -> str:
    saved = _load_saved_tokens()
    return saved.get("access_token") or config.x_oauth2_access_token


def _get_refresh_token(config) -> str:
    saved = _load_saved_tokens()
    return saved.get("refresh_token") or config.x_oauth2_refresh_token


def call_x(config, method: str, path: str, params: dict | None = None, payload: dict | None = None) -> dict:
    """Call an X API v2 endpoint with the OAuth 2.0 Bearer token.

    Retries once after a 401 by refreshing the Access Token, if a
    Refresh Token and Client ID / Secret are available.
    """
    access = _get_access_token(config)
    if not access:
        raise RuntimeError("Missing X OAuth 2.0 Access Token. Set X_OAUTH2_ACCESS_TOKEN in .env.")
    headers = {"Authorization": f"Bearer {access}", "Content-Type": "application/json"}
    url = f"{API_BASE}{path}"
    resp = requests.request(method, url, headers=headers, params=params, json=payload, timeout=60)
    if resp.status_code == 401:
        refresh = _get_refresh_token(config)
        if refresh and config.x_client_id and config.x_client_secret:
            access, _ = refresh_access_token(config.x_client_id, config.x_client_secret, refresh)
            headers["Authorization"] = f"Bearer {access}"
            resp = requests.request(method, url, headers=headers, params=params, json=payload, timeout=60)
    if resp.status_code == 403:
        # Surface the X error body, which names the real cause
        # (e.g. client-not-enrolled: App not attached to a Project).
        raise RuntimeError(f"X API 403: {resp.text[:500]}")
    resp.raise_for_status()
    return resp.json() if resp.text.strip() else {}
