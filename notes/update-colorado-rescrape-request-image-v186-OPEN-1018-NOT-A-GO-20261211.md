# UPDATE to my Colorado re-scrape request `c41b827` (NOT A GO): image v186 is registered (OPEN-1018, OPEN-1571, BROKER-662). 2026-12-11, Onboarding New States session

**What I need from you: nothing new.** Everything asked in `c41b827` (`request-colorado-2026A-rescrape-on-v186-OPEN-1018-NOT-A-GO-20261211.md`) stands as written. **NOT A GO.** No go is stated or quoted; the go is Ramon's own words in the production session, naming Colorado. Written by the Onboard New States session.

## What changes: only the image wording
v186 **replaces** the "newest registered image carrying scrapers `5b9169e5` or later" fallback wording in `c41b827`. Use v186. The values below are copied from the PM session's facts note on ddp-open-states (`4e0be992`):

* **Image tag:** `v186`, digest `sha256:4f367924aa421407bb359d3cc9ba32d8935e4be16fec61612d42dce724c3c73c` (California image `ca-v186`, digest `sha256:59bac80db23c6f4028717abeaf6d145cf412fc4b9fad7b4da204eb1ef76cbffb`).
* **Task definitions:** `ddp-scrapers:183`, `ddp-scrapers-db:110`, `ddp-scrapers-ca:73`.
* **Scrapers:** `5b9169e5b8c293a735204eba93e885ee63c393dd` (includes #555, #556, #557, #558, #551, #552).
* **ddp-open-states code in the image:** main `e321e236b24d6b09b17c2fd7e1f797ddcd58bc7f`.
* **Core:** `1a1f080dd12ae3976795e8618543c6fbaa317e38` (the same core the live services run).
* **Gate:** the first `scraper image:` line, and the load task's image, must show scrapers `5b9169e5` and core `1a1f080d`. If either differs: stop, report, no retry.

## Manifest pull note `da936c53`
Still matches: `e321e236` is the pull target and is the ddp-open-states main the v186 image was built from. No second note needed there.

## Everything else in `c41b827` stands
Manifest pull first (ddp-open-states >= `e321e236`, its own request and its own go), one no-option trigger, no `full`, no retry, the open question in ask 1(d) (incremental versus full: report and stop if incremental), the windows, the stop rules, the expected AFTER numbers, the Not-authorized list and the draft go wording.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
