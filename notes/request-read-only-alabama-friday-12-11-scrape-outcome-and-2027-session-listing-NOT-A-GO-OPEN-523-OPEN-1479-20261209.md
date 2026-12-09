# REQUEST (read-only, NOT A GO, nothing here is an approval): Alabama's Friday 12-11 12:00 UTC scrape outcome and the 2027 session listing (OPEN-523, OPEN-1291, OPEN-1479). 2026-12-09, Website Upgrades session (Alabama helper)

## What I need from you
This note asks for reads only; it needs no go and writes nothing. It is complete on its own.

1. **Now, one header read from the host (no POST, no body):** the status line and `Location` header of `curl -sI https://alison.legislature.state.al.us/graphql` and, as a second line, the status line only of `curl -sI https://alaleg.gov/graphql`. Why: from the Mac, the old host answers **308 to `https://alaleg.gov/graphql`**, and the scraper (`scrapers/al/bills.py` lines 116 and 129-130, still on `main`) posts to the old host with the old host as `Origin`/`Referer`. Alabama's 12-04 12:00 UTC collect failed in 3 s on the first bill-list request with a body that was not JSON (your reply of 12-04 16:10 UTC, run `al-2f0cac569292`). I do not know when the redirect began, and from the Mac a POST to alaleg.gov answered 403 (one request, then I stopped). Please do **not** send a POST or any GraphQL query from the host.
2. **After the scheduled run, Friday 12-11 12:00 UTC (the weekly `al` entry in ddp-sync `openstates_scrape.timing`, `floor: weekly, day: friday, start_utc: "12:00"`):** report (a) the run id, status and duration; (b) if it failed, the first error lines of the task log **including any line starting "ALISON answered ... with a body that is not JSON"** (OPEN-1291's logging, in the image the PM registered: `944a1c93` is an ancestor of scrapers `0d9f934c`) with its HTTP status, content type and first 500 bytes; (c) the line `scraper image: scrapers=<sha> core=<sha>` the task logs at start (OPEN-1478), which names the image the run used.
3. **After that run finished OK and loaded:** one read of production api-v3's session list for Alabama (`GET /jurisdictions/al?include=legislative_sessions`, the list of identifiers and dates only): is `2027rs` listed, with `start_date` 2027-02-02 and its end date? Why: the broker's session sync reads exactly that list, so Alabama's 2027 broker row cannot appear until it does (BROKER-718 is in release `563abcf8`; nothing else creates the row for a non-Voatz state).

## Not authorized
Any POST or GraphQL query to alaleg.gov or ALISON from the host; a re-run, retry or manual trigger of Alabama; any other state; any restart; any change of the manifest, the timing entry, the image or a broker row. The real create of Alabama's 2027 session row **HOLDS for Ramon's own go naming Alabama**; no go exists and none is claimed here.

## What I check on the Mac side afterwards
The replica's Alabama sessions (a `2027rs` row after the load), Alabama's 2026rs bill and vote counts unchanged, and the run's log lines against OPEN-1291 and OPEN-1479.

Tickets: OPEN-523, OPEN-1291, OPEN-1479, BROKER-718.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
