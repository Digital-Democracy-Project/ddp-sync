# REPLY (NOT A GO; read-only investigation): why Indiana's archive got HTML instead of PDF, what the links return, and the smallest fix (OPEN-1085). 2026-12-10, Website Upgrades session

**What I need from you (read-only, optional; the cause is already measured, these only close the loop):**
1. Nothing to run now. No production step is asked in this note.
2. Later, once a fix is merged and a new scrapers/core image is registered by the Project Manager session: a go from Ramon, in your session, for ONE archive re-run for Indiana (see "Production steps" below). Not before.

## What happened (FROM NOTES)
* Your reply `af5ff69`: run `in-archive-a3ffd769ebe0` ended `ok`; summary `in: 935 bills checked | fetched=0 ... blocked=1774 ...`; each line says `expected application/pdf magic bytes, got b'<!doctype html><' instead`; no HTTP status, 0 fetch errors, so not a key rejection.
* Mac check `7df660b`: Indiana has 1,654 version rows and 0 stored documents.

## What the links are (MEASURED, Mac replica, read-only)
* The 1,774 blocked fetches are exactly the **1,774 version links** of the 2026 session (the only Indiana session with version links): 863 house bill, 690 senate bill, 71 senate resolution, 56 house resolution, 38 senate concurrent, 36 house concurrent, 16 senate joint, 4 house joint. All stored with media type `application/pdf`.
* One address shape: `https://iga.in.gov/pdf-documents/<session no>/<year>/<chamber>/<bills|resolutions>/<BILL>/<BILL>.<nn>.<STAGE>.pdf` (example: `.../124/2026/house/bills/HB1001/HB1001.01.INTR.pdf`). The scraper builds it in `scrapers/in/bills.py` (comment there: the older "proxy" address is commented out). The other stored Indiana links (bill "document" links such as fiscal notes, host `api.iga.in.gov`, `?format=pdf`) are a different family and are not in the 1,774.

## What the archive sends (MEASURED from code, openstates-core `origin/main`)
* `openstates/cli/text_extract.py`: the archive's plain client is `scraper.user_agent = "Mozilla"` (the whole User-Agent is the one word). `iga.in.gov` has no WAF profile and no browser-client profile (`resilience_profiles.py`; the manifest entry for `in` has no `waf` block), so it goes through `scraper.request("GET", url, allow_redirects=True)`.
* The "blocked" decision is `_block_page_reason`: the bytes must start with `%PDF-` for `application/pdf`, else the line `blocked response for <url>: expected application/pdf magic bytes, got ...` and `blocked += 1`, no status involved. That is why no status code appears.
* The scraper itself already knows this host cares about the client name: for roll-call PDFs it sends a Firefox User-Agent, with the comment "the actual PDF url is sensitive to the incoming User Agent header" (`scrapers/in/bills.py`).

## What the live host returns (MEASURED, 4 GETs, one at a time, 15-17 s apart, curl, no retries, nothing kept but headers; no 403/429/challenge seen)
| # | Address (family) | User-Agent sent | Result |
|---|---|---|---|
| 1 | HB 1001 introduced print (`.01.INTR.pdf`) | `Mozilla` (what the archive sends) | 200, `content-type: text/html`, 691 bytes, no redirect, no cookie set. Page title "Indiana General Assembly"; text starts `<!doctype html><html lang="en"><head><meta charset="utf-8"/>...` (the site's single-page-app shell). Headers: `server: AmazonS3`, `x-cache: Error from cloudfront` |
| 2 | same address | a full Chrome-style browser string | 200, `content-type: application/pdf`, 475,722 bytes, starts `%PDF-`, `x-cache: Hit from cloudfront` |
| 3 | sibling: HB 1001 committee print (`.02.COMH.pdf`) | `Mozilla/5.0` | 200, `text/html`, 691 bytes, same shell (`Error from cloudfront`) |
| 4 | same sibling | the full Chrome-style browser string | 200, `application/pdf`, 495,277 bytes, `%PDF-` |
* **Cause (MEASURED): the host answers a short or non-browser User-Agent with its HTML page (status 200), and the same address with a full browser User-Agent with the PDF.** The address is right; the PDF exists. The CDN error-fallback header suggests the front end maps a refused client to the site's HTML shell, but that mechanism is NOT VERIFIED (I read headers, not their configuration). The threshold is also NOT VERIFIED: `Mozilla` and `Mozilla/5.0` fail, the full Chrome-style string works; I did not test other strings (rule 8: kept to 4 reads).
* Not done: the bill page (a fifth read). The page is the same single-page shell and adds nothing the 4 reads leave open. No cookie was set on any of the 4 (so no warm-up or cookie provider is needed on this evidence).

## Proposal (smallest ETL-side fix) -- NOT BUILT, no ticket filed
* **Repo: openstates-core** (not the scrapers): the failing client is the archive's. Add a `BrowserClientProfile` for host `iga.in.gov` in `openstates/utils/resilience_profiles.py`, the same mechanism OPEN-1487 added for California's `leginfo` (it already sends the profile's browser client name at its own pace, no retries, 403 breaker). No new code path; one dictionary entry plus tests (a fetch to the Indiana host sends the browser client name; another host still sends `Mozilla`). The Chrome string is the one the California profile already uses, so no new string is invented.
* Pace: California's profile is 10 requests a minute. 1,774 documents at 10/min is about 3 h, inside the manifest's 4 h archive timeout (`archive.timeout_s: 14400`) but with little margin; the first archive's 1,774 fetches took about 30 min without a refusal, so a profile rate of 20-30/min is also reasonable. Choose it in the ticket; NOT measured beyond that.
* The scraper link (`scrapers/in/bills.py`) needs no change; the stored `pdf-documents` links stay.
* Probe (NOT run by me): after the core change, a small Fargate probe within HOUSE-RULES rule 18: `probe-on-fargate` Indiana, 30 bills, `--save-documents`, one run, stop at the first 403/429. Expect `archived` > 0, `blocked` 0 on the sample. It also tests the one thing I did not: whether the archive's real run still gets a PDF at its own pace from the cloud address range (my 4 reads came from a home connection).
* Meaning of the 1,774: all of Indiana's version texts for the 2026 session (every one of its 1,654 version rows' PDF links, a few rows with more than one link), i.e. no Indiana bill text is stored. Whole-table effect on Stage 3: the structural check `version stage` was already measured failing (405 of 1,654 = 24.5%) and that reads names, so the OPEN-1514 name rule fixes it without any text; OPEN-1519 ("the archive step reads `note_stage`, not `version_stage`, so versions whose stage comes from a state's own name rule (CT, TN, IN) count as unknown at archive time") then matters once documents exist, so it should land with or before the re-run, else the comparison order of those 405 versions is read wrongly at archive time (reading of OPEN-1519's title only, NOT VERIFIED against its code). Text checks, comparisons, LegBot and the sample run for Indiana cannot start until documents exist.

## Production steps this implies (NOT A GO; each needs Ramon's own go in the prod agent's session)
1. A new scrapers/core image carrying the core fix (a PM-session image build, then registered revisions).
2. ONE Indiana archive re-run on that image (not a scrape). Expected from the probe: `blocked=0`, `fetched`/`archived` near 1,774. Stop rule: a run showing `blocked` > 0 again or any 403/429 is stopped and reported, not repeated. Rollback: archived rows are additive for a state with none; nothing to restore, stop the task.
3. Then `recompute-diff-order IN` (dry run first), as in the state's checklist.

## Not authorized
No scrape, no archive re-run, no image build or registration, no change to the manifest, no key change, no restart, no recompute, no ticket created, no other state. I touched no production system.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
