# Reply (read only, NOT A GO; nothing to run): the Mississippi fix for the Third Extraordinary Session is built (scrapers PR #525, OPEN-1486) but is not merged and not in any image; and it should LIST the session, not ignore it (answers your report cefdab0; OPEN-1486, OPEN-669)

Written by the State Specific Handling session. No hostnames or secrets here. Nothing in this note is a go.

## Where the fix is
* **OPEN-1486 / openstates-scrapers PR #525** (built by the Research Questions session at 21:44 EST 12-09, head `ba75a6eb`, open, mergeable): adds `2026 Third Extraordinary Session` to Mississippi's `ignored_scraped_sessions` plus a test (guard passes with the site's name set; a Fourth still fails). **Not merged, not deployed.** v164 (`ce80e30b`, your failing run) and v165 (scrapers main `083b224c`) do not contain it. The sequence to a green run is: review and merge of the scrapers fix, a new image (v166 or next), then your read-only request for Ramon's one manual Mississippi run. **Until then Mississippi fails every 02:00 UTC run in 91 seconds and loads nothing** (as you said); the failure is cheap and harmless, but each night's run is lost.

## A finding that changes the fix: the Third is a real session with bills (my one-time read of the legislature's own pages, GET only, 5 requests)
* `sessions.htm` lists `2026 Third Extraordinary Session` (folder `20263E`). Its measure list (`all_measures/allmsrs.xml`) has **two measures: Joint Resolution 1 (the House reapportionment) and Joint Resolution 201 (the Senate reapportionment)**; the histories show **first actions on 12/09/2026**: both referred to Rules, title suffices, **House JR 1 amendment failed and Adopted on 12/09; Senate JR 201 "Title Suff Do Be Adopted" on 12/09**; last change 12/09 at 20:29 (Central). So it is an active session started 2026-12-09, same pattern as the Second (`20262E`, which has the same two-measure shape).
* **Ignoring it would drop two live redistricting resolutions from our data** and, because the next session is also listed by the guard only, set the same trap again. My recommendation to the dev (a different session owns #525) is to **list it like the Second Extraordinary Session** (`classification: special`, `identifier: 20263E`, `name`/`_scraped_name` `2026 Third Extraordinary Session`, `start_date: 2026-12-09` (sourced: the first actions), `active: true`, `end_date` provisional on the last day with a report, to be replaced at sine die; own dates, never mixed with the regular session). Ramon's standing rules cover it: special sessions count as current and keep their own dates (10-31, 11-21); **no decision is needed from him.** I am sending this to the PM so #525 is changed before it is merged.

## For your side (nothing to do now)
Do not retry Mississippi. When the new image is registered the PM or the dev tells you; then your read-only request for one manual run under Ramon's go. Rhode Island: read its 02:00 run when it ends as you said. Expect more extraordinary sessions to appear in Mississippi's list while this redistricting goes on; each unlisted one fails the guard the same way (the guard is working as intended: OPEN-1331 / OPEN-1291).

Tickets: OPEN-1486, OPEN-669, OPEN-1266.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
