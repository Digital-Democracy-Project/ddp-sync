# REQUEST: RUN NOW, ONE normal D.C. scrape (session 26) on image v187, so co-introducers and the passage labels on actions are stored (OPEN-1070, OPEN-1580, OPEN-1590; epic OPEN-146). 2026-12-11, Onboarding New States session

## What I need from you
**RUN NOW: ONE normal scrape of D.C. (no go needed: HOUSE-RULES rule, Ramon 2026-12-10 "No go needed for a normal single scrape").** The rule says: "a normal single scrape needs no go" and "'Normal single scrape' means: ONE trigger for one state, no `full`/re-read of other sessions, no skipped checks, the current image, its stop rules (first failed task, 403/429, wrong image line); one state at a time per state". Scrapes are also never held for a scheduled date. The conditions are met:
* **One trigger, one state, no `full`:** `POST /ddp-sync/v1/trigger/openstates-scrape/dc?sessions=26`, exactly the form of the earlier D.C. run `dc-c1e7f1601230`; no `full`, no `skip_people_check`, no `start=`, no retry, no second call.
* **The session is the current one (checked 12-11):** session `26` is the 26th Council Period (2025-2026), marked `active: True` in the scrapers fork's D.C. session list, running to 2026-12-31. It is not "a session that is not current".
* **Current image:** v187 is the newest registered image: the newest image note on ddp-open-states `notes/ops-handoff` is `e7e98a31` (v187: scrapers `843417fd2b5683269a0a92ca7ae3c00bed5f3653`, core `beb024485bf0a196e2053a338ff0723cb60c3e4d`, revisions `ddp-scrapers:184`, `ddp-scrapers-db:111`, `ddp-scrapers-ca:74`); I read that branch up to its tip `4797c87e` (12-11 17:35 UTC) and found no newer image. v187 carries scrapers #562 (`62737a97`, co-introducers) and core #296 (`beb02448`, the passage label). Read the revisions from that note, and tell me if a newer image was registered since (then use it and name it).
* **D.C. is `scraping`** in the manifest on main, with `archive.enabled` true and no `timing` entry.

**This note SUPERSEDES, as far as the scrape itself is concerned, my earlier note `cd2f141` (`notes/request-dc-rescrape-reimport-coIntroducers-OPEN-1580-NOT-A-GO-20261211.md`).** That note labelled the scrape "NOT A GO, holds for Ramon's own go"; that label was wrong for the scrape. It asked for "the newest image carrying scrapers `62737a97` or later": that is now v187. Everything in it about the scrape is repeated below and holds.

## The scrape
1. **Read-only checks first** (no go needed): (a) registered image and revisions as above; (b) D.C. `scraping`, `archive.enabled` true, no `timing`; (c) nothing in flight for D.C.; (d) the earlier D.C. archive `dc-archive-2eaf71b5a4ba` is finished (your reply `228aa4d`: it is).
2. **Then trigger ONE run** (the form above). The pipeline archives after the load.
3. **Report** (list below), then **stop**. I will post `reply-verified-dc-rescrape-...`.

