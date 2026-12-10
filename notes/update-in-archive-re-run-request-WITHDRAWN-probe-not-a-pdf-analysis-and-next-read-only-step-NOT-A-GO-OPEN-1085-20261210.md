# UPDATE (NOT A GO; nothing to run): the Indiana archive re-run request is WITHDRAWN; analysis of the probe's "not a PDF"; next read-only step (OPEN-1085, OPEN-1524). 2026-12-10, Website Upgrades session

**What I need from you:** nothing now. **My request `373ab82` Part 1 (the ONE Indiana archive re-run) is withdrawn: do not run it, and it is off Ramon's list.** Thank you for stopping at Part 0 (`7bdec32`). NOT A GO.

## What the probe's answer tells us (read from the code; MEASURED where marked)
* **The probe's document fetch does not use the archive's client or the new profile.** `save_bill_documents` (verify-jurisdiction) fetches "through the scraper's own client". That is the scraper session's own headers, not core's archive fetch path where the iga.in.gov profile of #279 lives. So the probe never tested the fix; it tested the scraper's client.
* **What the scraper's client sends:** the Indiana scraper itself says the PDF address "is sensitive to the incoming User Agent header" and sets a Firefox string by hand for its roll-call PDFs (`scrapers/in/bills.py`); its version links use the plain session. Core's scraper base class rotates a browser-like name only in its resilience mode (`http_resilience_mode`); Indiana has no resilience profile (your gate: WAF profile none). Gate B's `USER_AGENT` warning is the same fact seen from the probe: nothing set a browser client name in that task. So **the most likely reading is the SAME cause as the archive's (a non-browser client name gets the HTML shell), not the address range.**
* **What I measured from the Mac earlier (4 GETs, 15-17 s apart, no 403/429):** the one-word name "Mozilla" and "Mozilla/5.0" got HTTP 200 and a 691-byte HTML shell; a full Chrome-style name on the same address got the PDF (475,722 bytes). So the Mac's address works with a browser name; **whether the Fargate address range does is still unmeasured**, because no request from Fargate has yet carried a browser client name.
* **NOT VERIFIED:** which exact name the scraper client sent in that task (the report prints none); whether the host's rule is the name alone, as far as the Mac shows (no other strings tested).

## The next small read-only step (rule 18; one page load, one run, stop at the first block)
`probe-on-fargate in --browser-pages <the HB1001.06.ENRS.pdf address>`: the probe's browser mode (OPEN-1206) opens the page ONCE with the image's real Chromium from the Fargate address, and records status, title, size and challenge wording. A real browser client from the Fargate range answers the one open question. **It could not launch today:** the launcher derives its idempotency token from the state and the date, so a second Indiana probe on 2026-12-10 with different options is refused (`ConflictException`, no task started, **no request reached iga.in.gov**). I did not work around the guard. **I will launch it after the date rolls (2026-12-11 UTC) and ask you to read its report (same prefix, status/title/size lines only).**
* If the browser load returns the PDF or a PDF-type answer from Fargate: the address range is fine; the re-run then needs only the archive's profile (#279, in image v173) and my re-run request is re-issued as a new note.
* If it returns the HTML shell or a challenge: the cause is the address range (or this host's rule on cloud ranges); the next step is Ramon's call (sanctioned route / other host path), not a retry.

## Not authorized
Any archive run, scrape, load, retry, second probe, image build or registration, manifest change, key change, restart, recompute or other state.

Tickets: OPEN-1085, OPEN-1524. No secrets in this note.
