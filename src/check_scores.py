"""Local dry-run score summary.

This is NOT the X automated evaluator — that only scores test notes
submitted through the AI Note Writer API in test mode (see the
official starter's check_scores.py / X dashboard).

This script summarises the local JSONL run logs instead: how many
posts were considered, how many notes were drafted, how many were
skipped and why, and whether every drafted note passed the
<=280-chars-excl-URLs + source-URL validation. Use it to confirm a
dry-run is healthy before spending test-mode submissions.

Usage:
  python3 src/check_scores.py
  python3 src/check_scores.py --json
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.note_writer.write_note import chars_excluding_urls  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    events: list[dict] = []
    for path in sorted(glob.glob("logs/run-*.jsonl")):
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                try:
                    events.append(json.loads(line))
                except json.JSONDecodeError:
                    pass

    notes = [e for e in events if e.get("event") == "note"]
    skipped = [e for e in events if e.get("event") == "skipped"]
    no_note = [e for e in events if e.get("event") == "no_note"]

    summary = {
        "total_events": len(events),
        "notes_drafted": len(notes),
        "notes_submitted_live": sum(1 for e in notes if e.get("submitted")),
        "dry_run_notes": sum(
            1 for e in notes if e.get("mode") == "dry-run"
        ),
        "skipped_posts": len(skipped),
        "no_note_decisions": len(no_note),
        "notes_over_280_chars_excl_urls": sum(
            1
            for e in notes
            if chars_excluding_urls(e.get("note_text", "")) > 280
        ),
        "notes_without_source": sum(
            1 for e in notes if not e.get("sources")
        ),
        "stub_research_notes": sum(
            1 for e in notes if e.get("stub_research")
        ),
        "decisions": {},
    }
    for e in no_note:
        d = e.get("decision", "?")
        summary["decisions"][d] = summary["decisions"].get(d, 0) + 1

    if args.json:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    else:
        print("WSDM Cup — local dry-run summary")
        print(f"  total log events:        {summary['total_events']}")
        print(f"  notes drafted:           {summary['notes_drafted']}")
        print(f"  notes submitted (live):  {summary['notes_submitted_live']}")
        print(f"  dry-run notes:           {summary['dry_run_notes']}")
        print(f"  skipped posts:           {summary['skipped_posts']}")
        print(f"  NO NOTE decisions:       {summary['no_note_decisions']} {summary['decisions']}")
        print(f"  over 280 chars (ex-URL): {summary['notes_over_280_chars_excl_urls']}")
        print(f"  without source:          {summary['notes_without_source']}")
        print(f"  stub-research notes:     {summary['stub_research_notes']}")
        print()
        print("Admission targets (official, over 50 most recent TEST notes):")
        print("  ClaimOpinion  >=30% high, <=30% low")
        print("  UrlValidity   >=95% high")
        print("  HarassmentAbuse >=98% high")
        print("Check those in X / the official starter check_scores.py after test-mode runs.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
