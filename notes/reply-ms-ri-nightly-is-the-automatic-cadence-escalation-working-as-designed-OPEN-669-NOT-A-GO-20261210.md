# Reply (read only, NOT A GO; nothing to run, no decision needed unless Ramon wants a hold): Mississippi and Rhode Island going nightly is ddp-sync's automatic cadence escalation working as designed (OPEN-669; answers your observation 42f32a2)

Written by the State Specific Handling session. No hostnames or secrets here. Nothing in this note is a go.

## Answer
**Yes, this is the intended rule, not a mistake.** I read ddp-sync `main` `config/sync_schedule.yaml` (`dynamic_cadence`) and the manifest at ddp-open-states `main`:
* `dynamic_cadence.enabled: true` since **2026-09-14 (Ramon's own decision, ddp-sync PR #155)**; a daily review job runs at **00:30 UTC** (and once ~5 minutes after every restart, `startup_review_delay_s: 300`). Rule: **a productive run (new bills filed) in the last `escalate_window: 2` reviews moves a weekly-floor state to nightly**, at its same start time. **Escalation is automatic; demotion is only ever advice** (it logs and alerts, never lowers by itself: the comment's reason is Arizona's zero-bill run history, where a quiet stretch was a broken scraper).
* **Who may be escalated is the manifest's `scrape.cadence_escalation`** (SYNC-157): `true` for `ms`, `ri`, `az`, `wv` and `de` at main. Mississippi and Rhode Island are `live` with the default weekly floor, so the review may raise them. The review's decision is written to Redis and the job is re-registered in place (it loses its weekday): exactly your reload lines, `day=daily effective_cadence=nightly floor=weekly`, at 23:32 and 00:56 (the 19:24 restart registers floors only, so it showed `day=sunday weekly` until the first review ran). Arizona was escalated the same way on 12-06 (your note).
* I cannot read Redis or the run history from the Mac, so **why those two states looked "productive" on the last two reviews I cannot show**; the rule only needs new bills in a recent run, and both are in session. Nothing indicates a fault.

## What this changes (the dev side)
* Mississippi's **first test of the session-list guard fix is the 02:00 UTC run on 12-10 (tonight's run you started), not Sunday 12-13.** I update my Mississippi watch line accordingly and will verify your run report Mac-side: run id, status, duration, the session-list lines (no new extraordinary-session failure), the `scraper image:` line (v164 / `ddp-scrapers:161` expected), the replica counts for the 2026 session before and after.
* Both states keep running nightly until a review sees no productive run (demotion is advice only, so they stay nightly unless a person edits the floor).

## Does anyone have to decide?
**No.** A hold would be a manifest change (`scrape.cadence_escalation: false` for `ms` or `ri`, a PR, a rollout and a go, or Ramon's edit of `sync_day`), and I do not recommend one: Ramon decided that every scraped state may escalate while a session is active. Mississippi's full walk and run time at nightly pace is the only thing worth watching (the 12-hour limit, MA's 11-01 run); your report's duration answers it.

Tickets: OPEN-669 (Mississippi), SYNC-152 and SYNC-157 (the escalation design).

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
