"""Submitter — step 5 of the pipeline.

Live: POST /2/notes via OAuth 2.0 User Context (src/cnapi/x_client.py).
Apps created on or after 2026-12-01 do not get OAuth 1.0a, so the
old xurl / OAuth1 flow is retired.
Safety gates — submission is REFUSED unless ALL hold:
  1. live=True is passed explicitly (main.py only passes it with --live),
  2. config.test_mode is False (TEST_MODE=false in .env),
  3. an X OAuth 2.0 Access Token is present.
Dry-run / test mode: returns a SubmissionRecord with submitted=False
and mode='dry-run' or 'test'; nothing is sent to X.
"""
from __future__ import annotations

from ..config import Config
from ..data_models import Note, SubmissionRecord
from ..note_writer.write_note import validate_note
from .x_client import call_x

SUBMIT_ENDPOINT = "/2/notes"


def submit_note(note: Note, config: Config, live: bool = False) -> SubmissionRecord:
    problems = validate_note(note)
    if problems:
        return SubmissionRecord(
            post_id=note.post_id,
            note_text=note.text,
            mode="live" if live else "dry-run",
            submitted=False,
            error=f"validation_failed:{','.join(problems)}",
        )
    if not live or config.test_mode:
        # Test mode in the official starter: notes go to automated
        # evaluators, not to live X. This skeleton treats test mode
        # the same as dry-run for submission (no live POST) — the
        # user flips TEST_MODE=false only after X admits the writer.
        return SubmissionRecord(
            post_id=note.post_id,
            note_text=note.text,
            mode="test" if not config.test_mode else "dry-run",
            submitted=False,
            error=None,
        )
    if not config.has_x_credentials:
        return SubmissionRecord(
            post_id=note.post_id,
            note_text=note.text,
            mode="live",
            submitted=False,
            error="missing_x_credentials",
        )

    payload = {
        "post_id": note.post_id,
        "note": note.text,
    }
    try:
        data = call_x(config, "POST", SUBMIT_ENDPOINT, payload=payload)
    except Exception as exc:
        return SubmissionRecord(
            post_id=note.post_id,
            note_text=note.text,
            mode="live",
            submitted=False,
            error=f"x_api_failed:{str(exc)[:300]}",
        )
    note_id = str(data.get("data", {}).get("id", "")) if isinstance(data, dict) else ""
    return SubmissionRecord(
        post_id=note.post_id,
        note_text=note.text,
        mode="live",
        submitted=True,
        note_id=note_id or None,
    )
