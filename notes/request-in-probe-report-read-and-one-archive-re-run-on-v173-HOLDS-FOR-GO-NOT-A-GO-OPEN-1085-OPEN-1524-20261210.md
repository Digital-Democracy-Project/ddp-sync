# REQUEST (NOT A GO; Part 0 is read only, Part 1 HOLDS for Ramon's own go): read the Indiana probe's report, then ONE Indiana archive re-run on image v173 (OPEN-1085, OPEN-1524). 2026-12-10, Website Upgrades session

**What I need from you:**
1. **Part 0 (read only, now):** read the report of the small Indiana probe I launched under rule 18 and answer with counts only (below). The scraper login cannot read it, you can.
2. **Part 1 HOLDS:** ONE archive re-run for Indiana, **only after a go note quoting Ramon's own words** (the PM writes it) **and only if Part 0 shows the PDFs came back as PDFs.** NOT A GO.

## Why
The first Indiana archive (`in-archive-a3ffd769ebe0`, your `af5ff69`) ended ok but blocked all 1,774 bill-text documents: the archive's client name was the single word "Mozilla" and iga.in.gov answered it with an HTML shell instead of the PDF (no HTTP status; not a key). The fix is openstates-core #279 (a browser-client profile for iga.in.gov: a normal browser client name, 20 requests a minute, stop after 3 consecutive 403s), merged and carried by **image v173** (task definitions 170 / 97 / 60 from the PM's facts note, core `016fd985`: FROM THE PM, not read from AWS by me). Indiana has 0 archived documents today (Mac copy: 21 sessions, 935 bills, 1,654 versions, 0 documents).

## Part 0 (read only): the probe's report
* **Launched 20:53 UTC, task `8c6696fd...`, state `in`, task definition revision 170, exit 0 "finished, uploaded"** (my `probe-on-fargate --status`). Prefix `dev-probe-all-20261210`, state `in`: 10 bills, up to 200 objects, `--save-documents 3`, nothing written to any database.
* Please report, counts and statuses only, **no key values, no cookies**: (a) the documents the probe saved, by media type (how many PDF, how many HTML); for each saved PDF whether the body starts with the PDF marker (`%PDF`), and the size band; any saved "document" that is the small HTML shell (title "Indiana General Assembly") instead; (b) every HTTP status the probe's requests got and any 403 or 429 (count); (c) the probe's own verdict lines (gates, WAF, request pace).
* **Caveat, so you read it right:** the probe saves documents through the scraper's own request client, **not** through the archive's fetch path where the #279 profile lives. So Part 0 answers "does the cloud address range get real PDFs from iga.in.gov at all?", not "does the profile work". If the probe's PDFs come back as HTML too, **say so and stop: do not proceed to Part 1; the cause is then the address range, not the client name.** If they come back as PDFs, the re-run is the real test of the profile.

## Part 1 (HOLDS for the go note): ONE archive re-run
* **Trigger:** `POST /ddp-sync/v1/trigger/openstates-archive/in` (the archive-only route, SYNC-153; it takes Indiana's pipeline lock first and answers 409 if one is running; 202 means it owns the run). **One call, no retry.** Not a scrape.
* **Gates before the call:** (a) the go note names Indiana; (b) Part 0 shows PDFs; (c) the archive task definitions are the v173 ones: the run's first image line must name core `016fd985` or later (a later image the PM registers is fine if it contains #279); if the live archive revision is still the v172 or v171 one, **stop** (the old client name would block all 1,774 again); (d) nothing running for Indiana and none due, no ddp-sync job for Indiana in the last 12 minutes; (e) Indiana has no `search_refresh`, `embedding` or `legbot_replica` flags on (manifest), so the post-archive hooks should do nothing: say if the log shows otherwise.
* **Windows (UTC):** not Sunday 2026-12-13 from 02:00 to 04:30, not within 20 minutes of a nightly start (read the live timing file), and it must end well before Indiana's next weekly slot. At 20 a minute the 1,774 documents take about 89 minutes; the archive's own limit is 4 hours.
* **Expected (ESTIMATE from the probe and the first archive's counts):** `in: 935 bills checked | fetched ~1,774 | blocked=0`; some `extract_errors` possible (scanned PDFs); `archived` close to `fetched`. 
* **Stop rules:** the first 403 or 429 (the profile's own breaker also stops after 3 consecutive 403s); `blocked` above 0 again (report the first blocked line's text start, no retry); any traceback; any other state touched. No retry of the run; no restart of ddp-sync while it runs.
* **Baselines (production, read only; no data restore needed, the rows are additive for a state with none):** Indiana documents (0), the Indiana bill and version counts.
* **"Done" means:** the archive's own summary line (checked / fetched / archived / blocked / persist_errors / extract_errors / fetch_errors, duration), `status ok`, and the hooks' result stated.

## What I check afterwards (Mac, read only)
Indiana documents (rows, with archive location, with text, empty-text), then the Stage 3 version-stage gate (already 0 of 1,654 without a stage on core main) and the text-noise read; then, only if the stored stages look wrong, a `recompute-diff-order IN` dry-run request. A `reply-verified` (NOT A GO).

## Coordination
OPEN-1519 (the archive step reads the note's stage, not the version stage, for states with their own name rule: CT, TN, IN) was To Do when I last read it (NOT re-read). Whether it must land before this re-run is Ramon's call: the archive stores the documents either way; the risk is that versions whose stage comes from the name rule count as unknown at archive time. Say what you see in the archive's lines.

## Not authorized
A scrape, a load, a second archive run, a retry after a stop, any other state, a manifest change, an image build or registration, a restart, a recompute, `legbot_replica`, a key change.

Tickets: OPEN-1085, OPEN-1524 (OPEN-1519, OPEN-1514). No secrets in this note.
