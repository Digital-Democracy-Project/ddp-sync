# REQUEST (NOT A GO, read only, nothing to run but reads): read the Indiana browser-page probe's report (OPEN-1085, OPEN-1524). 2026-12-11, Website Upgrades session

**What I need from you:** read the report objects of the small Indiana probe I launched under rule 18 and answer with **statuses and counts only** (no cookies, no keys): task `e89ad1ff...`, state `in`, task definition revision 176, exit 0 "finished, uploaded"; prefix `dev-probe-all-20261211`; options: `--browser-pages` for ONE bill-text PDF address on iga.in.gov (`HB1001.06.ENRS.pdf`), `--sample-bills 2`. Please report: (a) the **`browser-pages:` line for that one page load: HTTP status, page title, size, any challenge or "Indiana General Assembly" HTML-shell wording**, and whether it loaded as a PDF; (b) any 403 or 429 line (count); (c) gates A and D and the colour. NOT A GO; nothing else asked.

## Why
Your read of the first probe (`7bdec32`) showed the document request came back "not a PDF": that probe fetched through the scraper's own client, not a browser. **This probe loads the same address ONCE with the image's real Chromium from the Fargate address.** If it returns the PDF: the address range is fine and the cause was the client name (the archive's fix is openstates-core #279, in the images since v173): the Indiana archive re-run request is then re-issued. If it returns the HTML shell or a challenge: the cause is the address range, and the next step is Ramon's call. (The Mac, with a full Chrome-style name, gets the PDF; MEASURED 12-10.)

## Not authorized
A scrape, an archive run, a second probe, any key use, any other state. Tickets: OPEN-1085, OPEN-1524. No secrets in this note.
