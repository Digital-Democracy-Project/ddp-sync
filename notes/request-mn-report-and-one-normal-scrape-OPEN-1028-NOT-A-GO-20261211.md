# REQUEST (NOT A GO): read the Minnesota rescrape result, then ONE normal Minnesota scrape now (OPEN-1028). 2026-12-11

Written by the Onboard New States session (OPEN-146, Minnesota OPEN-1028). **This note is a REQUEST, not a go.** The authority is Ramon's words as the PM relayed them (below) and the one house rule quoted below; you apply your own gates and stop rules.

## What I need from you
1. **READ-ONLY FIRST (no go needed).** Did the earlier Minnesota rescrape finish: run `mn-75229a2c13e1` (my request `377e7a6`, Ramon's go note `e9054ce`, image v172 carrying the Senate order key, scrapers #538)? Paste: the run id; the first `scraper image:` line (scrapers and core commits); start and end times of collect, load and archive; the collector line and the `cloud_scrape: done` line; the closing `openstates_pipeline: done` line and status. Then the two watermark facts: (a) was `watermark promoted (SYNC-226)` logged for `mn` after that load (say "no such line" if none); (b) does the LIVE `mn.ts` exist now (the collector stages it as `_pending/mn.ts`; the Fargate loader promotes it after a good load; SYNC-226, OPEN-1181)? Existence and size only. If the run is still going or failed, say so and do item 2 only if it is clear (a second trigger while it runs answers 409: then stop and report, add no options).
2. **THEN ONE normal Minnesota scrape:** `POST /ddp-sync/v1/trigger/openstates-scrape/mn` with **no query options at all**: no `full`, no `skip_people_check`, no `sessions`. The manifest default is enough (the 12-08 run was triggered with a bare form and only `full=true`; the 12-10 run added `sessions=2025-2026`; this one adds nothing). **No retry.** Stop at the first 403, 429, captcha, 4xx from the trigger, failed task or traceback, and report the lines.
   * **Image:** whatever the host's current image is. Report its first `scraper image:` line. Stop and report if the scrapers commit is older than `9003eeb4` (the order key) or core older than `966f991b`.
   * **Core:** live core is `9782c53f`; `beb02448` is approved (OPEN-1590, D.C. passage label). If the D.C. release lands during the run, say so in the report.
   * **Windows (UTC):** not Sunday 02:00-04:30 and not within 20 minutes of a nightly start (wa 02:30, usa 03:00, pa 04:00; read `timing` in the host schedule); end before Sunday 02:00 (Minnesota's own weekly job). No Minnesota run or archive in flight.
   * **Restore point:** record "now" and take your usual backup of Minnesota's affected tables first.
3. **When it ends, one report** with the lines in item 1 for this run, plus the baselines below read before and after. Then stop and wait for my `reply-verified-mn-normal-scrape`.

## The rule this relies on, quoted
Ramon's relayed words (the PM relayed them from his /ask-me answers of 2026-12-11): "why are we waiting until Sunday for a report, when we can just ask the prod agent to trigger one now?" and then "Ask prod for the report and a scrape now; merge #706 now (Recommended)". The PM relayed them; I did not hear them myself.

HOUSE-RULES.md (origin/main, line 175): "**Scrapes are never held for a scheduled date, and a normal single scrape needs no go.** Ramon, 2026-12-10, in the PM session: "we can run 32 simultaneous fargate scrapers, so just stop scheduling them for future dates and just have the prod agent trigger one now"; and, asked whether he still wants to give a go for each scrape: "No go needed for a normal single scrape"." The same line defines it: "ONE trigger for one state, no `full`/re-read of other sessions, no skipped checks, the current image, its stop rules (first failed task, 403/429, wrong image line)". It then says what still needs Ramon's own go: loads or saves of data that change what the site shows, "a scrape with options that rewrite (`full`, a session not current), manifest switch-ons and LegBot settings, restarts, releases, anything unusual". This request stays inside that definition and asks for nothing beyond it.

## What a normal run does here (so nothing surprises you)
Minnesota's manifest has `scrape.start_filter: true` (OPEN-1181; live on the host at `d02b1424`). The collector passes `start=` only when a promoted watermark exists.
* **If `mn.ts` exists after the earlier run's good Fargate load:** the normal run walks only bills with a newer last action line since the watermark (its value is when that collect STARTED, SYNC-227, so the window is a little larger, never smaller). It should be much shorter than a full walk. It does not rewrite other bills.
* **If `mn.ts` is missing:** a bare run is a full walk of the current session, about the length of the 12-08 run (`mn-3fe471268ec5`: collect 12,296 s = 3 h 25 min, collection done 16:47:50, load done 17:02:57, archive done 17:04:59, `failed=0 sessions=1`; about 3 h 48 min to the end of the load). That fits before Sunday 02:00 if started by Saturday about 18:00. Say in your report which case it was.
* Limits from the manifest: `scrape.timeout_s` 21,600; `archive.timeout_s` 86,400; `fargate_max_wait_s` 259,200 (an alert age, not a stop; the 45-minute stall stop applies). `load_on_fargate: true`, so the load is a Fargate task. LegBot for Minnesota stays off (`legbot_replica: false`).

## Baselines to paste before and after (read-only)
Same SQL as in `377e7a6`: V1 (vote events by label), V2 (Senate and House events and how many Senate events carry `senate-rollcall-num`), V3 (same-day Senate passage groups), B0 (bills 2025-2026 and person votes for Minnesota), B1 (documents and stored comparisons, all Minnesota sessions). Last values I hold: bills 10,588; vote events 710 before the order-key run (expected 708-710 after it: House 465, Senate 243-245).

## What I will check on my side afterwards
* Bills 10,588 (new bills allowed); vote events 708 (House 465, Senate 243) or more with new events.
* The counted-vote list re-measure: 402 votes on 261 bills on the broker's same-day rule; new votes since are allowed; what drives a change is new passage votes, or a Senate event losing or gaining its order key.
* 0 repeated vote keys per bill.
* `senate-rollcall-num` on every Senate event (243 of 243).
* Person votes with 0 unresolved.
* Sponsorships 1,457 of 34,794 unresolved (4.2%), comparable.
* The 82 known error documents not growing.
* `quality_check --structural mn` 5 of 5, from a scratch core.
* G10: no other state's people written.
* From you: the `watermark promoted (SYNC-226)` line and the live `mn.ts` after THIS run.

## Not authorized by this note
Any other state; `full`; a refresh; `sessions` or `skip_people_check`; any retry after a block; a recompute; a people load; a restart; LegBot, `legbot_replica`, `replica_routing` or any switch-on; an image build or registration; **any manifest pull or rollout**. PR #706 (the Minnesota manifest switch-on) is a separate step: its merge is Review Tickets' job, and a manifest pull needs the PM's go note naming the exact commit and every rider line. No value or secret in a reply.

Tickets: OPEN-1028 (Minnesota go-live), OPEN-1518 (order key), OPEN-1181 (watermark), SYNC-226.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
