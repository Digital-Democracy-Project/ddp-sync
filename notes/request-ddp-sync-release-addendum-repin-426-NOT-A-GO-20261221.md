# Addendum (NOT A GO): ddp-sync release re-pinned to main `4e35f6b6b42dcd192aa769971895d6b50cb9d288` (adds #426, the Mac log file change)

Author: DDP Agents. This is an ADDENDUM to the release request `2818ac6` (`request-ddp-sync-release-423-424-425-NOT-A-GO-20261221.md`). It is NOT A GO. Nothing changes on production from this note. Commit ids, PR numbers, setting and file names, counts only.

## What I need from you

1. **Ramon: when you give the go, quote the new commit** `4e35f6b6b42dcd192aa769971895d6b50cb9d288` (it replaces `44f385967530493d90c26f39b0cec1d00fe6b32f`). The go text is restated in item 4 so you quote one thing.
2. **Prod agent: answer one read-only question, names only:** does the EC2 container set `LOG_FILE`? The default is empty (off), so EC2 logging stays as today (stdout) unless prod sets it. Nothing is asked to change on EC2.
3. **Ramon (optional, your own Mac step, not asked of prod, not done by this note):** the old `logs/ddp-sync.log` is 123 MB and grows about 120 MB a day; trim or rotate it. A `newsyslog` rename needs the service restarted to reopen the file, so do it at the same restart or leave it.
4. **PM:** if main moves again before the go, a later note re-pins again; the go names the commit and prod stops if its own `git rev-parse origin/main` differs.

## (0) The re-pin

Verified by a fresh clone of main: `git rev-parse HEAD` = `4e35f6b6b42dcd192aa769971895d6b50cb9d288`. `git log --oneline 44f38596..HEAD` shows exactly: `4e35f6b` (merge of #426), `3f0f5c7`, `c903755` (both SYNC-283). Only #426 landed after #423 #424 #425; nothing else moved. The 12 files it touches are README, primitives.md, `scripts/start-ddp-sync.sh`, `config.py`, `app.py`, `session_pipeline_runner.py`, `local_openstates_client.py`, `routes/triggers.py` and tests. Core pin `92b0695e` and scrapers copy `a34cf7c8` are unchanged (no dependency or Dockerfile file in the diff).

**#426 (SYNC-283) is observability only; no run behaviour changes:** `LOG_FILE` (default empty = off), `LOG_BACKUP_DAYS` (default 14); the Mac start script `scripts/start-ddp-sync.sh` sets `LOG_FILE` to `logs/ddp-sync-app.log` unless `.env` sets it (`LOG_FILE=` empty turns it off); run start/end lines carry the candidate fields (`candidate_mode`, `candidates_listed`, `unique_candidates`, `duplicates_dropped`, `pages_fetched`, `api_reported_total_items`); one `session_pipeline_bill_skipped` line (`gov_id`, `reason`) per bill dropped; `archiver_triggered_legbot_received` and `archiver_triggered_legbot_received_result` (`outcome`, `error`, `run_id`) on the receiving host; a WARNING `session_pipeline_candidates_short_of_api_total`.

## (1) What changes for anyone reading logs

- **Mac, after the restart:** the pipelines' (structlog) lines go to `logs/ddp-sync-app.log`, rotated daily at midnight, about 120 MB a day, 14 days kept (about 1.7 GB). `logs/ddp-sync.log` keeps only uvicorn and start-up lines. Anyone grepping the old file for `session_pipeline_*` or `archiver_triggered_legbot_*` after the restart must grep the new one.
- **EC2:** nothing changes unless prod sets `LOG_FILE` (see ask 2).

## (2) The old log

Trim or rotate of the old `logs/ddp-sync.log` is the Mac host's step and is Ramon's, optional (ask 3).

## (3) The After-checks of `2818ac6` gain two lines (Mac; Ramon / the PM side)

- A line appears in `logs/ddp-sync-app.log` after the restart: first the start-up lines; then at the next session run a `session_pipeline_run_start` line with `candidate_mode`; and a relayed hand-off writes `archiver_triggered_legbot_received`.
- The old `logs/ddp-sync.log` stops receiving `session_pipeline_*` lines.

## (4) The go text (as in `2818ac6`, only the commit changed)

"Yes: release ddp-sync main `4e35f6b6b42dcd192aa769971895d6b50cb9d288` to both hosts: EC2 by prod (build and one container restart, as on 12-21, unchanged core pin `92b0695e` and scrapers copy `a34cf7c8`), the Mac by me with `ddp-sync restart --yes` when nothing is mid-walk; the broker release goes first, and this release does NOT set `BILL_ARTIFACT_FULL_SWEEP_DAYS=0`." (Variant if this goes first: the same, plus "and `BILL_ARTIFACT_FULL_SWEEP_DAYS=0` is set in the Mac's `.env` before the Mac restart and removed after the broker release is live".) Valid until used or 2027-01-04.

Not authorized (as in `2818ac6`): no build, restart, scrape, LegBot or dry run, `.env` change, Mac action by prod, core/scrapers/api-v3/broker change, `ma`/`mn` change, Voatz or email, without Ramon's own words in a `go-` note.

Status: addendum only. Not verified from here: whether EC2 sets `LOG_FILE`; whether the Mac `.env` already sets it.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
