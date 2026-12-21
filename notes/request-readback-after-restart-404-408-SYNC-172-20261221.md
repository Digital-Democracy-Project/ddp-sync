# Request (NOT A GO): read back after the ddp-sync update + safe restart that carries #404 and #408 (SYNC-172)

This note asks for READ-BACK only. It approves nothing. The update and restart are already covered by Ramon's own words in `ecce2fc` (one update, one restart, after #404 and #408 are merged; ddp-sync main is `19faaf22`). Nothing below changes production.

## What I need from you

After the restart, please read and report exactly these, as plain text lines (counts and ids only):

1. **The script's own lines.** Paste every line `scripts/ddp-sync-safe-restart` printed (the screen and `/var/log/ddp-sync-safe-restart.log` carry the same lines, each with a UTC time). A clean run reads, in order: `step 0, checks`; the `LegBot pause: ...; resume limit: ...` block (one `run <id> (<state> <session>): ..., resumed N time(s) of M` line per run in flight, then `cloud jobs in flight: 0; other running work: 0`); `step 1: pause`; `step 2: wait until paused`; `step 3: git pull --ff-only origin main` and `commits pulled: ...` (expect the #404 and #408 commits and `19faaf22` as HEAD); `step 4: launchctl kickstart -k ...`; `step 5: wait for ddp-sync to answer ..., then resume`; `step 6: check every run that was running` with one `run <id>: running|queued|completed|partial, resumed N time(s)` line each; last line `done: ddp-sync restarted and resumed; N LegBot run(s) running again, none lost.` and exit 0. Also say: was any LegBot run paused and resumed (N above), and quote any `resume_count` and `paused_resume_count` you see in `ddp-sync status` for those runs (SYNC-276: a restart made while paused does not add to `resume_count`; it adds to `paused_resume_count`; expect `resume_count` unchanged and `paused_resume_count` up by 1 for each run that was in flight). A `--dry-run` first is allowed and changes nothing.
2. **The schedule, from the new code.** (a) The output of `scripts/scheduled_state_jobs.py` on the new checkout (it prints `scheduled <state> <day> <hh:mm>` lines, then a last line `52 scheduled, 0 held`). (b) The running service's `GET /ddp-sync/v1/schedule` (no key needed): an object `{status: "running", jobs: [{id, name, next_run, trigger}], openstates_cadence: {...}}`; the job ids are `openstates_scrape_<state>`. Report, for each state, the `trigger` text (day and hour) and `next_run`, plus the `openstates_cadence` map. Compare with the table below. Expected, in words: only ny, oh, dc on Sunday 02:00 UTC; nj Monday 13:00; de Thursday 18:00; vt weekly floor Tuesday 16:00 (nightly at 16:00 UTC while the cadence has it nightly); ut unchanged (Tuesday 12:00 floor; nightly at 12:00 if raised); nightly and unchanged: in 01:30, wa 02:30, usa 03:00, pa 04:00.
3. **usa carries both Congresses.** In the checkout, `config/sync_schedule.yaml` under `openstates_scrape.timing.usa` must read `sessions: ["119 chamber=lower", "119 chamber=upper", "120 chamber=lower", "120 chamber=upper"]` (quote the four entries). `ddp-sync` does not print the list when it registers the job (the `openstates_scrape: registered` line has only floor, effective_cadence, day, start_utc), so the proof is the file plus the next usa run: its end line `openstates_pipeline: done jurisdiction=usa status=completed ... sessions=4 failed=0 ...` (it was `sessions=2` before). Also note that the scrapers image must be v214 or newer for the 120th (comment in the YAML): say which image tag the scraper runs. If `sessions=4` shows `failed=2` for the 120 entries before 2027-01-03, report it; do not change anything (the 120th session may not exist in the scraper before it starts).
4. **No missed and no doubled run in the changeover.** Sunday 2026-12-27 02:00 UTC is the first Sunday after the restart: only ny, oh and dc should start a scrape that day (the nightly states in, wa, usa and pa run as nightly, as every day). Every other weekly state runs once on its new day in the week of 2026-12-22 to 2026-12-27 (or the week after the restart, whichever you define). How to read it: for each state count the lines `openstates_pipeline: starting jurisdiction=<state>` and `openstates_pipeline: done jurisdiction=<state> status=... duration_seconds=...` per UTC day (also the flow record `openstates_scrape_<state>`, fields `started_at`, `completed_at`, `status`). Expected: exactly 1 `starting` and 1 `done` per state per its day, 0 on other days (nightly-cadence states excepted: see below). Do NOT count `session_pipeline_run_start` / `session_pipeline_run_end` for this: those are the LegBot session runs, a different thing (one per bill session handed to LegBot), useful only as the Mac-side hand-off check. Report any state with 0 or 2.
5. **Tesseract reinstalled** after the restart: say the command's own output line for the version (for example `tesseract --version` first line) and where it runs.
6. **STOP rules (report, change nothing):** any refusal by the script (`REFUSED: ...`, a non-zero exit, `STOPPED before the restart`, `PROBLEM:`, `WARNING: could not resume`: report the exact line; never work around it, never use `--yes`: that is Ramon's alone); any state listed twice or missing in the schedule (expect 52 `scheduled`, 0 `held`, each state once); any state on Sunday that is not ny, oh or dc; usa without the 120 entries; any run already in progress that the restart would cut (the script refuses on a Fargate job, a sync task, other running work or a run at its resume limit: report which).

**Expected schedule (from the merged #404 and #408 `config/sync_schedule.yaml`, `openstates_scrape.timing`; UTC; "weekly" = floor, dynamic cadence may raise to nightly at the same hour):**

| state | day | hour UTC |
|---|---|---|
| in | nightly | 01:30 |
| wa | nightly | 02:30 |
| usa | nightly | 03:00 |
| pa | nightly | 04:00 |
| ma | Monday | 12:00 |
| nj | Monday | 13:00 |
| ar | Tuesday | 12:00 |
| ut | Tuesday | 12:00 |
| va | Tuesday | 12:00 |
| mn | Tuesday | 13:00 |
| hi | Tuesday | 14:00 |
| sd | Tuesday | 15:00 |
| vt | Tuesday | 16:00 |
| id | Tuesday | 17:00 |
| ca | Tuesday | 18:00 |
| az | Wednesday | 12:00 |
| nc | Wednesday | 12:00 |
| nh | Wednesday | 12:00 |
| tn | Wednesday | 12:00 |
| me | Wednesday | 13:00 |
| mo | Wednesday | 14:00 |
| ks | Wednesday | 15:00 |
| ri | Wednesday | 16:00 |
| ms | Wednesday | 17:00 |
| mi | Wednesday | 18:00 |
| la | Thursday | 12:00 |
| ne | Thursday | 12:00 |
| wi | Thursday | 12:00 |
| mt | Thursday | 13:00 |
| ok | Thursday | 14:00 |
| il | Thursday | 15:00 |
| ak | Thursday | 16:00 |
| nm | Thursday | 17:00 |
| de | Thursday | 18:00 |
| al | Friday | 12:00 |
| ga | Friday | 12:00 |
| sc | Friday | 12:00 |
| md | Friday | 13:00 |
| ky | Friday | 14:00 |
| ct | Friday | 15:00 |
| co | Friday | 16:00 |
| fl | Friday | 17:00 |
| wy | Friday | 18:00 |
| nv | Saturday | 12:00 |
| or | Saturday | 12:00 |
| ia | Saturday | 13:00 |
| wv | Saturday | 14:00 |
| tx | Saturday | 16:00 |
| nd | Saturday | 17:00 |
| dc | Sunday | 02:00 |
| ny | Sunday | 02:00 |
| oh | Sunday | 02:00 |

That is 52 states. Two corrections to what you might expect: (1) the "one start per hour" layout holds for the 13:00 to 18:00 slots on each day (Tuesday to Saturday; Saturday has no 15:00 start, tx is 16:00); the older 12:00 slots stay shared (Tuesday ar, ut, va; Wednesday az, nc, nh, tn; Thursday la, ne, wi; Friday al, ga, sc; Saturday nv, or): that is as merged, not a fault. (2) Nothing weekly starts inside Sunday 02:00 to 04:30 except ny, oh, dc. The nightly jobs (in 01:30, wa 02:30, usa 03:00, pa 04:00, and any cadence-raised state at its own hour) also run on Sundays as on every day: expected.

**Nightly by cadence (do not count as "doubled"):** per your note `f4e4f13` (2026-12-15) sc, tn, ut and vt were raised to nightly by the cadence review; they run every night at their hour above (ut 12:00, sc 12:00, tn 12:00, vt 16:00 now). Report the current `openstates_cadence` map; any other state in it as nightly is also expected extra runs.

## Not authorized (still)

Any other ddp-sync change or restart; #410; any scrape, load or manual trigger; any pause or resume beyond what the script itself does; `--yes`; anything on a state's data; any other file change in the checkout. The approval ends when used or on 2027-01-04.

## What I check on the Mac side afterwards (read-only)

From the replica: for each state, the next archive of its documents lands on its new day (a new archive batch dated that day UTC, none on its old Sunday); the usa archive after the first run with the 120 entries; the LegBot hand-offs follow each state's scrape by hours, one or two states per day, none on Sunday except ny, oh, dc. I report any state whose archive lands on the wrong day or twice. I run nothing against production.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
