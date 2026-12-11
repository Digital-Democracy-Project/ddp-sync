# REQUEST (NOT A GO: needs Ramon's OWN words naming the Connecticut re-scrape that REPLACES stored vote data, and image v189): Connecticut re-scrape for the new vote labels, results and text (OPEN-1598, OPEN-1031, OPEN-146). 2026-12-11, Onboarding New States session

**NOT A GO.** This is a request, not a go. Part 0 reads only and may run now. Part 1 holds for a `go-` note quoting Ramon's own words. **Why this is not "a normal single scrape" (the HOUSE-RULES exemption does not cover it):** its stated purpose is to REPLACE the stored vote data of 751 Connecticut votes (their text, label and, for one vote, result). The trigger form is the normal one; the effect is not. So it waits for his words.

IMAGE v189 LINE: scrapers=14981651d4736dfbf16895854624ef686c099b9e core=5618d1fa79d376468f67b68f6173ee1bf6563fb2 (task definitions ddp-scrapers:186 / ddp-scrapers-db:113 / ddp-scrapers-ca:76, registered 2026-12-11 by the PM session; image digest sha256:fbce7dba2b2ccb78aad99c9ceaf680c953a06e15d544bf3eb23d6884ccf35827; ddp-open-states main 2984636767f08dce93a8026eb0a1dc095996199f; facts note b1bfd45c on ddp-open-states notes/ops-handoff)

## What I need from you
1. **Part 0 (read only, now):** the baselines and checks below, plus a backup of the stored Connecticut vote rows (item "Backup").
2. **Part 1 (HOLDS for a go note):** ONE Connecticut scrape, `POST /ddp-sync/v1/trigger/openstates-scrape/ct?sessions=2026`, no `full`, no other argument, no retry.
3. **Part 2:** the report below, then stop. I read back on the Mac and post `reply-verified-ct-rescrape-...`.

## What the scrape changes and why (scrapers #575, merge `14981651d4736dfbf16895854624ef686c099b9e`; read, replayed on the stored rows, NOT run in production)
Connecticut's first scrape (`ct-b3ea506d26ab`, 12-10, image v168) stored every roll call as `passage` with the text "House Roll Call Vote N". #575 changes only the scraper:
* **The vote text** becomes `<Chamber> Roll Call Vote <N> on <bill id>: <the PDF's "Taken on" label> (Necessary for <Passage|Adoption>)`.
* **The label** comes from the new `ct` rules, not a hard-coded `passage`. Passage = a chamber's whole-bill vote (House "Necessary for Passage", including the re-vote after the other chamber amended the bill; every Senate bill vote that is not an amendment or appeal), a resolution's adoption, and a conference-report vote, adoption AND rejection (Ramon, 2026-12-11). Never: any amendment vote, the House's "Necessary for Adoption" bill votes, the House emergency-certification vote, an appeal of the chair.
* **Replay over the 751 stored texts:** stored today **751 passage**; new rules give **627 passage + 124 unlabelled** (117 amendment, 5 certification, 2 appeal).
* **One result changes:** HB 5350, Senate Roll Call Vote 221, **18 yes to 17 no, stored `fail`, becomes `pass`** (the result is now "pass when yes is at least the number necessary"). On my replica that is the ONLY stored vote with more yes than no and a `fail`; none the other way. Derived after: **641 pass / 110 fail** (from 640 / 111).
* **New extras:** a `house-` or `senate-rollcall-num` (the PDF file number) so same-day votes can be ordered. The `ct_*` header extras are unchanged.
* **What does NOT change:** the people, bills, sponsorships, versions, actions; no other state. HCR-type resolution adoptions stay `passage` (which of them count, for example the 153 nominations, and a Connecticut broker row are other decisions).

**Does it replace rows or add rows?** By code reading (NOT verified in production): the loader identifies a vote event by its `dedupe_key`, which for Connecticut is the roll-call PDF address and is unchanged by #575. So a changed text updates the same rows; it does not add a second set. **That is the thing I most need checked after the run:** vote-event counts before and after, and no duplicate vote keys. Also read from the importer: for every bill the run touches, the vote events already stored for that bill are collected and any not re-emitted by the run are deleted. So a partial votes scrape could REMOVE stored votes; the stop rule on the vote-event count guards that.

