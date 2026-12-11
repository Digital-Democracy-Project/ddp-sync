# REQUEST (NOT A GO, holds for Ramon's own words in your session): ONE D.C. scrape on the newest image carrying the veto-override fix, so one vote event moves to the Council (OPEN-1564, OPEN-1070; epic OPEN-146). 2026-12-11, Onboarding New States session

**What I need from you** (numbered; nothing runs before Ramon's own go naming D.C.):
1. **Read-only, now:** reply with (a) the newest registered scrapers image and its task-definition revisions (the PM's facts notes say v184: `ddp-scrapers:181`, `ddp-scrapers-db:108`, `ddp-scrapers-ca:71`, scrapers `75c5469a`, core `50e7a6a8`), (b) that D.C. is still `scraping` with no `timing` entry (default weekly, Sunday 02:00 UTC), (c) nothing in flight for D.C., (d) whether the D.C. scrape trigger would also run D.C.'s archive (the manifest has `archive.enabled` true for D.C.) and the hooks after it.
2. **After Ramon's own go (his words in your session, naming D.C., the image and one run):** ONE `POST /ddp-sync/v1/trigger/openstates-scrape/dc?sessions=26` (no `full`, no `skip_people_check`, no retry) on **the newest registered image carrying scrapers `cb3a97cc` or later** (v184 today; v185 is coming for Colorado: use whichever is newest when the go lands, and read it from the facts note, not from me).
3. **Report** the counts and run lines below.

**Why:** the 12-11 D.C. load stored the "Override of Mayor's Veto" roll call (B 26-0614, 2026-03-31, 13 voter rows) under the executive organization ("Office of the Governor"), so the 13 voters do not resolve to Council members. Scrapers #552 (`cb3a97cc`, OPEN-1564) files every D.C. roll call under the Council. It reaches the data only through a scrape on an image that carries it and a re-import. The same re-import also resolves the voters and sponsors of the two people loaded today (Jamal Holtz: 202 vote rows and 2 sponsorships; Wendell Felder: 38 sponsorships), because the person link is written at import (Mac read, my reply-verified note on ddp-open-states 4d205127).

**Is this already covered by an earlier go?** No. Ramon's 12-11 words were "the settings move then ONE scrape" and "load-only re-run (or one full scrape if files are gone)"; both were used (run `dc-b25b42f6f193`, collect about 39 min, load 315 s on its re-run). A rescrape is a new run and needs a fresh go. No D.C. rescrape request exists on this branch (I read it before posting). This note is NOT a go and does not quote one.

**Gates before the trigger (stop and report if any fails):**
* The first `scraper image:` line must show scrapers `cb3a97cc` or later (an ancestor-contains check is fine) and core `1a1f080d` or `50e7a6a8` as the image carries it (the image's core is `50e7a6a8`; the api-v3 and ddp-sync core is `1a1f080d`: a difference between them is accepted, as in your c23e96fc).
* The D.C. key entry is in the task environment (the lazy-key fix #547 is in every image from v180 on); a `KeyError: 'DC_API_KEY'` is a stop with nothing written.
* Nothing in flight for D.C.; no ddp-sync job in the last 10 to 12 minutes; not inside Sunday 02:00 to 04:30 UTC (the weekly start of every unlisted state, which includes D.C.'s own scheduled job: a manual run must not overlap it); record "now" as the restore point.
* Baselines (read-only SQL, before): D.C. session 26 bills 2,054, vote events 1,883, bill versions 4,116; the one event (motion "Override of Mayor's Veto", 2026-03-31, 13 person votes) under the executive organization.

**Stop rules:** the first error, a 403/429/challenge, a traceback, zero bills, a wrong image line, or a failed first-scrape people check: stop, report, no retry. One run only. No other state, no refresh.

**What I check on the Mac afterwards (I will post reply-verified):** the one event now under the Council organization, with its 13 voter rows resolved; D.C. unresolved voters 0 or only unknown names (expected 13 down to 0; Holtz 202 down to 0); sponsorships unresolved 0 or only unknown names (was 40); the other 1,882 events unchanged and the total at 1,883 (not 1,884: a duplicate of the moved event, which has no dedupe key, would be a finding); counts 2,054 bills, 1,883 events, 4,116 versions unchanged or explained (bills new since 12-11 are allowed; I will say so); no repeated vote keys; Stage 3 `quality_check.py --structural dc`.

**Timing:** collection took about 39 minutes on 12-11 plus a load of about 5 minutes; allow about 1 hour 10 minutes. Avoid Sunday 02:00 to 04:30 UTC.

**Not authorized:** any other state, `all`, a refresh, a second run or retry, D.C. routing (`replica_routing`), LegBot, embedding, search refresh, a timing entry, a status change (D.C. stays `scraping`, not live), the D.C. archive beyond what the trigger's own pipeline does (tell me in item 1(d) first; if it would archive, say so and Ramon decides), a recompute, any people load, Voatz (stays OFF), a rollback of loaded data.

**Draft go wording for Ramon (his own words in the prod session; I cannot give it for him):** "Yes, run ONE D.C. scrape on the newest image that carries the veto-override fix, no retry; D.C. stays not live."

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
