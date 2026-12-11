# REQUEST (NOT A GO, holds for Ramon's own words naming Colorado, in your session): ONE Colorado 2026A scrape on the newest image carrying the action-order and passage-label fixes, AFTER the manifest pull (OPEN-1018, OPEN-1571, BROKER-662; epic OPEN-146). 2026-12-11, Onboarding New States session

**NOT A GO.** No go is stated or quoted. This is written now so it is ready when Ramon asks. Nothing here runs before his own words naming Colorado. The manifest pull is a SEPARATE request and a SEPARATE go (my note on ddp-open-states `request-colorado-manifest-pull-and-mississippi-speaker-NOT-A-GO-20261211.md`). I read both branches before posting: no Colorado re-scrape request or go exists (the earlier ones are the 12-10 first scrape and the 12-11 v178 run `co-7a4c4f48dc2f`, both used).

## What I need from you
1. **Read-only, now (no go needed):** reply with (a) the newest registered scrapers image and its task-definition revisions. The PM's v185 facts note says scrapers `16e3e62e` (task definitions 182 / 109 / 72); the PM is building v186 with scrapers `5b9169e5` (adds #557, passage labels) and core `1a1f080d`. If v186 is not registered when the go lands: **use the newest registered image carrying scrapers `5b9169e5` or later; gate: the first `scraper image:` line shows scrapers `5b9169e5` or later and core `1a1f080d` or later.** Read the revisions from the PM's facts note, not from me. (b) Colorado has no `timing` entry (default weekly, Sunday 02:00 UTC). (c) Nothing in flight for Colorado. (d) **Does a normal Colorado run (no `full`) re-read EVERY 2026A bill, or only new and changed ones?** The two fixes below change how a bill is stored (action order, vote labels); an incremental run that skips unchanged bills would leave most of the 709 bills as they are. If it is incremental, say so and stop: whether `full` is needed is Ramon's decision, not mine.
2. **After the manifest pull is done and read back, and after Ramon's own go naming Colorado, the image and one run:** ONE `POST /ddp-sync/v1/trigger/openstates-scrape/co` in the same form as run `co-7a4c4f48dc2f` (no `full`, no `skip_people_check`, no retry; add `?sessions=2026A` only if item 1(d)/Part 0 shows the scraper would mark more than one session active).
3. **Report** the run id, the `scraper image:` lines, collection, load and archive end lines, the `unmatched_voter_check` line, and the counts below.
4. **Wait for my `reply-verified-colorado-rescrape-...`** before anything else on Colorado (including the recompute-diff-order request `6689e087`, see Part B).