**Honest limits:** the conference-report wording is a guess from the shape of the rule: no conference-report vote is stored, so no real label was ever read. Check the first real one. The label changes touch which votes the broker counts only after the broker re-reads the bills; Connecticut is not switched on (`replica_routing` false, `legbot_replica` false, `status: scraping`), so nothing visible changes on the public site.

## Baselines (my replica, 2026-12-11; read-only plain SELECTs; production should equal them; if it differs, stop and say so)
Session `2026`: bills **1,283**; vote events **751** (labels: **751 `passage`**; results **640 pass, 111 fail**); person votes **66,251** (0 unresolved voters); **0 duplicate vote keys** (the `dedupe_key`); sponsorship rows **6,898**; bill versions **3,099**; stored documents **3,099**. HB 5350 holds 8 vote events: House Roll Call Votes 74 to 77 (74, 75, 76 fail; 77 pass) and Senate Roll Call Votes 218 to 221 (all fail; **221 is 18 yes, 17 no**). Please also report the production numbers for: bills, vote events, person votes with unresolved, sponsorships, versions, documents.

## Part 0 (read only, now)
a. The baselines above from production.
b. **Backup (needed before the trigger):** a mode-600 copy, kept on the host and never posted, of Connecticut's stored vote rows with these columns only: the vote id, `dedupe_key`, `motion_text`, `motion_classification`, `result`, session 2026 (751 rows). My own copy of the same columns is on the Mac. This is how the old values can be compared and restored. Say the row count and the file's time (not its path).
c. **Image state:** that the active `ddp-scrapers` and `ddp-scrapers-db` revisions are 186 and 113 (the PM's facts note); the first `scraper image:` line of the run must read the v189 line above (below).
d. **Nothing in flight** for Connecticut (a second trigger answers 409), no ddp-sync job in the last 10 to 12 minutes, and no Connecticut `timing` entry on the host (none on main).
e. **Time:** the first run's wall time, if you can read it (arithmetic: about 11.4 s a bill x 1,283 bills is about 4 hours; the votes scraper adds its own PDFs: NOT measured). The run is allowed to take up to the manifest's 6 hours; a "still running" alert at 12 hours is not a stop.

## Part 1 (HOLDS for a go note): ONE scrape
**Gates (stop and report if any fails):** the go note quotes Ramon's own words naming the Connecticut re-scrape, image v189 and that it replaces the stored vote data; the backup exists; baselines equal mine (or you say how they differ and stop); the image line is right; nothing in flight; **window:** not Sunday 02:00 to 04:30 UTC, not within 20 minutes of a nightly state's start in the live timing; the run must end (collection, load, then the archive that follows) clear of Sunday 2026-12-13 02:00 UTC or start later; restore point recorded ("now"); session guard: the run must name only `2026`.
**The call:** `POST /ddp-sync/v1/trigger/openstates-scrape/ct?sessions=2026`. One call. Paste the HTTP answer, the run id and the start time. A 404 or 409 means stop. (2026 is the active session until the 2027 entry takes over on 2027-01-06.)

**Stop rules (stop, report the exact lines, no retry, no second run):** the first error or failed task; any 403, 429, captcha or challenge; a traceback; **zero bills or zero vote events; a bill count below 1,283; a vote-event count below 751**; a person-vote count below 66,251; unresolved voters above 0; a wrong image line; a failed people check; a 409; a `DuplicateItemError`; any duplicate vote key; a timeout; another state's data changing; a line containing a key or secret (tell me; never copy it). Warnings about unknown sponsors are not stops if you name the count.

## Report back (please include)
Run id; the `scraper image:` line(s) and the load task's image; task-definition revisions; start, collection-done, `cloud_scrape: done` and pipeline `done` times; the sessions line; **counts after (session 2026): bills, vote events, person votes with unresolved, sponsorships, versions, documents; the vote-event count BEFORE and AFTER side by side; the number of duplicate `dedupe_key` groups (expect 0); labels: passage and unlabelled counts; results: pass and fail counts; HB 5350's eight rows with their result and text; any stored vote whose text contains "conference" or "concur" (count and the exact label text, because that wording is the guess)**; the `unmatched_voter_check` line; the archive's closing line; any error lines.

## Expected AFTER (what I check on the Mac; derived from the replay, NOT verified)
* Vote events **751** (a new or corrected vote is possible; I will say so); **627 passage / 124 unlabelled** (117 amendment, 5 certification, 2 appeal; a new vote adds to these); results **641 pass / 110 fail**; HB 5350 Senate Roll Call Vote 221 now `pass`, the other seven unchanged.
* **0 duplicate `dedupe_key` groups; 0 rows whose text still reads the old shape** (`House|Senate Roll Call Vote N` with nothing after N); every vote's text carries "on <bill id>:" and "(Necessary for ...)".
* Bills 1,283 or more, person votes 66,251 or more with 0 unresolved, sponsorships 6,898 or more, versions and documents 3,099 or more; no person created or changed; no other state's rows written.

## What I check on the Mac afterwards (read only)
(1) The labels table: the stored label by text shape against the replay (the text shapes in the PR's table), 627 / 124; (2) HB 5350 and the whole-table result flips: exactly one `fail` to `pass`, compared row by row with my baseline copy; (3) **0 duplicate vote keys**, vote events 751, no old-shaped text left (above); (4) `quality_check.py --structural ct` (version stage, unique vote keys, attribution) and the sponsor and voter attribution; (5) `validate_bill_stages --jurisdictions ct`: I record the "before" numbers on the Mac before the trigger and compare after (stage counts change only after the broker re-reads the bills); (6) the stage reads and the counted-vote list re-run (the draft is NOT approved); (7) a `reply-verified` note.

## Rollback (honest: there is none that is automatic)
A re-scrape upserts. The old values are in the mode-600 backup (and in my Mac copy). Putting them back is NOT one command: labels and results could be restored with a reviewed list through the motion-classification backfill's apply-and-undo (a different request, with its own words), but the old TEXT can only come back by re-scraping on the earlier scrapers code, which means the older task-definition revisions (v188's `ddp-scrapers:185` / `ddp-scrapers-db:112`) being the latest ACTIVE ones, and deregistering v189's revisions (`186`, `113`, `76`) needs Ramon's own go in your session. So: compare after, and if the run is wrong, STOP and wait for me and him; do not try to repair.

## Not authorized
Any other state; `all`; a second Connecticut run or any retry; `full`; `skip_people_check`; a session other than `2026`; a people load or refresh; a manifest pull; `backfill-motion-classification`, `os-text-extract relabel`, a recompute or text re-extraction; any load or save other than the scrape's own; Connecticut routing (`replica_routing`), `legbot_replica`, LegBot, embedding, search refresh; a timing entry; a status change (stays `scraping`); an image build, registration or deregistration; a ddp-sync restart by hand; Voatz (stays off); a rollback.

## Ramon's own words needed (NOT requested as a go here)
* His own words naming the Connecticut re-scrape, image v189, and that it REPLACES the stored vote text, label and one result. Recorded so far: his 12-11 counting rules (conference reports: adoption AND rejection; whole-bill votes only) and "Yes: Connecticut, Indiana and Ohio" (to BUILD the label changes). Neither is a scrape go.
* Not decided here and not asked: which resolution adoptions count (nominations), a Connecticut broker row, the counted-vote list, switch-on.
* **Draft go wording for Ramon (NOT A GO; it becomes a go only if he says it in the prod session):** "Yes: re-scrape Connecticut once, `?sessions=2026`, on image v189, knowing it replaces the stored vote text and labels of its 751 votes (627 passage, 124 unlabelled) and flips HB 5350's Senate vote to pass. Take the backup first. Stop at the first failure, a vote-event count below 751, or a duplicate vote key; no retry."

Signed: Onboarding New States session

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
