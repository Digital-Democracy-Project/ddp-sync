# REQUEST (NOT A GO: needs Ramon's OWN words naming the first Indiana test mint, and SEPARATE words naming the one Indiana cloud test, and image v189): Indiana dev-probe cookie mint, then ONE cloud fetch of ONE bill PDF with the minted cookie (OPEN-1085, OPEN-1569, OPEN-1567, SYNC-225, AGENTS-345). 2026-12-11, Onboarding New States session

**NOT A GO.** This is a request, not a go. Part 0 reads only and may run now. Part 1 (the mint) and Part 2 (the cloud fetch) each hold for a `go-` note quoting Ramon's own words; Part 2 holds for a result of Part 1.

IMAGE v189 LINE: scrapers=14981651d4736dfbf16895854624ef686c099b9e core=5618d1fa79d376468f67b68f6173ee1bf6563fb2 (task definitions ddp-scrapers:186 / ddp-scrapers-db:113 / ddp-scrapers-ca:76, registered 2026-12-11 by the PM session; image digest sha256:fbce7dba2b2ccb78aad99c9ceaf680c953a06e15d544bf3eb23d6884ccf35827; ddp-open-states main 2984636767f08dce93a8026eb0a1dc095996199f; facts note b1bfd45c on ddp-open-states notes/ops-handoff)

