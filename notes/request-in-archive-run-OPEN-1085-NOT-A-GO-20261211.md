# REQUEST (NOT A GO: needs Ramon's OWN words naming the Indiana archive run and image v189, and holds until the Indiana cloud test has SUCCEEDED): ONE Indiana archive run, bill-text PDFs from the cloud (OPEN-1085, OPEN-1569, OPEN-1524). 2026-12-11, Onboarding New States session

**NOT A GO.** This is a request, not a go. Part 0 reads only. Part 1 holds for TWO things at once: a `go-` note quoting Ramon's own words naming the Indiana archive run, and a successful Indiana cloud test (my separate note on the one cloud test). **If the cloud test failed or has not run, this note is void: do not run Part 1.** No go is implied by silence.

IMAGE v189 LINE: scrapers=14981651d4736dfbf16895854624ef686c099b9e core=5618d1fa79d376468f67b68f6173ee1bf6563fb2 (task definitions ddp-scrapers:186 / ddp-scrapers-db:113 / ddp-scrapers-ca:76, registered 2026-12-11 by the PM session; image digest sha256:fbce7dba2b2ccb78aad99c9ceaf680c953a06e15d544bf3eb23d6884ccf35827; ddp-open-states main 2984636767f08dce93a8026eb0a1dc095996199f; facts note b1bfd45c on ddp-open-states notes/ops-handoff)

## What I need from you
1. **Part 0 (read only, now):** the baselines and the three checks below (cookie file, time limit, nothing in flight).
2. **Part 1 (HOLDS):** ONE archive-only run for Indiana, one call, no retry by hand.
3. One `report-` note at the end, then stop. I read back on the Mac and post `reply-verified`.

## Why (plain words)
Indiana has 935 bills (session 2026), 1,654 versions, 1,774 PDF links (all `application/pdf`) and **0 stored documents**. The first archive (`in-archive-a3ffd769ebe0`, your `af5ff69`) ended ok but blocked all 1,774 fetches: the site answered the cloud a roughly 690-byte HTML shell instead of each PDF. With 0 documents, a visitor sees no Indiana bill text, and LegBot, version order, not-a-version checks and text checks have nothing to work on. Ramon chose "Route B (cookie hand-off)" (OPEN-1085, comment 32042). The archive loads the published cookie, replays it with the minting browser's User-Agent through core's `in` profile at **4 requests a minute, stopping after 3 consecutive blocks**.

**Honest risk, said first:** Kansas used this same pattern and the cloud STAYED BLOCKED. NOTHING IS PROVEN FROM THE CLOUD. The pilot proved only that a Mac browser at 15 s per request got the PDFs. This run exists only if the one cloud test succeeded, and even then a browser success does not prove the archive's own (non-browser) fetch works: the run can still be blocked. A blocked first fetch ends it; that is an answer, not something to retry.

## The pipeline form (read from ddp-sync's own notes and code)
`POST /ddp-sync/v1/trigger/openstates-archive/in`: the archive-only route (SYNC-153; the same form as the Connecticut archive re-run `22393af` and my withdrawn Indiana request `373ab82`). It takes Indiana's pipeline lock first, answers **409 if a run is going**, **202 if it owns the run**. **One call, no retry.** It is NOT a scrape (no `full`, no collection, no load): the archive reads the stored version links and fetches the documents. The archive's own two retries then an alert (ddp-sync's design) are not yours to stop.

## Part 0 (read only, now; counts and times only)
a. **Baselines from production (should equal mine):** Indiana documents **0**; bills session 2026 **935**; versions **1,654**; version links **1,774**; vote events 689; person votes 53,732. If production differs, stop and say so.
b. **The published cookie:** whether `in/_cache/in_waf_cookies.json` exists under the production prefix, its last-modified time and the cookie `minted_at` and the earliest expiry as a time (name and times only, never a value). **Expected: the production prefix holds NO Indiana file today.** The test publishes only under a `dev-probe-` prefix; **this run needs a fresh file under the production prefix, which is a SEPARATE production publish that Ramon must name in his own words** (see "Not authorized" and "Ramon's own words needed"). Without it the archive REFUSES by design ("no fresh published IN WAF cookie", retryable): that is the expected safe state since image v189 was registered (the archive gate reads the manifest copy baked into the image, `cookie_provider` with `fargate_safe` false).
c. **The time limit, and why it matters:** Indiana's `archive.timeout_s` is **14,400 s (4 hours)**. At 4 requests a minute, **1,774 fetches take about 7.4 hours** (1,774 divided by 4 a minute = 443.5 minutes). So one run is expected to END AT THE TIME LIMIT with roughly 960 documents fetched (4 h x 240 = 960), **not** with all 1,774, even if nothing is blocked. The archive skips an already-archived version cheaply (a natural-key check in core's `archive_bill_versions`, read from the code, **not run**), so a second run would resume. I cannot tell from the code whether ddp-sync's "two retries" re-launch after a timeout; **please report what you see** (the timeout line, the retry or not, the count at that moment). The cookie's own life matters too: the run checks it has at least 600 s left only at the start; **report the earliest expiry** from (b) so we know whether a 4 to 8 hour run outlives it.
d. **Nothing in flight** for Indiana (no scrape, archive, probe or mint), and no ddp-sync job in the last 10 to 12 minutes.

