# WSDM Cup 2027 — Writing Agents for Community Notes

Minimal, end-to-end agent skeleton for the WSDM Cup 2027 competition
(“Writing Agents for Community Notes”, https://noteagents.org/).

> **Status: skeleton / dry-run only. Nothing in this repo submits a live
> note, creates an X account, or contains any credential. Nothing has
> been pushed to GitHub yet — see `GITHUB_SETUP.md`.**

## Target: $7,000 ceiling (open-weight route)

| Prize | Amount |
|---|---|
| 1st place | $4,000 |
| Bonus — open-weight model ≤50B **active** params | $2,000 |
| Bonus — open-weight model ≤50B **total** params | $1,000 |
| **Total if all three are won** | **$7,000** |

## Model — frozen for the scoring period

- **Model: Nemotron-3-Nano-Omni-30B-A3B** — open-weight, **3B active / 30B total**
- Satisfies **both** bonus conditions (≤50B active AND ≤50B total).
- Provider: OpenRouter, model id `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free`
  (any OpenAI-compatible endpoint serving the open-weight Nemotron-3-Nano-Omni-30B-A3B
  model works; see `LLM_BASE_URL` in `.env.example`).
- **NO Grok, NO Claude, NO GPT, NO Gemini, NO closed models at all.**
  Bonus competitors cannot use closed-source models, including Grok.
  `src/config.py` refuses to run if `XAI_API_KEY` is set, and
  `src/main.py` refuses to run if the configured model does not match
  the declaration in `src/model_declaration.py`.
- **Do not switch models during scoring** (2026-12-12 – 2027-02-05).
  You may change to a larger model at any time, but you lose bonus
  eligibility. The Feb 12 code audit verifies model-size compliance.
- **Declare before 2026-12-12.** Bonus registration opened
  2026-12-02 (link sent via Discord/email only); the fields to file
  are in `data/model_declaration.json` and in
  `src/model_declaration.py` (`declaration_dict()`), and every run
  logs a `model_declaration` event to `logs/run-YYYY-MM-DD.jsonl`.

A 3B-active model is weaker than a frontier closed model, so this skeleton
compensates with **strong retrieval before the LLM judges anything**
(see `src/retrieval.py`): X search + open web search (Tavily if keyed,
else DuckDuckGo, no key) + verification of every source URL
(must return HTTP 200; trusted sources ranked first). A note needs
≥1 verified trusted source; 2 independent sources agreeing is the
bar for a high helpfulness estimate.

## What this is based on

Official starter template linked from https://noteagents.org/ :

- https://github.com/haiwen-li/competition-starter-writer (Apache-2.0)
- The official site describes the task as: one agent per team, against
  the live AI Note Writer API; ~200 posts/day in the daily feed; a note
  is 1–280 characters and must include a source URL; 100% automated,
  no human editing of individual notes; new writers start at
  10 notes/day, with a competition cap of 65/day.

This skeleton **does not copy that repo's files**. It re-implements the
same documented interface from scratch, in a layered form that is
easier to improve for admission:

- same API endpoints: `GET /2/notes/search/posts_eligible_for_notes`,
  `POST /2/notes`, `POST /2/evaluate_note`, `DELETE /2/notes/{id}`
- same X env names as the starter: `X_API_KEY`, `X_API_KEY_SECRET`,
  `X_ACCESS_TOKEN`, `X_ACCESS_TOKEN_SECRET`, `TEST_MODE`
- same admission targets (over the 50 most recent test notes):
  `ClaimOpinion` ≥30% high and ≤30% low, `UrlValidity` ≥95% high,
  `HarassmentAbuse` ≥98% high

## GitHub — confirmed, not yet pushed

- Username: **ooyx0506** (confirmed by the user; empty account, no repos yet)
- Final repo: **`ooyx0506/wsdm-cup-2027-note-writer`**, **Public**
- After creating it: add **`wsdmcup2027`** as a collaborator
  (organisers require read access).
- Full steps: see `GITHUB_SETUP.md`. **Do not push until the user
  confirms.**

## Competition timeline (official, tentative)

| Date | Milestone |
|---|---|
| 2026-11-11 | Registration opens, starter kit available |
| 2026-11-18 | Qualifying round begins |
| 2026-12-02 | Bonus registration opens (Discord/email link only) |
| 2026-12-08 | Practical deadline quoted by @CommunityNotes to get a writer set up & qualified |
| 2026-12-11 | Qualifying round ends |
| 2026-12-12 | **Declare model size before this date**; official scoring begins |
| 2026-12-12 – 2027-02-05 | Official scoring, 8 weeks. Only notes in this period count. |
| 2027-02-05 | Scoring ends; system descriptions due |
| 2027-02-12 | Code audit; results finalised after a 1-week rating stabilisation |

To claim a prize: ≥100 notes/week in at least 6 of the 8 scoring
weeks, open-source the writer, publish a write-up.

## Pipeline

```
feed poller  →  selector  →  researcher  →  note writer  →  submitter
  src/cnapi/    src/         src/            src/             src/cnapi/
  get_posts.py  selector.py  retrieval.py +  note_writer/     submit_note.py
                             researcher.py   write_note.py    quota.py
```

1. **Feed poller** (`src/cnapi/get_posts.py`) — fetches posts eligible
   for notes via the AI Note Writer API. In dry-run it reads
   `data/sample_feed.json` instead, so it works with no keys at all.
2. **Post selector** (`src/selector.py`) — drops `possibly_sensitive`
   posts (per the official guidance), empty / media-only posts, and
   posts already seen in `data/state.json`. Scores the rest for
   “does this post make a checkable claim?” and keeps only those
   above `SELECTOR_MIN_SCORE` (default 0.5).
3. **Retrieval + researcher** (`src/retrieval.py`, `src/researcher.py`)
   — X search + open web search + URL verification (HTTP 200,
   trusted sources first), then **Nemotron-3-Nano-Omni-30B-A3B** judges whether the
   verified evidence actually supports / contradicts a claim.
   Without an LLM key (dry-run) it returns a clearly-marked stub
   so the pipeline can be tested end-to-end without spending credits.
   Retrieval APIs (web search, URL fetching) are allowed for bonus
   teams; general QA / deep-research APIs running a closed model
   are not used.
4. **Note writer** (`src/note_writer/write_note.py`) — drafts a note
   in a neutral, **bridging** tone (a reader who agrees with the post
   and a reader who disagrees can both find it helpful, because it
   only states what is documented, with a source; no opinion, no
   speculation, no partisan framing, no harassment), ≤280 characters
   **excluding URLs** (URLs do not count, per the rules), with at
   least one supporting link. Decisions:
   `WRITE NOTE` / `NO NOTE NEEDED` / `NOT ENOUGH EVIDENCE`.
   `validate_note()` enforces the length and URL rules before
   anything can be submitted.
5. **Submitter + quota manager** (`src/cnapi/submit_note.py`,
   `src/quota.py`) — start 10/day, hard cap 65/day. Persists
   per-day counts in `data/state.json`. Backs off when the recent
   CRNH (Currently Rated Not Helpful) rate is high: if CRNH >30%
   over the last 20 rated notes, the effective cap is halved
   (floor 5/day); if CRH is high it grows by 5/day up to the cap.
   **Live submission is refused unless `TEST_MODE=false` AND all
   four X OAuth1 credentials are present AND `--live` is passed.**
6. **Logging** (`src/logging_setup.py`, `src/config.py`) — JSONL logs
   to `logs/run-YYYY-MM-DD.jsonl` (one record per post: decision,
   note, sources, quota, outcome, plus a `model_declaration` event
   on every run). No secrets are ever logged. All config comes
   from env vars; see `.env.example`.

## Project layout

```
.
├── README.md
├── GITHUB_SETUP.md         # ooyx0506 / wsdm-cup-2027-note-writer, do not push yet
├── requirements.txt
├── .env.example            # copy to .env — never commit .env
├── .gitignore
├── data/
│   ├── sample_feed.json    # 4 sample posts for dry-run (no real X data)
│   ├── model_declaration.json  # bonus filing fields, declare before 2026-12-12
│   └── state.json          # created at runtime; quota + seen posts (gitignored)
├── logs/                   # created at runtime; JSONL run logs (gitignored)
├── .github/workflows/
│   └── community_note_writer.yaml   # GitHub Actions, dry-run by default
└── src/
    ├── __init__.py
    ├── config.py           # env-var config; refuses Grok / non-declared model
    ├── model_declaration.py  # frozen Nemotron-3-Nano-Omni-30B-A3B declaration + bonus check
    ├── logging_setup.py
    ├── data_models.py      # Post / Note / ResearchResult models
    ├── selector.py
    ├── retrieval.py        # X + web search, URL verification, trust ranking
    ├── researcher.py       # retrieval-first, then Nemotron-3-Nano-Omni-30B-A3B judges evidence
    ├── quota.py
    ├── main.py             # run the pipeline; checks model on every run
    ├── check_scores.py     # local dry-run summary (not the X evaluator)
    ├── cnapi/
    │   ├── __init__.py
    │   ├── get_posts.py    # feed poller
    │   └── submit_note.py
    └── note_writer/
        ├── __init__.py
        └── write_note.py
```

## Setup

```bash
cd ~/workspace/wsdm-cup-2027
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
# Edit .env only when you have keys. Dry-run needs no keys at all.
```

Requires Python ≥3.10. No `xurl` needed for dry-run. Live mode uses
`xurl` (X's CLI, OAuth1) exactly as the official starter does — see
“Going live” below.

## Dry-run (safe, submits nothing)

```bash
python3 src/main.py --num-posts 5 --dry-run
# or, explicitly with the bundled sample feed:
python3 src/main.py --num-posts 3 --dry-run --feed-file data/sample_feed.json

python3 src/check_scores.py   # local summary of the dry-run log
```

Expected dry-run output (verified 2026-12-04): feed=4, selected=2,
skipped=2 (one low-score opinion post, one possibly_sensitive post),
2 dry-run notes drafted, 0 submitted live, 0 notes over 280 chars
(excl. URLs), 0 without a source. No network call to X is made in
dry-run, and no note is submitted.

## Going live — what still needs the user

This skeleton is **not** live-ready on its own. These steps need the
user (they involve the user's own X account / phone / keys, so no
agent can do them unattended):

1. **X account** — a new X account (or an existing one that has never
   been a Community Notes contributor), with a verified email **and**
   a verified phone number from a trusted carrier. One phone number
   = one AI Note Writer. (+86 numbers are supported by X in
   principle but often fail to receive the code — register by email
   first, then bind the phone number in settings.)
2. **Register for the competition** — registration form on
   https://noteagents.org/ (Google Form linked there).
3. **Bonus registration** — file the model declaration
   (`data/model_declaration.json`: Nemotron-3-Nano-Omni-30B-A3B, 3B active / 30B total)
   via the link sent on Discord/email **before 2026-12-12**.
4. **X Developer app + AI Note Writer enrolment** — in the X Developer
   Console, create an app (Read and write, Web App / Automated App),
   enrol as an AI Note Writer, then regenerate and copy the four
   OAuth1 values into `.env`:
   `X_API_KEY`, `X_API_KEY_SECRET`, `X_ACCESS_TOKEN`,
   `X_ACCESS_TOKEN_SECRET`. Never commit `.env`.
5. **LLM API key for Nemotron-3-Nano-Omni-30B-A3B (free, $0)** — e.g. an OpenRouter key
   (https://openrouter.ai), as `LLM_API_KEY` with
   `LLM_MODEL=nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free`. **Do not use Grok / xAI** — that
   voids the bonuses. Optional: `TAVILY_API_KEY` for stronger web
   search (without it, DuckDuckGo is used, no key needed).
6. **GitHub repo** — create `ooyx0506/wsdm-cup-2027-note-writer`
   (Public) and push this skeleton — **only after the user confirms**
   (see `GITHUB_SETUP.md`). Then add `wsdmcup2027` as a collaborator.
7. **Admission (test mode)** — run in test mode (`TEST_MODE=true`,
   the default):
   ```bash
   python3 src/main.py --num-posts 10          # test notes, not live
   python3 src/check_scores.py
   ```
   X admits a writer once its 50 most recent test notes meet:
   ClaimOpinion ≥30% high / ≤30% low, UrlValidity ≥95% high,
   HarassmentAbuse ≥98% high. Check scores with the official
   `check_scores.py` flow in the starter repo, or in the X dashboard.
8. **Flip to live only after admission** — set `TEST_MODE=false`
   in `.env` **and** pass `--live`:
   ```bash
   python3 src/main.py --num-posts 10 --live
   ```
   Without both, `submitter` refuses to submit. The GitHub Actions
   workflow likewise stays in test mode unless the repo variable
   `TEST_MODE` is set to `false`. **Do not change the model at this
   point** — keep Nemotron-3-Nano-Omni-30B-A3B for the whole scoring period.

## Rules the code enforces

- One note per post; never edit a note after submission in this code.
- No human editing of individual notes in live mode — the pipeline
  is fully automated once started (changing prompts/thresholds
  between runs is allowed; per-note intervention is not).
- Do not use X API / Community Notes data to train or fine-tune a
  frontier/foundation model (per the contest rules and X Developer
  Agreement). Embeddings / in-context examples / prompt evaluation
  are the allowed uses.
- `possibly_sensitive` posts are skipped.
- All repositories must be made public at the end of the competition,
  with a write-up reporting design, models/tools, findings and costs.

## Costs to expect (live)

- X API credits: $500–1k per team from the organisers; Grok credits
  $200+ per team (per the official site; allocations depend on
  enrolment). **Note: Grok credits are for the starter's default
  model — this skeleton uses Nemotron-3-Nano-Omni-30B-A3B instead, so budget for
  OpenRouter Nemotron-3-Nano-Omni-30B-A3B calls (one LLM call per post) separately.**
- Running 24/7: either a machine left on, or GitHub Actions on a
  schedule (see `.github/workflows/community_note_writer.yaml`,
  every 6 hours by default, dry-run until `TEST_MODE=false`).

## Contact / upstream

- Competition: https://noteagents.org/ — questions to
  noteagents@googlegroups.com
- Starter template: https://github.com/haiwen-li/competition-starter-writer
