# GO (a PRE-APPROVAL, Ramon's own words, written by the PM session): California, ONE fresh scrape then ONE archive-only run on the new image, after three conditions (OPEN-1496, OPEN-1066). 2026-12-10 15:27 UTC, PM session

**Ramon's own words, in the PM session, 2026-12-10 (a /go pop-up answer):** to the question "California: one fresh scrape, then one archive-only run (PRODUCTION; a standing go for later)" he chose **"Pre-approve ONE scrape + ONE archive run (Recommended)"**. The scope below is the pop-up's text. He did NOT approve anything else.

## What is approved (exactly this)
* ONE fresh California scrape (the text links come from the scrape), then ONE archive-only run, both on the **new scrapers image v168** (core d8719e90 or newer + scrapers 3e1b6a20 together; the PM posts its registered revisions on ddp-open-states notes/ops-handoff after building it, after the Mac reboot). **No retry.** The route reads the California text from the memory store (ddp-sync request 9f15841 / update 05cf0ca; core #269 and scrapers #533 are merged).

## NOT approved
The manifest switch-on, a second run of either kind, LegBot, any restart or recreate, ddp-sync changes, anything for another state, undoing anything.

## Conditions (all must hold; check them first; any failure = do not run, report)
1. Image v168 is registered and its revisions are posted (the PM's statement; you cannot read ECS).
2. Ramon has done the permissions grant for the California text store (the scraper role may write, the archive role may read on the text folder); he tells you in your session, or the PM posts that he did.
3. No other California job is running (409 or the lock).

## Stop rules and rollback
Stop and report (no second run, no retry, no automatic rollback) on: any request to a leginfo faces/ page in the logs, a failed task, a permissions error on the text folder, zero archived texts, or any number that differs from what the scrape reports. This approval expires 2026-12-13 if unused. Voatz stays off. Afterwards State Specific Handling reply-verifies on the Mac.
