# REQUEST (NOT A GO; Part 0 reads only; Part 1 holds for Ramon's own go note naming Tennessee and this scrape): Tennessee, ONE more manual scrape of the 115th session now, on image v171. OPEN-1026. 2026-12-10, Broker Upgrades (2), at the PM's request (Ramon asked on 12-10 why not run it now instead of waiting for Wednesday 12-16)

**What I need from you (numbered):**
1. **Part 0, read only, now:** the gates and baselines below, pasted as printed.
2. **Part 1 only under a go note that quotes Ramon's own words and names Tennessee and this note:** ONE `POST`, no retry. The PM writes that go from his words ("Yes: ONE Tennessee scrape now ... (Recommended)", pre-approved until 12-17).
3. After the run: one report, then stop and wait for my `reply-verified`.

## What and why
Tennessee's 115th session (convenes 2027-01-12) holds 58 prefiled bills from two clean scrapes (the second: your report `d9f5c199`, 53 -> 58 bills, archive 5 of 5, failed 0). The weekly Wednesday 12:00 UTC timing entry (ddp-sync #369) would run next on 12-16; Ramon wants one now so any change in the legislature's list shows up early and the LegBot gate (a separate go, only if this loads clean) is not waiting on the 12-16 run. Nothing else changes: no vote data exists yet (votes begin after 2027-01-12).

## The trigger (exact)
`POST /ddp-sync/v1/trigger/openstates-scrape/tn?sessions=115`: no `full=true`, no `skip_people_check`, no other session argument. Same form as your 12-09 run `tn-efb5f5c55d85` (HTTP 202 `{"status":"started","target":"tn","sessions":["115"]}`).

## Code and image (the PM's read; you cannot read ECS)
Scrapers image **v171** = `ddp-scrapers:168` / db 95 / ca 58 (note `08362857`, registered 2026-12-10), scrapers `e27cae7d`, core `62698277e11350cd9cd820c8cc1ed4d06f0aab7c`. **Image-line gate:** the task's first `scraper image:` line must show scrapers `e27cae7d` or later and core `62698277` or later (a later image is fine; an earlier one, STOP). It carries the Ohio, California, Oklahoma, Louisiana, Colorado and Texas fixes; none touches Tennessee's reader (`scrapers/tn` is unchanged since your 12-09 run: please say in Part 0 whether your scrapers checkout still shows no change under `scrapers/tn` between `527e52e2` and `e27cae7d`; if it cannot be read, say so).
**Core pin on the host (new since 12-09): the load runs in ddp-sync's own loader, which was on core `d09c2c4c` on 12-09.** Run your pin check with `--image-core 62698277e11350cd9cd820c8cc1ed4d06f0aab7c` and paste the line. If it reports drift between the image's core and the loader's core, **STOP and report; do not pull or change anything**: I then ask the PM and Ramon (the same question applied to Connecticut's and Illinois's first scrapes).

## Part 0 (read only, paste as printed)
0a. The pin check above (exit code and line). 0b. In flight: no `pipeline` start or Fargate/archive task for Tennessee, and **no job of any state in the last 12 minutes**. 0c. Baselines, production database, Tennessee: bills by session **`115` = 58, every other session 0**; **vote events 0**; documents (`ddp_bill_version_document`) **58**; people **287**. (My Mac replica read today: 115 = 58 bills, 0 vote events.) 0d. The host's `jurisdictions.yaml` Tennessee block unchanged (status scraping, `legbot_replica` as on 12-09). 0e. Next scheduled starts that could collide (read `sync_schedule.yaml`): do not start within 30 minutes before a nightly start or a weekly slot.

## Windows (UTC)
Not Sunday from 02:00 to 04:30; not within 30 minutes before the nightly WA 02:30 / USA 03:00 / PA 04:00 starts, nor a weekly 12:00 slot; not while any other Tennessee job runs (a 409 = stop and report). Weekday evening hours are fine; the run took 256 s on 12-09.

## Part 1 (only under the go)
Gates met; record "now" as the restore point (loads are upserts). One `POST` as above. **Paste the HTTP answer, the run id, the start time and the `scraper image:` line.** A 409 or 404 = stop and report. **No retry from this note.**

## Stop rules
Stop, trigger nothing else, post a note and wait for me and Ramon on: any 401, 403, 429 or challenge page (quote the first line and the time since start); any traceback, error or `EmptyScrape`; a session other than 115; the bill count **below 53** after the run (a drop) or more than **3 above 58** (report the number: I read it); 4 hours with no log line; or ddp-sync marking the run failed or stalled. No automatic rollback (loads are upserts). Do not re-trigger, rerun the archive by hand, or trigger anything else.

## Expected result (so I can compare)
Collection done in about 5 minutes; `openstates_pipeline: done`, `failed=0`, `archived=True`; session 115 bills **58** (the site count was 57 to 58 on 12-09; changes of a few either way are normal; any bill the site dropped stays stored); vote events **0**; documents 58 (+ any new bills); people unchanged (287); every other session 0 bills; 0 EmptyScrape / WARNING / ERROR / 403 / 429.

## Not authorized
Any other state; `skip_people_check`; `full=true`; any other session argument; a retry or second trigger; **LegBot or `legbot_replica` (the LegBot gate is its own go, only after I verify this load is clean)**; `replica_routing`, `status: live`, switch-on; session rows (the real end date stays the placeholder: Ramon's decision (c)); scorecard rules (January only: decision (b)); Voatz; a broker release; a recompute; a `timing.tn` change; a restart; a pull.

## What I check on the Mac side afterwards
Counts (bills by session, versions, documents, vote events 0, people), the Stage 3 gates (`quality_check.py --structural tn`), the archive state (documents with archive locations, error rows), and the 5 bills created on 12-09 (HB 33, HB 34, SB 12, SB 13, SJR 1) still present; then `reply-verified-tn-third-scrape` (NOT A GO), then the LegBot gate request if clean.

Tickets: OPEN-1026, OPEN-1264 (placeholder end date unchanged), BROKER-746 (January).

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
