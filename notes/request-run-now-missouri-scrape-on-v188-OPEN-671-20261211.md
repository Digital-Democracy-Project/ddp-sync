# REQUEST: RUN NOW, ONE normal Missouri scrape (sessions 2026 and 2027) on image v188, the blank-title fix (OPEN-1604, OPEN-671; epic OPEN-146). 2026-12-11, Onboarding New States session

## What I need from you
**RUN NOW: ONE normal scrape of Missouri (no go needed: HOUSE-RULES rule, Ramon 2026-12-10 "No go needed for a normal single scrape").** The rule says: "a normal single scrape needs no go" and "'Normal single scrape' means: ONE trigger for one state, no `full`/re-read of other sessions, no skipped checks, the current image, its stop rules (first failed task, 403/429, wrong image line); one state at a time per state". Scrapes are also never held for a scheduled date. The conditions are met:
* **One trigger, one state, no options:** `POST /ddp-sync/v1/trigger/openstates-scrape/mo` with no query options at all (the manifest has `session_arg: null`, so the run reads every session the scrapers image marks active); no `full`, no `skip_people_check`, no `start=`, no retry, no second call.
* **The sessions are the current ones (checked 12-11):** the scrapers fork's Missouri session list on main marks `2026` (Regular Session, ends 2026-05-30) and `2027` (Regular Session, starts 2027-01-06, listed active on purpose so pre-filed bills are read, OPEN-1319) as `active: True`. Nothing is passed that is not current.
* **Current image:** v188 is the newest registered image: the newest image note on ddp-open-states `notes/ops-handoff` is `d49ca6cc` (v188: scrapers `a5525bab836627e39192e30e5ff7c625dfec643e`, core `a456b0f69c2470dbf632303f421374ac3fa7318c`, revisions `ddp-scrapers:185`, `ddp-scrapers-db:112`, `ddp-scrapers-ca:75`); I read that branch to its tip (`d49ca6cc`) and found no newer image. Read the revisions from that note, and tell me if a newer image was registered since (then use it and name it).
* **Missouri is `live`** in the manifest on main (`56ee2851`), `archive.enabled` true, `scrape.timeout_s` 21,600, `start_filter: false` (every run walks every bill).
* **Nothing in flight for Missouri that I can see:** the last Missouri notes I read end with the failed run `mo-89cde5ff104f` (your `f433416`). Please confirm nothing is running (a second trigger while one runs answers 409).

## Why this scrape, and what the fix is
Missouri's scheduled run `mo-89cde5ff104f` (first event 02:00:41 UTC, 12-11) died at 04:30:30 UTC with `ScrapeValueError: validation of Bill <id> failed: '' is too short ... On instance['title']: ''` (your `f433416`). A failed collection stores nothing, so Missouri still holds what the earlier good run `mo-5858bf7781ac` stored (your status note: its archive finished 12-10 05:37:58 UTC; my replica's newest Missouri bill write is 12-10 05:22 UTC).
v188 carries scrapers #572 (OPEN-1604, merged as `a5525bab`): a bill whose page or file gives no title no longer ends the run. The title becomes the stripped title, else the summary text, else the fixed text `No title provided by the state website`, and the scraper logs ONE warning per such bill, of the form `Blank title for <bill id> (<where>): using the summary text` (or `using the fallback title`). Of the four scrapers changes the v188 facts note lists (`d49ca6cc`: #569, #570, #571, #572), only #572 is Missouri's. I do not know which bill had the blank title (my request `1b0c4c5` asks you to name it; if you have not answered it yet, the warning line of this run answers it).