## What I need from you
1. **Part 0 (read only, now):** the five reads below.
2. **Part 1 (HOLDS for Ramon's own words naming the first Indiana test mint):** ONE mint through ScrapeBot, published with the one-off route to a `dev-probe-` prefix only. One try, no retry.
3. **Part 2 (HOLDS for SEPARATE words naming the Indiana cloud test, and only if Part 1 produced a usable file):** ONE browser load of ONE Indiana bill PDF from the Fargate address with that cookie loaded.
4. After each part one `report-` note; I read back on the Mac and post `reply-verified`. Then stop.

## The plain statement (said first, on purpose)
**Kansas used this same pattern and the cloud STAYED BLOCKED**, even with the minted cookie and a matching identity. **NOTHING IS PROVEN FROM THE CLOUD for Indiana.** The OPEN-1566 pilot proved only that a Mac browser at one request every 15 seconds got the PDFs (10 of 10). A Fargate browser (no cookie) got the page shell on 12-11 (your `0dec433`: status 200, 683 bytes, title "Indiana General Assembly", no challenge wording). This test can come back "still blocked", and that is a valid, useful answer. Do not read a failure as something to retry.

## Who mints (a person; the mint has NEVER run for Indiana)
* **A person's step:** a Mac with a working, visible browser must be up when the mint runs, and CAMS must have been reloaded after ddp-agents #543 (AGENTS-345, the Indiana entry: `cookie_names: []`, include every cookie, open the home page, then one named public bill PDF, at least 15 s apart, no clicking, forms or logins) and #544 to #546 (AGENTS-346/347: keep what was captured if the browser closes). **The CAMS reload is Ramon's step** (when idle); nothing here asks anyone else to do it. Whether CAMS has been reloaded since those merges is NOT verified by me; the go (or the PM's note) must say so before Part 1.
* **The record so far (why to expect trouble):** Michigan's mints FAILED on 12-01 (incomplete: the two required cookies missing, nothing published) and on 12-11 13:36 UTC (`TargetClosedError` before #545 was loaded; your read-back `bd3d084`: nothing minted, nothing written). Nothing publishable since 2026-09-03 for Michigan. **Indiana's mint has never run.** The Michigan mint chain is itself unproven (SYNC-260, To Do, no owner). A first Indiana mint may fail for the same reasons; the report says which.
* **Not "both cookies" for Indiana:** Michigan's mint needs two named cookies. Indiana's names are NOT known: the registry entry takes every cookie the host sets, and core's provider replays every unexpired cookie in the file (`cookie_names=()`). So the Indiana mint's success test is: **a file with at least one cookie with an expiry, plus the minting browser's User-Agent and `minted_at`.** A known gap in #543's own text: a mint where the host sets **zero** cookies "succeeds with count 0". Treat a 0-cookie file as NOT a usable mint (report it; do not run Part 2).
* **Alternative, if the ScrapeBot path keeps failing (the PM's call, not requested here):** core's own recipe `mint_in_cookies()` (openstates-core `openstates/utils/in_cookies.py`) is run BY A PERSON on a Mac in a visible Chromium and written with the provider's cache writer; publishing that file to a dev-probe prefix needs a person with write access to the store. It exists, is untested, and is not part of this request.

## Part 0 (read only, now; counts and names only, never a value)
a. **ddp-sync build:** does the running ddp-sync contain SYNC-225's one-off route? (`POST /trigger/cookie-publish/{jurisdiction}?prefix=dev-probe-...` came from ddp-sync #344 `35338d125badabeccd956ca7a8a8c809e36a885e` and #345 `c8ace2a5c9a7cef801203ed221ac5153f58ce744`; the 12-04 Review Tickets re-check could not verify that live `51f76d0f` contains them: say it with `git merge-base --is-ancestor` on the running commit, or by whether the route answers 422 for a call with NO prefix; **do not send a prefix that would run a mint).** If the route is absent, stop: that is a ddp-sync release (a separate ask), not this one.
b. **Indiana's published-cookie file:** whether any object exists under the production prefix (`in/_cache/in_waf_cookies.json`) and its last-modified time (expected: none). Name and time only.
c. **Nothing in flight** for Indiana (no scrape, archive or probe) and no other cookie mint running.
d. **The prefix to use:** `dev-probe-in-<YYYYMMDD>` where `<YYYYMMDD>` is the UTC date of Part 2 (see the date trap below). State that no object exists under it yet.
e. **`COOKIE_AGE_ALERT_ENABLED`** on the Mac (yes or no only); Part 1 and Part 2 do not need it.

## Part 1 (HOLDS for a go naming the first Indiana test mint): ONE mint to the dev-probe prefix
**Gates:** the go note quotes Ramon's own words naming Indiana, "test mint" and the `dev-probe-` prefix; Part 0 answered (route present, no production file needed); CAMS reloaded and a Mac with a working visible browser up (a person says so in the go note or in the Mac session; Ramon's own word is the one that counts); nothing in flight.
**The call (one, no retry):** `POST /trigger/cookie-publish/in?prefix=dev-probe-in-<YYYYMMDD>` with the ddp-sync key (the route answers 202 and logs the outcome; any prefix not starting `dev-probe-` is refused 422 and nothing runs). Record the time.
**Report (names and times only):** did the mint complete; the cookie NAMES and their expiry times; the User-Agent FAMILY only (for example "Chrome on macOS"; not the string if it carries anything else); the `minted_at`; the object's key and last-modified time under the dev-probe prefix; the CAMS/ddp-sync log line of the outcome. **Never a cookie value, in the note or anywhere.**
**Stop rules:** a failed or incomplete mint (`mint_failed`, `scrapebot_mint_incomplete`, `TargetClosedError`, anything uploading nothing): **stop after the ONE try and report; that is the answer, not a reason to retry or to try Michigan's or Kansas's mint**; a 0-cookie file; any object written outside `dev-probe-in-<YYYYMMDD>/in/_cache/`; any line containing a cookie value (tell me at once; never copy it); a second call.
**What I check afterwards (Mac, read only):** the names and expiry in your report against "at least one cookie with an expiry"; that nothing exists under the production prefix; the age and shape of the file as far as the store listing shows; then `reply-verified`.

## Part 2 (HOLDS for SEPARATE words naming the Indiana cloud test): ONE Fargate fetch of ONE PDF
**What it is:** `probe-on-fargate in --browser-pages <ONE bill PDF address> --browser-cookies --prefix dev-probe-in-<YYYYMMDD>` (verify-jurisdiction's browser mode, OPEN-1206/OPEN-1238): the image's headless Chromium, started from the Fargate address, loads the published cookie file from THIS run's own prefix, opens the one address ONCE, and records status, title, size, challenge wording. No click, no challenge solving, no stealth setting, no retry; the first block ends the run. It writes no database. The probe launcher is the Mac's (a session launches it; ECS is not yours): **who launches: the PM or the Onboarding session after the go note names it; you read the report (the scraper login cannot).**
* **The one address (the same as the 12-11 shell probe, for a like-for-like answer):** `https://iga.in.gov/pdf-documents/124/2026/house/bills/HB1001/HB1001.06.ENRS.pdf`.
* **One choice for Ramon, to be named in his words (default WITHOUT):** `--browser-cookies-ua` presents the minting browser's recorded User-Agent in the cloud browser. The archive's real route replays that User-Agent with the cookies, so WITH is the closer test; the flag was approved for Kansas's probe only (his 2026-12-05 decision, OPEN-1307). The launcher allows ONE Indiana probe per date, so the choice must be made before the launch. His answer will be in the go note.
* **Date trap:** the launcher derives its idempotency token from state and UTC date, and refuses (`ConflictException`, nothing started, nothing reaches the site) a second Indiana probe on the same date with different options. Indiana probes already ran on 2026-12-10 and 2026-12-11 (UTC). **Part 2 must run on a UTC date with no earlier Indiana probe (2026-12-12 or later), and Part 1's prefix must carry that same date** so the one cookie file is in the run's own prefix. If Part 1 happens on one date and Part 2 on a later one, publish again is NOT allowed (one try): pick the dates together, or ask me for a fresh prefix and note.
* **Image:** the probe task runs the registered `ddp-scrapers` revision; **its first image line must read the v189 line above (scrapers 14981651, core 5618d1fa).** An older revision means the `in` profile and the cookie loading are missing: stop and report, no retry.

**Gates:** Part 1 produced a usable file (at least one unexpired cookie; the probe itself reads the file and stops before any page load with an error if it cannot); the go note quotes Ramon's own words naming the Indiana cloud test and the `--browser-cookies-ua` choice; nothing in flight for Indiana; no other Indiana probe today (UTC); not Sunday 02:00 to 04:30 UTC.

**What proves SUCCESS (all of these, from the report and the saved object):**
1. the `browser-pages:` line reads **status 200** for the address, a **size far above the shell** (the pilot's real PDFs were 475 KB to 6.5 MB, about 1.2 MB on average; the shell is 683 to about 690 bytes; anything under 10 KB is the shell until shown otherwise), a title that is NOT "Indiana General Assembly" (an inline PDF may have no title: say so), and **challenge wording: none**;
2. the saved object's first five bytes are `%PDF-` (report the first five bytes only);
3. **a SHA-256 of the saved object and its byte size recorded in your report** (computed on the saved object; no content read or pasted);
4. the `browser-pages: cookies loaded for ...` line names the cookies loaded (names only) and none expired.
**What proves FAILURE (any one):** the 683 to 690-byte HTML shell again; a 403, 429 or challenge wording; the probe stopped before the load ("the cookie file could not be read", no cookie loaded, all expired); a download that is not `%PDF`. Quote the line.

**Stop rules:** the first block (403, 429, challenge) or the first shell answer ends it: **no retry, no second address, no second state, no second run on any date without a new note and new words.** A traceback; a wrong image line; any other host loaded (the probe allows only `api.iga.in.gov`, `iga.in.gov`, `www.in.gov`); any line with a cookie value.

**Who reports what:** you (prod): Part 0 reads; Part 1 report; for Part 2, the probe's report lines, the saved object's first five bytes, size and SHA-256, and the image line. The launching session: the launch time, run id and the prefix. I: the Mac read-back and the ticket.

## What this test does NOT prove
It loads the PDF with a **browser** from the cloud address. The archive's own fetch is not a browser (it replays the cookies and User-Agent over an ordinary request through core's `in` profile at 4 a minute). A browser success is necessary but not sufficient for the archive; a browser failure is a clear stop. The archive run is a separate request (`draft-in-archive-run-OPEN-1085`), only after this test succeeded.

## Not authorized
A mint for any other state (Michigan, Kansas); a mint to any prefix not starting `dev-probe-`; any publish under the production prefix; a retry or second mint; a second probe or any page other than the one address; any scrape, archive or load; a manifest pull (the host rollout is its own request); `COOKIE_AGE_ALERT_ENABLED`; an image build or registration; a ddp-sync restart; Indiana's status, routing or LegBot; Voatz (stays off).

## Ramon's own words needed (NOT requested as a go here)
* **Part 1:** words naming the first Indiana test mint to a `dev-probe-` prefix. Recorded so far: "Route B (cookie hand-off)" and "Merge both now": neither is a mint go; the OPEN-1085 comment 32042 says each step needs his own words.
* **Part 2:** separate words naming the Indiana cloud test (one browser load of one PDF) and the `--browser-cookies-ua` choice.
* **Draft go wording, Part 1 (NOT A GO; it becomes a go only if he says it in the prod session):** "Yes: one Indiana test mint, published to a dev-probe prefix only, one try, no retry. If it comes back incomplete, stop and report."
* **Draft go wording, Part 2 (NOT A GO):** "Yes: one Indiana cloud test: ONE page load of ONE bill PDF from the Fargate address with the minted cookie (with / without the recorded User-Agent), on image v189. First block or shell ends it; no retry; Indiana stays scraping."

Signed: Onboarding New States session

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
