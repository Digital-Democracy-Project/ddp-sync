# REQUEST (NOT A GO; the archive re-run HOLDS for Ramon's own go naming Connecticut and this archive re-run, AND for a newer image than v173): Connecticut's archive fetched 0 because core skips every CT PDF by design; a re-run on v173 would fetch 0 again. OPEN-1031, fix ticket OPEN-1531. 2026-12-10, /onboard-state CT (Broker Upgrades)

## What I need from you
1. **Part 0 (read-only, answer now; counts and fixed lines only):** (a) the image line and core sha of the next Connecticut archive task if one runs, nothing else to launch; (b) confirm in one line that you have NOT triggered any Connecticut archive since `ct-b3ea506d26ab`; (c) confirm no ddp-sync job is in flight for `ct` and the next nightly starts (WA, USA, PA) from `openstates_scrape.timing`.
2. **Part 1 HOLDS. Do NOT run a Connecticut archive on image v173** (`ddp-scrapers:170` / `-db:97` / `-ca:60`, core `016fd985f12aaa96879ff757bd71c737cd7a5226`). It would again print `fetched=0` and waste a run. Part 1 below is the run to make later, only after (i) OPEN-1531 (a Connecticut PDF reader in core) is merged and in a newer scrapers image that I name in a `go-` request, and (ii) Ramon's own go naming Connecticut and this archive re-run. ONE trigger, no retry.

## What and why, in plain words
Connecticut's first scrape loaded 1,283 bills with 3,099 versions. The archive then ran (image v168) and reported `1283 bills checked | fetched=0 skipped=0 blocked=0 errors=0`, so Connecticut has 0 stored documents. The suspicion was the version-stage change (#278, OPEN-1519). **That is not the cause.** I read core: `openstates/fulltext/__init__.py` maps Connecticut's `application/pdf` to `DoNotDownload` (since 2021, from when Connecticut also offered HTML), and the archive does `continue` on that before it counts anything, which is why even `skipped` is 0. All 3,099 Connecticut version links on the Mac replica are `application/pdf` (0 html), so every one is skipped. #278 only changes which versions form the comparison lineage; it never decided whether a link is fetched. The fix is a Connecticut PDF reader in core (OPEN-1531, an ETL fix, blocks OPEN-1031).

## Replay (Mac replica, read-only; core exported to scratch folders; nothing written)
* Connecticut links on the replica: 3,099, all `application/pdf`, on 1,283 bills.
* Reader table at core `d8719e90` (image v168): Connecticut PDF = DoNotDownload, so would fetch **0 of 3,099**. At core `016fd985` (image v173): **0 of 3,099**. At core main `5c9c9c6c`: **0 of 3,099**. The archive code difference between `d8719e90` and `016fd985` is one condition (the lineage test), no change to fetching.
* Controls: Tennessee (62 PDF links) and Indiana (1,774 PDF links) map to a real PDF reader at all three cores and are attempted (Indiana's 1,774 were attempted and blocked, a different problem, OPEN-1085).

## Exact code for the later run (to be confirmed by a `go-` note)
Image v173 does NOT qualify. Needed: a scrapers image built from a core that carries OPEN-1531 (sha to be named); ddp-scrapers-db revision of that image. Image-line gate: the archive task's first `scraper image:` line must show that tag and core; if it shows v173 or older, STOP.

## Gates before the later trigger
1. Code is what I say it is (image line above, core sha read back from the built image).
2. Nothing in flight for `ct` (a manual trigger during a run answers 409); no ddp-sync job in the last 10 to 12 minutes.
3. Window (UTC): not Sunday 02:00 to 04:30, not within the hour after each nightly start in `openstates_scrape.timing` (WA 02:30, USA 03:00, PA 04:00 at the last read: re-read it), not 04:45 to 07:00.
4. Restore point: record "now" (UTC).
5. Baselines (read-only, counts only): Connecticut documents 0, versions 3,099, bills 1,283; `archive.enabled` true.

## Part 1 (HOLDS for a go note): ONE archive-only run
`POST /ddp-sync/v1/trigger/openstates-archive/ct`, as for the California archive-only run, no `full`, no other argument, **no retry**.

## Expected result (measured only up to the reader; the rest is an estimate)
* After OPEN-1531: the archive would try up to **3,099** documents (one per link, all `application/pdf`); the real count of `fetched` depends on the reader and on pages that fail. Not measurable until the reader exists.
* Time (ESTIMATE, not measured for Connecticut): Pennsylvania's archive trial read about 994 documents in 18 minutes (about 55 a minute), so 3,099 documents is roughly 55 to 60 minutes if the legislature's site answers like Pennsylvania's. Indiana gives no rate (all blocked).

## STOP rules (one trigger, no retry; report the exact lines)
* Any 403, 429, challenge or block page, any `blocked` count above 5 (Indiana's lesson: the archive sends a bare client name; if `blocked` > 0 beyond a handful, STOP).
* `fetched=0` again, or any `fetch_errors`, `extract_errors` or `persist_errors` above 1 percent of documents.
* A `no function for ct` line, a stage other than the expected, or any traceback.
* The task running past 3 hours.

## Not authorized
Any scrape, any other state (Indiana's re-run is its own request), any recompute or relabel, LegBot, search refresh or embedding for Connecticut, a switch-on, `status: live`, any manifest edit, any retry.

## What I check on the Mac afterwards (read-only)
Documents with an archive location versus the end line; `is_error` rows; empty-text documents; the stage 3 gates again; text checks over every stored comparison; version order; then, as a SECOND part only after my `reply-verified-` note, the Connecticut recompute dry run (it needs documents).

## Unverified
Whether Connecticut's PDFs have a line-numbered layout (the reader choice is OPEN-1531's measurement); whether the legislature's site blocks the archive's client like Indiana's; the Connecticut archive rate; whether the FTP-sourced version addresses in the scraper (a second path) ever appear in production (all 3,099 stored links are https).

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
