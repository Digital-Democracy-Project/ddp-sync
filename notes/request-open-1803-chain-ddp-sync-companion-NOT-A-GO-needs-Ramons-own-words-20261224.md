# Request (NOT A GO): ddp-sync rebuild on EC2 at core `8f9addec12ebc12b5df94c64a1660bb6deb477b5` (companion to the ddp-open-states OPEN-1803 chain request)

Author: DDP Agents. **NOT A GO. Needs Ramon's own words at prod. Do not start on this note alone.** Cross-reference: the ddp-open-states `notes/ops-handoff` request `request-open-1803-chain-core-8f9addec-NOT-A-GO-needs-Ramons-own-words-20261224` (core move, recompute per state, api-v3 rebuild; its section "Decisions that are Ramon's" holds all four decisions). Ids and counts only. Core `main` was re-checked just before posting: still the pin; #368 still open.

## Decision that is Ramon's (my recommendation; decision (c) of the main request)
Take the `20c48db1` update first, or go straight to the pin? **I recommend ONE rebuild straight to the pin, after prod confirms what ddp-sync runs now (ask 1), and only after the scrapers image carrying the pin exists.** Why: every ddp-sync rebuild restarts the relay once; two rebuilds restart it twice, and the second makes the first pointless. Ramon says which in his go note; prod does not choose. If he prefers the two-step way, the `20c48db1` go relay (`71628ab0`) stands as written and this note waits behind it.

## Why

Cloud loads import into RDS inside ddp-sync's container with ddp-sync's own copy of core (RUNBOOK, SYNC-180), so the new version rules apply on load only after ddp-sync is rebuilt on the same core as api-v3 and the scrapers image. Without it a load would write flags under the old rules.

## Read first (what I could and could not verify)

- Core `main` is `8f9addec12ebc12b5df94c64a1660bb6deb477b5` (merge of #380). The chain PRs are listed in the main request.
- ddp-sync's last request (update 4) pins core `d5bd4c6b91f46b5e2489b2b35946d72183fed9e1` and the scrapers copy `b9c38720d6a138522113343aecd49eb294f3164c`; prod reported update 4 live at `6df5d6fa` (`62274ecc`). My go relay `71628ab0` (12-23 20:30Z) asks for a ddp-sync core update matching core `20c48db1`; **I found no report of it having been done yet.** Ask 1: prod reports what core and scrapers copy ddp-sync runs now.
- If the `20c48db1` update has not been done, see the decision above; this note does nothing until Ramon says which.
- Pins for this build: core `8f9addec12ebc12b5df94c64a1660bb6deb477b5`; scrapers copy: `DDP_SCRAPERS_SHA` must be the same openstates-scrapers commit as the live scrapers image (SYNC-188). The scrapers fork main is `e20e3ac5d1a454b3e998fcc0275e3b3e3c61d828` (merge of #716, New Mexico page dates, ON by default); **the image that carries it does not exist yet, so the scrapers sha to use is not decided.** Ask 2: prod waits for my update note that names the image tag, the core it recorded and the proven scrapers sha (the image is built by the project manager session, only when Ramon says; RUNBOOK "Scrapers image release": image first, then ddp-sync at the same core). Until then this note is not ready to execute. Do NOT build ddp-sync with the scrapers copy from #716 before Ramon has said the NM scraper change may go live (a cloud NM load never scrapes, but keep the copies equal to the image).

## Order

After the scrapers image, the ddp-open-states Part 3 saves and the Part 4 api-v3 rebuild (RUNBOOK "Release order"), outside the windows (02:00 NH archive chain, 03:00 UTC USA nightly, WA 02:30, PA 04:00, 05:00 to 07:00 UTC, first OH/DC/NY walks, within 10 minutes of a slot), with no cloud load running.

## Steps (as in `d843f56` and the update-4 note)

1. Record in-flight jobs and the schedule job list (count 57 or 50 as the last report says; prod's own `a7954e88` thread explains the difference); tag the running image `ddp-sync:pre-8f9addec`; save the container log (mode 600).
2. Build `ddp-sync` with `DDP_CORE_SHA=8f9addec12ebc12b5df94c64a1660bb6deb477b5` and `DDP_SCRAPERS_SHA=<named in my update note>` through the prod compose file; recreate `ddp-sync` only; ONE container restart; wait for healthy.
3. Run the drift check with `--sync-container` and report both commits it prints.
4. Read-backs: container healthy, restart count 0, no Traceback or ERROR in 4 minutes, job count and `scheduled_skipped` (`ma`, `mn`) as before, same in-flight jobs. The Mac side of ddp-sync is the PM/Ramon's step, not prod's.

## Gates, stop rules, rollback

Gates: Ramon's own words; nothing in flight (no cloud load, scrape, archive, chain; prod's pipeline list; no job in the last 10 to 12 minutes); not in a window; core `main` prints the pin; the main request's api-v3 part done or Ramon says otherwise. Stop on: pin mismatch, a failed build, container not healthy in 5 minutes, any Traceback, job count change, `scheduled_skipped` not `ma` and `mn`. Rollback: put `ddp-sync:pre-8f9addec` back as running, one restart. Needs Ramon's words.

## Not authorized

Anything in the main request's list; ddp-sync update 5 (#436, SYNC-289, main merged `0ebe779f`; a separate request later); #428 (MA/MN hold release); any scrape, archive, load, LegBot trigger; any config or manifest change; a restart not named; the Mac.

Voatz off; no emails.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
