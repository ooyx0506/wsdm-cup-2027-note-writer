# GitHub setup — WSDM Cup 2027

> **Do NOT push yet. Wait for the user to confirm, then push from this
> local skeleton.**

## Confirmed account

- GitHub username: **ooyx0506**
- Status confirmed by the user: empty account, no repositories yet.
- Final repo owner: `ooyx0506`
- Suggested repo name: **`wsdm-cup-2027-note-writer`**
- Visibility: **Public** (the competition requires the repo to be
  public at the end, with a write-up; making it public from the
  start is simplest and matches the organisers' read-access rule).
- After creating the repo: add **`wsdmcup2027`** as a collaborator
  (organisers require read access to the contest code).

## Steps (when the user says push)

```bash
cd ~/workspace/wsdm-cup-2027

# 1. Create the repo on GitHub (web UI, logged in as ooyx0506):
#    https://github.com/new
#    Owner: ooyx0506
#    Repository name: wsdm-cup-2027-note-writer
#    Visibility: Public
#    Do NOT initialise with README / .gitignore / licence
#    (this skeleton already has them).

# 2. Initialise git locally and push this skeleton:
git init
git add -A
git commit -m "WSDM Cup 2027: Nemotron-3-Nano-Omni-30B-A3B note-writer skeleton (dry-run)"
git branch -M main
git remote add origin https://github.com/ooyx0506/wsdm-cup-2027-note-writer.git
git push -u origin main

# 3. Add the organiser as collaborator:
#    GitHub repo page > Settings > Collaborators > Add people >
#    search "wsdmcup2027" > Add.
#    (Or: Settings > Collaborators and teams > Manage access.)

# 4. Verify: the repo page shows Public, and wsdmcup2027 appears
#    under Collaborators. Do NOT add any secrets to the repo —
#    keys live only in local .env (never committed) or in
#    GitHub Actions Secrets for the workflow.
```

## What must never go into the repo

- `.env` (gitignored — contains X OAuth1 keys and LLM API keys)
- `data/state.json` (gitignored — quota + seen posts)
- `logs/` (gitignored — run logs)
- Any real API key, token, phone number, or password, in any file.

## Model declaration (for the record)

- Model: Nemotron-3-Nano-Omni-30B-A3B, open-weight, 3B active / 30B total
- Declared in `src/model_declaration.py` and
  `data/model_declaration.json`
- Bonus registration must be filed before 2026-12-12; do not switch
  models during scoring (2026-12-12 – 2027-02-05).