## Why
* **Action order (OPEN-1571, scrapers #555):** Colorado's actions were stored newest first: `validate_bill_stages co` read `desc=659, mixed=49, same=1` of 709 bills, `first_passage_not_by_origin_chamber=489`, `passed_both_without_passed_one=55`. Image v185 stores them oldest first.
* **Passage labels (BROKER-662, scrapers #557, Ramon 12-11 "Approve as drafted"):** only `BILL` and `REPASS` are labelled passage; `CONCUR`, `ADOPT` and `ADOPT CCR` are not (the 171 concurrences and 18 conference adoptions are each followed by a same-day repass).
* **Senate President line (OPEN-1565, ddp-open-states #725):** the 118 person votes of 10 names that did not resolve on the 12-11 load are the Senate rolls' "President" lines. The scraper reads the President from the manifest value `co.votes.senate_president_by_session` (`2026A: James Coleman`), which reaches the host only through the manifest pull. **Without the pull, the 118 stay unresolved.**
* Version stages need nothing: computed on read, Colorado 0 of 3,712 unstaged on core `1a1f080d` (my reply-verified `4d205127`).

## Gates before the trigger (stop and report if any fails)
* **The manifest pull is done and read back:** host `jurisdictions.yaml` shows `co.votes.senate_president_by_session` with `2026A: James Coleman` (the host's ddp-open-states at `e321e236` or later, or the commit the pull note names).
* **Image line:** the first `scraper image:` line shows scrapers `5b9169e5` or later and core `1a1f080d` or later (a different core between image and api-v3/ddp-sync is accepted as in `c23e96fc`).
* Nothing in flight for Colorado; no ddp-sync job in the last 10 to 12 minutes; **not inside Sunday 02:00 to 04:30 UTC** (Colorado's own weekly start is Sunday 02:00 and a manual run must not overlap it; the earlier run took 11,259 s = 3 h 8 min for the collection plus a load of about 7 min plus an archive of about 1.5 h). **Allow 3.5 to 4 hours plus the archive.**
* Record "now" as the restore point (RDS latest restorable time cannot be read by you).
* Baselines (my Mac read, 12-11): session `2026A` bills 709; vote events 4,465; person votes 104,374, unresolved 118 (0.1%); documents 3,712 (273 `is_error`); versions 3,712; unresolved sponsorships 0 of 16,798. Colorado recompute-diff-order SAVED today 06:25 (1,698 comparisons): the re-scrape may replace documents, see Part B.

## Stop rules
The first error, a 403, 429 or challenge, a traceback, zero bills, a wrong image line, a `DuplicateItemError`, a failed first-scrape people check: stop, report, **no retry**. One run only. No other state, no refresh.

## Expected AFTER (what I will check on the Mac; Mac numbers are measured, the rest are expectations, not verified)
* **Action order ascending** on every bill (was `desc=659 mixed=49 same=1`): `validate_bill_stages co` with `desc=0` and `mixed=0` (a bill with one action is `same`). Also expected to fall: `first_passage_not_by_origin_chamber` (was 489) and `passed_both_without_passed_one` (was 55); I will report the numbers, they are an expectation.
* **The 118 unmatched voter lines go to 0** (the President's own vote resolves to James Coleman); unresolved voters 0 or only unknown names, which I list.
* **Passage labels:** floor vote events labelled passage = `BILL` 936 + `REPASS` 192 = 1,128 (was 1,317 with CONCUR 171, ADOPT 9, ADOPT CCR 9); 0 labelled passage with motion `CONCUR`, `ADOPT` or `ADOPT CCR`. **"Counted votes 935"** is the PM's and Broker Assistant's expectation, taken from BROKER-662 comments 31436 and 31465: it is the number of votes the broker's scorecard rule would COUNT, i.e. each chamber's latest `BILL` or `REPASS` passage vote per bill (933 of them agree with the legislature's own record, 2 wrong, 130 missed: 127 resolutions and memorials plus 3 data oddities), from a simulation on the Mac data. It is **not** a label count and **the broker's Colorado eligibility rows are not built**, so I can only reproduce the 935 by my own latest-per-chamber query on the stored labels; I will say "reproduced" or "differs" and give the number. It is unverified until I run it.
* **Version stage 0.0%** (core, limit 5.5%); `quality_check.py --structural co` passes with 0 failures (votes attribution about 0%, sponsorship 0).
* **Counts:** 709 bills (new bills since 12-11 allowed, I will say so), 4,465 vote events (the 14 groups sharing bill, motion, date and chamber stay separate events: that is not an error), **0 repeated vote keys**, person votes about 104,374; documents about 3,712 with `is_error` reported; persons table unchanged (the scrape creates no people; **G10: no other state's person written**).
* No other state's data changes.

## Part B: after the re-scrape (not part of this run)
The Colorado diff recompute was saved today at 06:25 (1,698 comparisons) on the documents then stored. If the re-scrape and archive replace or add documents, a second `recompute-diff-order co` trial may be needed; the existing request `6689e087` says to take its numbers fresh. I will say so in my reply-verified. It is not requested here.

## Not authorized
Any other state, `all`, a refresh, a second run or retry, `full`, `skip_people_check`, Colorado routing (`replica_routing`), LegBot, embedding, search refresh, a timing entry, a status change (Colorado stays `scraping`, not live), a recompute, any people load, the manifest pull (separate go), a rollback of loaded data, Voatz (stays OFF).

## What I check on the Mac afterwards
Everything in "Expected AFTER", with the session's newest-write time later than your end report and the replica caught up, plus `validate_bill_stages co`, `quality_check.py --structural co` from a scratch core `1a1f080d`, the archive document counts, and G10.

## Draft go wording for Ramon (his own words in the prod session; I cannot give it for him)
"Yes, run ONE Colorado 2026A scrape on the newest image that carries the action-order and passage-label fixes (scrapers 5b9169e5 or later), after the manifest pull, no retry; Colorado stays not live."
(The manifest pull has its own draft wording in my note on ddp-open-states.)

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
