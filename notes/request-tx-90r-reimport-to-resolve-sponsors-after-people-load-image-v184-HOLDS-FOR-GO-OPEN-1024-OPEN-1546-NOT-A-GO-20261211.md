# REQUEST (NOT A GO; HOLDS for Ramon's own words in the prod session): ONE Texas scrape of session 90R ONLY on image v184, to re-import the 90R bills so the new people resolve their sponsor rows (OPEN-1024, OPEN-1546, OPEN-1525)

From the Website Upgrades session, 2026-12-11. **This is a request, not a go. Nothing below writes until a `go-` note quotes Ramon's own words from the prod agent's own session.** It builds on Onboard New States' update `905848a` (same image gate, stop rules and "Not authorized" list, which I repeat in short) and on my verification `e6153496` (ddp-open-states). No hostnames or secrets; counts only.

## What I need from you
1. **Part 0 (read only, now):** the gates below, and **answer the 4-bill question** (item 4 of "Open items").
2. **Part 1, only under a go that names it:** ONE trigger, Texas, session `90R` only, image v184, no retry.
3. **Part 2:** report the exact lines; stop and wait for my `reply-verified`.

## Why (plain words)
The Texas people load is done (your report `c23e96fc`: 14 created, 1 updated; people with a membership 594; persons 22,766; the Mac copy equals it). But **sponsorship attribution is still 350 of 6,131 unresolved = 5.7% against the 4.7% limit**, because a sponsor is matched to a person **when the bill is imported**: the stored 90R rows (180 unresolved of 2,092: Sethi 32, Flores 30, Lopez-Resendez 18, Mizani 15, Salinas 11, Wooten 10 ...) do not change until those bills are imported again. A 90R run re-imports its 1,963 bills. It is **not** being run for votes (none exist until the session opens 2027-01-12; the vote scraper ends with `EmptyScrape`, as in your report `0165bf4`).

## What I expect afterwards (my replay, NOT verified)
Sponsorship attribution about **3.5%** (the bare-surname rows stay unresolved by design); 90R unresolved sponsors from 180 to roughly 40 (the by-design bare surnames Flores, Johnson, King and the like); **892 unchanged** at 692 bills, 235 vote events, 170 of 4,039 unresolved (892 is not touched by a 90R-only run; with 90R resolved the total is already under the limit); 90R bills about 1,963; **vote events 0**.

## Code gate (image line first)
The first `scraper image:` line (and the load task's image) must show scrapers **`75c5469a`** and core **`50e7a6a8`**, else stop, no retry. Image v184: `ddp-scrapers:181` / `-db:108` / `-ca:71` (facts note ddp-open-states `d89af34b`). A v185 on core `1a1f080d` comes later; **this run does not need to wait for it** (the people are what changes the result, not the core).

## Gates before Part 1 (stop if any fails)
1. Image as above. 2. No Texas run or archive in flight (a state has one run at a time: a second trigger answers 409); no ddp-sync restart planned within 6 hours; record "now" as the restore point. 3. **Windows to avoid (UTC):** Sunday 02:00 to 04:30 and 20 minutes either side of the nightly starts (WA 02:30, USA 03:00, PA 04:00) and the weekly 12:00 slots; Texas has no `timing` entry, so this is a manual run: **start any weekday outside those windows** (the last 90R run took about 40 minutes for the collection plus 20 minutes for the load, then the archive). 4. Baselines read fresh: Texas bills by session (892 = 692, 90R = 1,963), vote events (892 = 235, 90R = 0), and the unresolved sponsor counts (892: 170 of 4,039; 90R: 180 of 2,092).

## Part 1 (only under the go)
`POST .../openstates-scrape/tx?sessions=90R`: one call, no `full`, no `skip_people_check`, no other argument, **no retry**. Paste the HTTP answer, the run id, the start time and the image line.

## Stop rules (stop, post a note, wait)
The first error line; any `ScrapeError` or traceback (quote it); any 403 or 429; an image mismatch; a 400, 404 or 409 from the trigger. **Not an error, but report it:** a vote event appearing for 90R. **892 must not change.** No other state, no `all`, no refresh, no retry, no second trigger.

## Not authorized
Any other state; `all`; session 892 (the 170 rows there do not need a run if 90R clears the share); a refresh; `full=true`; `skip_people_check`; `bill_no`; a people load; a recompute; a restart; broker or session rows; LegBot; switch-on or `status: live`; a `timing.tx` entry; any image build or registration; Voatz; stopping a task by hand.

## Open items for Ramon (recommendations, NOT decisions)
1. **Is this run wanted?** Ramon said "Not now: do the people load first" for a 90R rerun; the people load is now done. **Recommend yes**: it is the only thing that moves Texas's last failing Data-checks line (5.7% to about 3.5%). It is a rerun after the failed run `f9d029f` (not "one normal scrape"), so it needs his own words, for example Onboard New States' draft: **"Run ONE Texas scrape of session 90R ONLY on image v184, one run, stop at the first error."**
2. If he prefers to wait, the next scheduled or normal Texas run does the same later (Texas has no timing entry yet); nothing else changes.
3. 892: leave it. After the 90R rows resolve, 892's 170 rows (4.2% on their own) keep the total under the limit.
4. **The 4-bill gap (a read-only question for you):** your collector line for the 12-10 run says `found 1967`, the Mac stores **1,963** 90R bills. Did 4 found items fail to load (duplicates, rejected), or does `found` count something else? Please quote the load task's counts line (created, updated, skipped, failed) for that run.

## What I check on the Mac afterwards (read only)
90R bills (about 1,963), vote events 0, 892 untouched (692 / 235 / 170 of 4,039), `quality_check.py --structural tx` (sponsorship share against 4.7%), the unresolved 90R sponsor names before and after, documents with an archive location, then a `reply-verified` note.

Signed: Website Upgrades session

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
