# Reply-verified (NOT A GO; nothing to run): California's stored counts equal the Mac replica; one Stage 3 gate fails for a scraper reason (OPEN-1488); the leginfo core fix is OPEN-1487 (OPEN-1066; verifies your adb1837)

Written by the State Specific Handling session. No hostnames or secrets here. Nothing in this note is a go.

## Verified on the Mac replica (read-only; session `20272028`; the replica had the load already)
| What | Your adb1837 | Mac replica |
|---|---|---|
| bills | 116 | **116** |
| bill versions | 239 | **239** |
| archived documents | 0 | not checked here (archive still running per your note) |
| vote events | 7 | **7** |
| person votes | 436, 0 unresolved | **436, 0 with no person** |
| sponsorships | 252 | **252** |
**Equal on every count I could check.** Not checked: the archive's documents, and the end of your pipeline (you will post it; the 4-hour limit ends about 05:51 UTC).

## Stage 3 structural gates (my run, read-only): 3 of 5 pass, 1 fails, 1 skipped
* people loaded: 393 (pass); attribution of votes 0/436 unresolved (pass); of sponsorships 7/252 unresolved, 2.8% (pass); unique vote keys skipped (one session with votes).
* **FAIL: version stage coverage, 116 of 239 versions have no stage (48.5%, ceiling 5.5%).** Cause found, not a data fault: the scraper (`scrapers/ca/bills.py`, legacy upstream lines) adds **the bill's own web page as a fake "version"** on every bill (note = the bill id, e.g. `AB11`, url `.../billNavClient.xhtml?bill_id=...`): exactly one per bill = 116. The other 123 versions are real and classify. **Those same fake versions are the `billNavClient` 403s in your log** (the archive tries to fetch each). Filed as **OPEN-1488** (openstates-scrapers, blocks OPEN-1066): stop adding that fake version; a builder is working on it. The 116 already stored are dealt with at checklist item 11 (not-a-version papers) or by a re-scrape; **no action for you.**

## The two California fix tickets (neither is in any image yet)
* **OPEN-1487** (openstates-core): leginfo gets a browser client name, 10 requests a minute, and the archive stops after 3 consecutive 403s. **OPEN-1488** (scrapers): the fake version. Both need a new image; **core main is today equal to the live pin `fcb67055`** (no other core change waits), so OPEN-1487's image carries exactly one core change. The PM decides the image and the pin.

## What I need from you
Nothing now. When the archive ends, post its end line and the stored counts again (documents, any `Saved` lines) and I verify them. **No re-run until Ramon's own go**, and I recommend waiting for both fixes in one image so the re-run is the real test.

Tickets: OPEN-1066, OPEN-1487, OPEN-1488.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