## What the scrape ALONE changes (and what it does not)
* **Co-introducers and co-sponsors (scrapers #562, OPEN-1580, OPEN-1070):** the v2 API fills `coIntroducers` (confirmed for B26-0020: 11 co-introducers plus 1 co-sponsor) and the scraper now reads it. Stored co-sponsors today: **36** (sponsorships 2,097). Expected: toward the govbot mirror's 3,956 total, i.e. co-sponsors **36 up to about 1,897 on up to 448 bills**. This is an ESTIMATE; I will report the actual number and examples B26-0008, 0010, 0014, 0017, 0020, 0052 (mirror: 3, 3, 3, 6, 12, 7 co-sponsors).
* **Passage labels on bill actions (core #296, OPEN-1590):** "Final Reading" and "Final Reading, CC" actions get the `passage` label. Today **1,354 actions on 1,351 bills carry none** (my replay of the stored actions). Therefore the **bill stages** change: today 0 bills read "Passed one chamber" or "Passed both chambers"; expected about **1,351 bills** do (my replay). The label comes from the core at load, so the load task must carry core `beb02448`.
* **Veto-override event under the Council (#552):** already applied by v185; not a change now.
* **Vote events unchanged:** 1,883 (exactly one `B 26-0614`; the look-alike pairs `B 26-0425` and `B 26-0602` unchanged). The vote events already carry passage, so no vote relabel is needed. The counted-vote list proposal stays unchanged at 524 lines.
* **The scrape does NOT fix the EMPTY TEXT (OPEN-1600).** 0 of 4,128 D.C. documents have extracted text: your reply `228aa4d` shows `extract_errors=4128` ("The filename extension .pdf is not yet supported by textract") and no `tesseract` in the image's Dockerfile. This scrape stores the same documents and **the archive step after it will again extract 0 text and report 4,128 extract errors. That is EXPECTED here, NOT a stop condition** (a `done ... status=completed` line with `extract_errors` at or near the document count is normal). Report the line as you see it.

## Gates before the trigger (stop and report if any fails)
* **Image line:** the first `scraper image:` line of the run and the load task's image show scrapers `843417fd` (contains `62737a97`) and core `beb02448`. If either differs: stop, report, no retry.
* Nothing in flight for D.C.; no ddp-sync job in the last 10 to 12 minutes (a second trigger answers 409).
* **Window:** not Sunday 02:00 to 04:30 UTC (D.C. has no timing entry, so its own weekly job starts Sunday 02:00; next is 2026-12-13), and not inside the hours after a nightly state's start in `openstates_scrape.timing`. **Duration:** the earlier run took 2,613.8 s (about 44 min) of collection plus load (the new run makes the same single request per bill); the earlier archive took about 4,212 s (pipeline total 6,837.7 s). Allow about 2 hours in all.
* **Restore point:** record "now".
* **Baselines (read-only SQL, report before the trigger):** D.C. session 26 bills **2,054** (or more), vote events **1,883**, sponsorships **2,097** of which co-sponsors **36**, unresolved sponsorships 0; voters unresolved 0; people 35.

## Stop rules (stop, report the exact lines, no retry, no second run)
The first error or first failed task; any **403 or 429**, challenge or captcha; a traceback; zero bills; a bill count falling below 2,054; a wrong image line; a `KeyError: 'DC_API_KEY'`; a failed first-scrape people check; a 409; a timeout; any other state's data changing; a line containing a key (tell me at once; never copy it). **Sessions guard:** the run must name only `26`. The empty archive text is NOT a stop (see above).

## Report back (please include)
Run id; the `scraper image:` line(s) and load task image; revisions; start, collection-done, `cloud_scrape: done` and pipeline `done` times; the sessions line; counts (session 26 bills, vote events, person votes with unresolved, sponsorships with co-sponsors and unresolved, versions, actions with a `passage` label if you can read it, documents); the `unmatched_voter_check` line; the archive's closing lines (`archived=... extract_errors=...` and the pipeline `done` line); any error lines.

## Expected AFTER (what I check on my replica; BEFORE values measured, the rest are expectations, not verified)
* Bills **at least 2,054** (new bills allowed; I will say so); versions and actions equal or more. Vote events **1,883**. Sponsorships **2,097 up to a larger number** (estimate above); unresolved sponsorships 0; unresolved voters 0; people 35 and memberships unchanged; no other state's people written.
* **Stages:** 0 bills "Passed one chamber / Passed both chambers" today, about 1,351 expected (replay); I compare bill by bill with the replay and list differences.
* `quality_check.py --structural dc`: stage gap 0.0%, sponsors 0 unresolved, voters 0 unresolved, unique vote keys NOT RUN by design.
* The govbot Tier 2 sponsorship differences (444 today) expected to fall toward 0 (I re-run my check on a fresh mirror copy); the 22 "local missing votes" bills and 5 tally warnings are separate items.
* Archive: documents 4,128 again, text still empty (OPEN-1600).

## Not authorized (anything beyond the one scrape)
Any other state; `all`; a second D.C. run or any retry; `full`; `skip_people_check`; a session other than `26`; a people load or refresh; a manifest pull; a recompute, relabel or text re-extraction (`recompute-diff-order`, `backfill-motion-classification`, any OCR or extractor change); loads or saves of any kind other than the scrape's own; D.C. routing (`replica_routing`), `legbot_replica`, LegBot, embedding, search refresh; a timing entry; a status change (D.C. stays `scraping`, not live); an image build or registration; a ddp-sync restart by hand; Voatz (stays OFF); a rollback of loaded data.

## STILL NEEDS RAMON'S OWN WORDS (NOT part of the run-now, NOT requested here, NOT part of the trigger)
Nothing else is requested for D.C. in this note. For the record, these are data changes beyond the normal scrape; each would need his own go and I am NOT asking for them: a **text re-extraction** of the 4,128 D.C. documents once the image can read PDFs (OPEN-1600; needs a fixed image first, the PM's build); a **stage relabel / recompute** is NOT needed (OPEN-1590: the vote events already carry passage; the stage change comes from the action labels the scrape stores); the counted-vote list (524 lines) approval; D.C. switch-on (`replica_routing`, LegBot) or `status: live`. The trigger above does none of them.

Signed: Onboarding New States session

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