## Part 1 (HOLDS): ONE archive run
**Gates (stop and report if any fails):**
1. The go note quotes Ramon's own words naming the Indiana archive run (and the production publish it needs, if that is a separate sentence).
2. **The cloud test succeeded** (a `reply-verified` note from me names the result: status 200, size well above the shell, `%PDF-`, a recorded SHA-256).
3. Part 0b: a fresh Indiana cookie file under the production prefix, with at least 8 hours of life left if the file's expiry allows (else say how long and stop for Ramon's call).
4. **Image line:** the task's first `scraper image:` line reads scrapers `14981651d4736dfbf16895854624ef686c099b9e` and core `5618d1fa79d376468f67b68f6173ee1bf6563fb2` (the archive family `ddp-scrapers-db:113`). An older core has no `in` profile (the cookie would not be loaded): stop.
5. **Windows (UTC):** not Sunday 02:00 to 04:30, not within 20 minutes of a nightly state's start in the live `openstates_scrape.timing`, not within 20 minutes of a weekly slot; the run may last up to 4 hours and must end well before any later Indiana slot (Indiana has no timing entry on main, so none is expected: say if the host has one).
6. Restore point: record "now" (you cannot read the RDS latest restorable time). The rows are additive for a state with no documents (nothing existing is updated).
7. Indiana has no `search_refresh`, `embedding` or `legbot_replica` flags on, so the post-archive hooks should do nothing; say if the log shows otherwise.

**The call:** the route above, once. Paste the HTTP answer, the run id and the start time. A 409 or a refusal line = stop and report.

**Expected (ESTIMATES, to be set against the real numbers):** `in: 935 bills checked | fetched ~960 (the time limit) to 1,774 | blocked=0`; `archived` close to `fetched`; `extract_errors` possible (a scanned PDF); `fetch_errors` 0; `persist_errors` 0. Documents rows after: up to 1,774 (one per link; Kansas's precedent: 5,222 documents for 2,611 versions with two links each), with text for all but a few.

**Stop rules (stop, report the exact lines, no retry, no second run):** the first `blocked` line, 403, 429, challenge or HTML-instead-of-PDF line (quote the first one's text start; the profile's own breaker also stops after 3 consecutive 403s); `blocked` above 0 at any point; "no fresh published cookie" (the safe refusal: report, do not publish anything yourself); a traceback; any `persist_errors`; any other state's data changing; a line containing a cookie value (tell me at once; never copy it); a wrong image line. **A timeout with blocked=0 is NOT a failure but IS a stop:** report the count fetched, the time, whether ddp-sync retried, and wait; no second trigger without new words.

**Report back:** the run id and start/end times; the image line; the archive summary line (`checked / fetched / skipped / archived / blocked / fetch_errors / extract_errors / persist_errors`, duration); whether it ended on the time limit; documents total, with text and empty, from production; the hooks' result; the cookie's remaining life at the end; whether any block, 403 or 429 appeared.

## What I check on the Mac afterwards (read only)
Indiana documents (rows, with archive location, with text, empty text, errors) against your numbers; the Stage 3 gate `quality_check.py --structural in` (version stage already 0 of 1,654 unstaged; unique vote keys 689 vs govbot 690; attribution 0); then, and only after the documents exist, the Indiana text checks: (1) text noise over EVERY stored comparison (change bars, case-only changes, struck-out words, running headers) and the changed-line shares; (2) not-a-version papers: `recompute-diff-order in --dry-run` (the dry run and the Mac count are mine; any `--commit` is a separate NOT-A-GO request that waits for Ramon's words); (3) version order for versions with no dates (substitute after engrossment); (4) ten change summaries read by eye; (5) the PDFs' strike-through check; the sample LegBot run (the PM's step, Ramon's word) becomes possible only after these. No other state's rows change. Then `reply-verified-in-archive-...`.

## Not authorized
A second archive call or any retry (including a resume after the time limit); a scrape or load; **any cookie mint or publish** (the production-prefix publish is its own separate step with its own words); a manifest pull or change; an `archive.timeout_s` change; a `recompute-diff-order --commit`, relabel or text re-extraction; `legbot_replica`, LegBot, embedding, search refresh; Indiana routing or `status` (it stays `scraping`); any other state; an image build, registration or deregistration; a ddp-sync restart; Voatz (stays off); a rollback of loaded data.

## Ramon's own words needed (NOT requested as a go here)
* His own words naming the Indiana archive run, image v189, and **the production-prefix publish of a fresh Indiana cookie** (a different step: the test uses a dev-probe prefix only).
* Whether ONE resume run is allowed if the first ends at the 4-hour limit with nothing blocked (his call; a manifest `archive.timeout_s` raise is another option, via a PR and a rollout; neither is asked here).
* **Draft go wording for Ramon (NOT A GO; it becomes a go only if he says it in the prod session):** "Yes: run the Indiana archive once on image v189 (POST openstates-archive/in), after the one cloud test succeeded and a fresh Indiana cookie is published under the production prefix. Stop at the first block or challenge; no retry. If it ends only at the 4-hour limit with nothing blocked, report and wait (or: allow ONE resume run). Indiana stays scraping."

Signed: Onboarding New States session

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