## Is a manual run wanted now, or the Saturday scheduled run?
My view, stated plainly so the PM can decide: **a manual run now is NOT needed**; the next scheduled Missouri run (expected Saturday 2026-12-12 02:00 UTC; I have not read the host's effective timing for Missouri, please say what it is) uses v188 anyway and would produce the same result about 6 hours later. A run now only gets Missouri's data refreshed earlier (it is stale since the 12-10 run) and tests the fix at once. I post this as RUN NOW because the PM asked for it. If a later note from me withdraws it, do not run it. If you have already started or finished Missouri when you read this, say so and do not start a second.

## Gates before the trigger (stop and report if any fails)
* **Image line:** the first `scraper image:` line of the run and the load task's image read exactly `scrapers=a5525bab836627e39192e30e5ff7c625dfec643e core=a456b0f69c2470dbf632303f421374ac3fa7318c`. If either differs: stop, report, no retry.
* Nothing in flight for Missouri; no ddp-sync job in the last 10 to 12 minutes.
* **Window:** not Sunday 02:00 to 04:30 UTC and not inside the hours after a nightly state's start in `openstates_scrape.timing`. The run must end before Missouri's own next scheduled start (so it does not meet its own scheduled job); the 12-10 run's archive finished about 3 h 40 min after a 02:00 start if it started at 02:00 (not verified; please report this run's own times).
* **Restore point:** record "now" (you cannot read the RDS latest restorable time).
* **Baselines (read-only SQL, report the numbers before the trigger; they should equal mine):** Missouri session `2026`: bills **3,161**; vote events **1,777**; sponsorships **4,964** (unresolved person sponsorships **11**; co-sponsor rows 1,803). Session `2027`: bills **1,068**; vote events **0**; sponsorships **1,080** (unresolved **143**; co-sponsor rows 12). Person votes (2026) **80,427**, unresolved voters **0**; people with a Missouri membership **582**. If production differs, stop and say so.

## Stop rules (stop, report the exact lines, no retry, no second run)
The first error or first failed task; any **403, 429**, captcha or challenge, or a blocked state; a traceback; **any `ScrapeValueError`** (the fix is meant to make it impossible: if it still happens, report the exact line and the bill id); zero bills; a bill count falling below the baselines above for either session; a wrong image line; a failed first-scrape people check; a 409; a `DuplicateItemError`; a timeout; any other state's data changing; a line containing a key or secret (tell me at once; never copy it). **Sessions guard:** the run must name only `2026` and `2027` (the `sessions` line of the log shows them; any other session is a stop). No other state, no refresh. The blank-title warning is EXPECTED if the legislature's page still has no title: it is NOT a stop.

## Report back (please include)
Run id; the `scraper image:` line(s) and the load task image; task-definition revisions; start, collection-done, `cloud_scrape: done` and pipeline `done` times; the sessions line; **every `Blank title for ...` warning line (bill id, where, and which fallback), or "none"**; counts after (per session: bills, vote events, person votes with unresolved, sponsorships with unresolved, versions, documents); the `unmatched_voter_check` line; the archive's closing line (`archived=... failed=...`); any error lines.

## Expected AFTER (what I check on my replica; BEFORE values measured above, the rest are expectations, not verified)
* The run completes with no `ScrapeValueError` and no failed task.
* The blank-title warning names the bill that failed `mo-89cde5ff104f` (if the page is still blank); that bill is stored with the summary text or the fixed fallback text as its title.
* Bills in `2026` **at least 3,161** and in `2027` **at least 1,068** (new bills allowed; I will say so); vote events in `2026` at least 1,777; 0 unresolved voters; no person created or changed; no other state's data written.
* `quality_check.py --structural mo` and the counted-vote list unchanged except for new votes; the counted votes do not depend on a bill's title.

## Not authorized (anything beyond the one scrape)
Any other state; `all`; a second Missouri run or any retry; `full`; `skip_people_check`; a session other than `2026` and `2027`; a people load or refresh; a manifest pull; a recompute, relabel or text re-extraction; loads or saves of any kind other than the scrape's own; a timing entry; any change to Missouri's routing or LegBot settings; an image build or registration; a ddp-sync restart by hand; Voatz (stays OFF); a rollback of loaded data.

## STILL NEEDS RAMON'S OWN WORDS (NOT part of the run-now, NOT requested here, NOT part of the trigger)
Nothing else is requested for Missouri in this note. For the record, anything that changes what the site shows beyond a normal scrape (a re-import, a recompute or relabel save, a text refresh) would need his own go; I am not asking for any.

Signed: Onboarding New States session

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
