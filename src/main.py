"""Run the WSDM Cup agent pipeline end-to-end.

Usage:
  python3 src/main.py --num-posts 5 --dry-run
  python3 src/main.py --num-posts 3 --dry-run --feed-file data/sample_feed.json
  python3 src/main.py --num-posts 10 --live        # ONLY after admission,
                                                  # with TEST_MODE=false in .env

Default is dry-run: no note is submitted, no call is made to X.
Live submission requires BOTH --live AND TEST_MODE=false AND all
an X OAuth 2.0 Access Token — otherwise submit_note() refuses.
"""
from __future__ import annotations

import argparse
import os
import sys

# Allow running as `python3 src/main.py` from the repo root.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.cnapi.get_posts import fetch_eligible_posts, load_feed_from_file
from src.cnapi.submit_note import submit_note
from src.config import load_config
from src.logging_setup import log_event, setup_logging
from src.model_declaration import declaration_dict
from src.note_writer.write_note import validate_note, write_note
from src.quota import (
    can_submit,
    effective_cap,
    load_state,
    record_submission,
    save_state,
)
from src.researcher import research_post
from src.selector import select_posts


def main() -> int:
    parser = argparse.ArgumentParser(description="WSDM Cup 2027 note writer")
    parser.add_argument("--num-posts", type=int, default=5)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=True,
        help="Dry-run: fetch from sample feed (unless --feed-file is a live fetch is never done) and never submit.",
    )
    parser.add_argument(
        "--live",
        action="store_true",
        help="Live mode. ALSO requires TEST_MODE=false and X credentials.",
    )
    parser.add_argument(
        "--feed-file",
        default="data/sample_feed.json",
        help="Local JSON feed used in dry-run (default: data/sample_feed.json).",
    )
    args = parser.parse_args()

    # --live overrides the dry-run default; without it we are dry-run.
    dry_run = not args.live
    config = load_config()
    logger = setup_logging(config.log_dir)

    # --- Model lock: bonus eligibility is checked on EVERY run. ---
    # Nemotron-3-Nano-Omni-30B-A3B only. A closed model, or >50B, voids both bonuses.
    # This check runs even in dry-run, so a bad .env is caught early.
    eligible, problems = config.bonus_check()
    decl = declaration_dict()
    logger.info(
        "model=%s active=%dB total=%dB open_weight=%s bonus_eligible=%s",
        decl["model_id"],
        decl["active_params_b"],
        decl["total_params_b"],
        decl["open_weight"],
        eligible,
    )
    if not eligible:
        logger.error("Model NOT bonus-eligible: %s — refusing to run.", problems)
        return 2
    if config.llm_model != decl["model_id"]:
        logger.error(
            "LLM_MODEL=%s does not match declared model %s — refusing to run. "
            "Do not switch models during scoring.",
            config.llm_model,
            decl["model_id"],
        )
        return 2
    log_event(
        config.log_dir,
        {"event": "model_declaration", **decl},
    )

    state = load_state(config.state_path)
    seen = set(state.seen_post_ids)

    if dry_run:
        logger.info("[DRY-RUN] No notes will be submitted. No call to X.")
        posts = load_feed_from_file(args.feed_file)
    else:
        if config.test_mode:
            logger.warning(
                "Live requested but TEST_MODE=true — refusing live submission. "
                "Set TEST_MODE=false in .env only after X admits your writer."
            )
            return 2
        if not config.has_x_credentials:
            logger.error("Live requested but X credentials are missing in .env.")
            return 2
        posts = fetch_eligible_posts(config, limit=200)

    posts = posts[: args.num_posts]
    selected, skipped = select_posts(posts, seen, config.selector_min_score)
    cap = effective_cap(state, config.daily_start_cap, config.daily_max_cap)
    logger.info(
        "feed=%d selected=%d skipped=%d daily_cap=%d submitted_today=%d",
        len(posts),
        len(selected),
        len(skipped),
        cap,
        state.submitted_today,
    )
    for post, reason in skipped:
        log_event(
            config.log_dir,
            {"event": "skipped", "post_id": post.post_id, "reason": reason},
        )

    submitted = 0
    for post, score in selected:
        if not can_submit(state, config.daily_start_cap, config.daily_max_cap):
            logger.info("Daily quota reached (%d). Stopping.", cap)
            log_event(
                config.log_dir,
                {"event": "quota_reached", "cap": cap, "post_id": post.post_id},
            )
            break

        research = research_post(post, config)
        note = write_note(post, research)
        if note.decision != "WRITE NOTE":
            logger.info("%s: %s", post.post_id, note.decision)
            log_event(
                config.log_dir,
                {
                    "event": "no_note",
                    "post_id": post.post_id,
                    "decision": note.decision,
                    "selector_score": round(score, 2),
                },
            )
            state.seen_post_ids.append(post.post_id)
            continue

        problems = validate_note(note)
        if problems:
            logger.warning(
                "%s: note failed validation %s — skipping",
                post.post_id,
                problems,
            )
            state.seen_post_ids.append(post.post_id)
            continue

        record = submit_note(note, config, live=not dry_run)
        if record.submitted:
            record_submission(state)
            submitted += 1
            logger.info("SUBMITTED note for %s", post.post_id)
        else:
            if dry_run:
                logger.info(
                    "[DRY-RUN] would submit for %s: %r",
                    post.post_id,
                    note.text,
                )
            else:
                logger.warning(
                    "Not submitted for %s: %s", post.post_id, record.error
                )
        state.seen_post_ids.append(post.post_id)
        log_event(
            config.log_dir,
            {
                "event": "note",
                "post_id": post.post_id,
                "decision": note.decision,
                "selector_score": round(score, 2),
                "note_text": note.text,
                "sources": [s.url for s in note.sources],
                "mode": record.mode,
                "submitted": record.submitted,
                "error": record.error,
                "stub_research": research.stub,
            },
        )

    save_state(config.state_path, state)
    logger.info(
        "Done. submitted=%d (dry-run=%s) submitted_today=%d cap=%d",
        submitted,
        dry_run,
        state.submitted_today,
        cap,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
