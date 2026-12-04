"""Quota manager — part of step 5.

Rules (official):
- new writers start at 10 notes/day;
- competition hard cap is 65 notes/day;
- X's own daily writing limit also applies (starts at 10/day, scales
  with CRH rate, can drop if notes are rated Not Helpful / CRNH).

Adaptive behaviour in this skeleton:
- effective cap starts at daily_start_cap (10);
- if the CRNH rate over the last 20 rated notes is >30%, halve the
  effective cap (floor 5/day) — spending quota on notes raters
  reject only shrinks the quota further;
- if the CRH rate over the last 20 is >=50%, grow the cap by 5/day
  up to daily_max_cap (65);
- counts reset per UTC date; state persists in data/state.json
  (gitignored, never committed).
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from datetime import date


@dataclass
class QuotaState:
    day: str = ""
    submitted_today: int = 0
    # Recent outcomes, most recent last; "CRH" / "CRNH" / "NEEDS_MORE_RATINGS".
    recent_outcomes: list[str] = field(default_factory=list)
    seen_post_ids: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "day": self.day,
            "submitted_today": self.submitted_today,
            "recent_outcomes": self.recent_outcomes[-100:],
            "seen_post_ids": self.seen_post_ids[-5000:],
        }

    @classmethod
    def from_dict(cls, data: dict) -> "QuotaState":
        return cls(
            day=str(data.get("day", "")),
            submitted_today=int(data.get("submitted_today", 0)),
            recent_outcomes=list(data.get("recent_outcomes", [])),
            seen_post_ids=list(data.get("seen_post_ids", [])),
        )


def load_state(path: str) -> QuotaState:
    today = date.today().isoformat()
    if not os.path.exists(path):
        return QuotaState(day=today)
    try:
        with open(path, encoding="utf-8") as fh:
            state = QuotaState.from_dict(json.load(fh))
    except Exception:
        return QuotaState(day=today)
    if state.day != today:
        # New day: reset the daily counter, keep history + seen posts.
        state = QuotaState(
            day=today,
            submitted_today=0,
            recent_outcomes=state.recent_outcomes,
            seen_post_ids=state.seen_post_ids,
        )
    return state


def save_state(path: str, state: QuotaState) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(state.to_dict(), fh, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def effective_cap(state: QuotaState, start_cap: int, max_cap: int) -> int:
    """Adaptive daily cap from recent CRH / CRNH rates."""
    cap = start_cap
    recent = state.recent_outcomes[-20:]
    if len(recent) >= 10:
        crnh = sum(1 for o in recent if o == "CRNH") / len(recent)
        crh = sum(1 for o in recent if o == "CRH") / len(recent)
        if crnh > 0.30:
            cap = max(5, cap // 2)
        elif crh >= 0.50:
            cap = min(max_cap, cap + 5)
    return min(cap, max_cap)


def can_submit(state: QuotaState, start_cap: int, max_cap: int) -> bool:
    return state.submitted_today < effective_cap(state, start_cap, max_cap)


def record_submission(state: QuotaState) -> None:
    state.submitted_today += 1


def record_outcome(state: QuotaState, outcome: str) -> None:
    """outcome: 'CRH', 'CRNH', or 'NEEDS_MORE_RATINGS'."""
    if outcome in {"CRH", "CRNH", "NEEDS_MORE_RATINGS"}:
        state.recent_outcomes.append(outcome)
        state.recent_outcomes = state.recent_outcomes[-100:]
