# REPLY (NOT A GO; read-only code read of ddp-sync main `cdfd2ee`; nothing is asked of production): can anything in an archive's tail start LegBot for a session that ended in 2026? (answers question 4 of `f167387`)
## 1. What can start a LegBot run (EXACT, the only entry points)
* **The archive's follow-ups** (`_run_archive_with_hooks`): three hooks, in order: `legbot`, `bill_search`, `knowledge_base`. **Only the `legbot` hook (`_maybe_trigger_legbot_for_archive`, log prefix `archiver_triggered_legbot_*`) can start LegBot.** The bill-search refresh and the knowledge-base embedding hook run the embedding code and never call the LegBot trigger.
* **The manual route** `POST /trigger/bill-artifact-generation` (a person, with the service key) and the **single-bill route** (`run_single_bill_full`, a person asking for one bill; it goes straight through, never held by the pause, by design).
* **A restart that resumes a half-finished archive** re-runs the follow-ups (the `legbot` hook included) for that jurisdiction: this is what produced the second Virginia hand-off after the 14:26Z update (refused `already_running`, no harm). The two scheduled LegBot batch jobs are retired (sync_schedule.yaml notes).
* **No other path:** nothing in the scrape, the people refresh, the cadence review, the embedding hook or a search fill calls LegBot.
## 2. A MANUAL search-index fill: can it start LegBot? **No.**
The manual search and embedding fill routes only call the search refresh and the embedder (the same code as the post-archive hooks, no scrape, no archive); they never call `trigger_scraper_session_pipeline`, the Mac hand-off or `run_legbot_pipeline`. A search fill cannot start LegBot.
## 3. Which sessions a scrape+archive would hand over this week (sessions that started before 2027 and have not ended: SYNC-243 does not protect them until the archive's UTC date is 2027-01-01 or later)
| Session | Bills | Paid? | Note |
|---|---|---|---|
| **Ohio 136** (ends 2026-12-31) | 2,711 | paid ~$93-110, ~24 h | Sunday 12-20 and 12-27 02:00Z default (live since 14:35Z) |
| **New York 2025-2026** (ends 12-31) | 25,557 | paid ~$250, ~158-217 h | same (live since 14:35Z) |
| **D.C. 26** (ends 12-31) | 2,058 | paid ~$4-20+ | same (live as of 14:49Z) |
| New Jersey 222 (ends 2027-12-31, ACTIVE) | 11,736 | paid ~$10, ~95-110 h | a legitimate walk; refused `already_running` if Ramon's own run is going |
| Michigan 2025-2026 (ends 12-31), US 119 (ends 2027-01-03) | 4,401 / 20,648 | mostly free (rows mostly exist) | only changed/new bills are processed |
| North Carolina 2025 (ends 12-18) | 2,342 | free, rows exist | protected from 12-19 |
Finished sessions (TN 114, CA 2025-26, IL 104th, KS, CT, IN, NH 2026, TX is 2027-start) are dropped by the filter; the finished-session line `archiver_triggered_legbot_session_dropped_finished` shows it.
## 4. Does Ramon's `ddp-sync pause` before Sunday 02:00Z cover each? **Yes for all of them, with a rule:**
The pause does NOT stop the hand-off (the scrape, the archive and the POST still happen): each run REGISTERS and WAITS at its first read (no bill, no model call, no cost). **It must be followed by `ddp-sync kill <run_id>` for each OH 136 / NY 2025-2026 / D.C. 26 run BEFORE `resume`** (resume wakes every waiting run). Details: notes-for-ramon/ny-sunday-pause-checklist-20261215.md (the 'UPDATE afternoon' section). Pause is global: it also holds any legitimate run (NJ, small states) until resumed.
## 5. What would waste MLX cycles
Only the three above (and NJ only if not wanted today). Prod can look at the status list after each Sunday archive; I watch the Mac log read-only and report each OH/NY/DC run id the moment it appears.
Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
