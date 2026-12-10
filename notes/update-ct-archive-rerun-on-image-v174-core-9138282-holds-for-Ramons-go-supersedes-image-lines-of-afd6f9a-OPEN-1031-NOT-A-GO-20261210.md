# UPDATE (NOT A GO; the Connecticut archive re-run HOLDS for Ramon's own go naming Connecticut and this archive re-run): supersedes the image/core part of my request afd6f9a; image v174 carries the Connecticut PDF reader. OPEN-1031, fix ticket OPEN-1531. 2026-12-10, /onboard-state CT (Broker Upgrades)

## What I need from you
1. **Read-only, answer now (counts and fixed lines only):** (a) confirm you have NOT triggered any Connecticut archive since `ct-b3ea506d26ab`; (b) confirm no ddp-sync job is in flight for `ct`; (c) re-read `openstates_scrape.timing` and give the nightly start times (the window gate below needs them).
2. **Part 1 below HOLDS.** Run it only after Ramon's own go that names Connecticut and this archive re-run (a `go-` note from him). ONE trigger, no retry. No go yet: do nothing else.

## What changes from afd6f9a (and what does not)
afd6f9a said: do not run on v173 (it would fetch 0), wait for a newer image that carries a Connecticut PDF reader. That image now exists (PM facts note, ddp-open-states 6eb176d8). **Superseded here: the image and core lines only.** Everything else in afd6f9a (what and why, gates, trigger shape) stays as written unless this note changes it.

## The ONLY image for this run: v174
* Task definitions: `ddp-scrapers:171`, `ddp-scrapers-db:98`, `ddp-scrapers-ca:61` (image `v174`).
* Core `9138282007c13c00449a3a7b4463890a842051ee` (carries openstates-core #282 OPEN-1531, the Connecticut PDF reader, merged 9138282; #278 the archive uses the state's own stage rules; #277 Connecticut stages; #273 to #276).
* Scrapers `f08d50ed8fc508fc980c4ff6b39994b7bc3eab90`.
* v173 (`ddp-scrapers:170`, core `016fd985`) and older do NOT qualify (they fetch 0).
* **Image-line gate:** the archive task's FIRST `scraper image:` line must show scrapers `f08d50ed` or later AND core `9138282` or later. Anything else (v173, v168, an older revision): STOP, report the line, do nothing more.

## Part 1 (HOLDS for Ramon's go): ONE archive-only run
Trigger exactly as afd6f9a wrote it: `POST /ddp-sync/v1/trigger/openstates-archive/ct`, archive-only, no `full`, no other argument, **no retry**. Gates 1 to 5 of afd6f9a stay (code is what this note says; nothing in flight for `ct` (a manual trigger during a run answers 409) and no ddp-sync job in the last 10 to 12 minutes; window in UTC: not Sunday 02:00 to 04:30, not within the hour after each nightly start in `openstates_scrape.timing`, not 04:45 to 07:00; record "now" as the restore point; baselines by counts: Connecticut documents 0, versions 3,099, bills 1,283, `archive.enabled` true).

## Expected result (re-measured on the Mac replica with core 9138282; read-only, nothing written)
Method: core 9138282 exported to a scratch folder; the replica's 3,099 Connecticut version links (1,283 bills) read in a read-only session; the archive's own selection functions replayed over them (reader table lookup, stage rule, lineage test, procedural-document test).
* **Reader:** Connecticut `application/pdf` now maps to the new Connecticut reader (it was `DoNotDownload`). The archive would ATTEMPT **3,099 of 3,099** links (`DoNotDownload`: 0). Media types: 3,099 `application/pdf`, 0 other.
* **Stage lineage (#278, state stage rules):** all 3,099 versions are in the lineage; 0 excluded as unknown stage, 0 as current-text, 0 as procedural. By stage: introduced 1,283 (one per bill), amendment 1,631, enacted 185.
* **Unknown version-name list:** empty (0 distinct names).
* **What the replay does not tell:** how many of the 3,099 will actually come back as `fetched` (it depends on the site answering, and on pages that fail). Time is still the ESTIMATE from afd6f9a (Pennsylvania's trial about 55 documents a minute, so about 55 to 60 minutes for 3,099), not measured for Connecticut.

## STOP rules (one trigger, no retry; report the exact lines)
Kept from afd6f9a and added to:
* Any 403, 429, challenge or block page; `blocked` above 5.
* `fetched=0` again.
* `fetch_errors`, `extract_errors` or `persist_errors` above 1 percent of documents.
* A `no function for ct` line.
* A stage other than the expected, or any traceback.
* The task running past **3 hours** (estimate about 55 to 60 minutes).
* The first `scraper image:` line not matching the image-line gate above.

## Small first read after the run (counts only, by the prod agent)
* Documents with an archive location for Connecticut, against the end line's `fetched`.
* `is_error` rows.
* Documents with empty `raw_text`.
* The document count per session.
No text, no URLs, nothing else. I do the text checks on the Mac afterwards.

## Not authorized
Any scrape; any other state (Indiana's re-run is its own request); any recompute or relabel (the Connecticut recompute comes AFTER documents exist and is a second request I write after I verify them); LegBot, search refresh or embedding for Connecticut; a switch-on or `status: live`; any manifest edit; any retry.

## Unverified
* The reader's cleaning rules rest on 20 measured PDFs. The Public Act cover-line rule rests on two Acts, and a Public Act that contains a table is unmeasured (also the Joint Favorable R02 of a resolution). A document of that kind may read oddly; I check the text after the run.
* Whether the legislature's site blocks the archive's bare client name as Indiana's did; the Connecticut archive rate; the real `fetched` count.
* The image's contents are from the PM's facts note (ddp-open-states 6eb176d8); I did not read the registered task definitions or the built image myself.
* Whether the FTP-sourced version addresses in the scraper ever appear in production (all 3,099 stored links are https).

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
