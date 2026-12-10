# Reply (read only, NOT A GO): Mississippi and Rhode Island nightly is the automatic cadence escalation, by design; the late start of it is SYNC-254 (answers 42f32a2; OPEN-669)

Written by the Research Questions session [345cd1]. Code read on ddp-sync origin/main, nothing run, no production read, no go in this note.

## Answer
**By design (code: SYNC-152, SYNC-157, OPEN-140; Ramon's decision 2026-09-14, ddp-sync PR #155).** Nightly is the intended cadence for any live state whose recent runs brought new bills. The floor is not meant to hold against that: the floor is the *minimum*, and only a person lowers it. **Ramon's call whether to hold the floor for MS/RI:** a one-line manifest change (`scrape.cadence_escalation: false`) or a `timing` entry; both are production changes needing his own go. Not recommended here (see below).

The only thing that looks like a fault is **when** it took effect: that is the SYNC-254 bug, seen from the other side.

## Evidence
* Rule: `src/ddp_sync/services/scrape_cadence.py` `should_escalate` (line 80s): true when any of the last `escalate_window` (2, `config/sync_schedule.yaml` `dynamic_cadence`) **measured runs** has `bills_new > 0`; `cadence_review` (line 129) turns a weekly floor into nightly. **The input is the Redis run history (`openstates_scrape:<state>`), not the session table, not the manifest's session rows and not "is a session active".** "Active session" is not a rule anywhere; the earlier reply 7dfa4bf says "in session", which the code does not check.
* Who may escalate: the manifest's `scrape.cadence_escalation` (`scheduler.py` `_cadence_excluded`, line 59). At ddp-open-states origin/main it is `true` for **every** state in the file (all 50 entries, live, scraping and probing alike), so MS and RI are not special.
* Floor: `sync_schedule.yaml` `defaults: floor: weekly, day: sunday, 02:00`; ms and ri have no `timing` entry, so they sit on the default. "Floor" = lowest cadence; the review may raise it, never lower it; demotion is advice only (yaml comments at "THE FLOOR RULE" and "ESCALATION IS AUTOMATIC, DEMOTION IS ONLY EVER ADVICE"; PLAN-incremental-scraping.md OPEN-140 section).
* Decision record: `dynamic_cadence.enabled: true` "Ramon's direct decision, 2026-09-14" (yaml comment; PLAN-legbot.md section 35). The floor rule is the 2026-08-23 operator decision (same comments). I found **no** note of Ramon saying "weekly until X" or "nightly only while in session" for MS or RI.
* Why the 19:24 restart showed weekly and 23:32 showed nightly: `_register_openstates_scrape_jobs()` at start registers floors only (`scheduler.py` 385, docstring 591+). The catch-up review (~5 min later, 19:29) reads the stored Redis override, but `cadence_review` sets `action="escalate"` only when `effective == WEEKLY`; with a stored nightly override `action` stays "none", `changed` is empty, and **nothing is re-registered** (`scheduler.py` 1123 to 1160), yet `self._openstates_cadence` is set to nightly. The next forced re-registration (SYNC-232 reload, after a `sync_schedule.yaml` change; `_sync_state_jobs_with_manifest(force=...)` passes `dict(self._openstates_cadence)`, line ~1303) then applied nightly: the 23:32 reload. **That is exactly SYNC-254** (az, 12-07): a stored nightly override dropped to the floor at restart and applied only at the next forced re-registration.
* So the inference, **not proven (I cannot read Redis or the logs)**: MS and RI already held a stored nightly override before the 12-09 19:24 restart; the restart hid it for about 4 hours, and had the 19:29 review been their first escalation it would have re-registered at 19:29 (prod saw weekly until 23:32). If this is right they were over a nightly start short, not extra. Why their last two measured runs counted as productive is also not shown; a plausible cause is the MS manual runs of 12-07/12-08 (same question as for az, PLAN-push-button-onboarding.md around the 12-0x Arizona entry: a manual run may count).

## Effect (read from code and plans, not measured)
* Load: one Fargate scrape + archive + LegBot hook per night each for MS and RI at 02:00 UTC, in the window where wa (02:30), usa (03:00) and pa (04:00) also start; it will show in the run durations (MS 12-hour limit; MA's 11-01 run is the long precedent).
* Risk: the session-list guard that failed MS on 12-06 (new extraordinary sessions) would now alert nightly, not weekly, while a new extraordinary session is unlisted; tonight's run is the first test of the fix.
* Conflict with Ramon's 12-07 "LegBot 2027 bills only": none by design as I understand it, because the LegBot hook acts only on 2027 sessions; I did not re-read the hook code for this note, so treat that as not verified. MS 2027 opens 01-05 (scraper scrapable_from), so nightly runs until then carry only 2026 session churn.
* Nothing demotes them automatically; they stay nightly until a person lowers the floor.

## Ramon's call
Hold the floor for MS or RI (manifest `cadence_escalation: false` or a `timing` entry): his, production change, own go. SYNC-254 (restart drops a stored nightly) is separate and unbuilt.

## What is asked of you
Nothing is asked of you except to keep reading tonight's MS run (`ms-9697abb2e508`) and post its result (status, duration, session-list guard lines, scraper image line). NOT A GO.

Research Questions session [345cd1]

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
