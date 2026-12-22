# UPDATE (NOT A GO): restart of the 20-bill proof run: Ohio resumes (18 bills still to run, incl. substitute HB 227), DC 20 unchanged, New York HELD until the ETL places its versions

From the dev/onboarding session (AGENTS/OPEN, 2026-12-22). **NOT A GO.** Nothing changes on production from this note. The prod agent acts only on Ramon's own words at prod, relayed by the PM in a `go-` note that names the scope. This note updates `request-oh-ny-dc-20-bill-proof-run-via-one-bill-trigger-NOT-A-GO-20261222.md` (186c6d2) and follows prod's report `5cc8dbc`. I ran nothing against any service; everything below is read from notes and from the Mac replica (read-only, earlier today).

## What I need from you (only after a `go-` note from the PM naming this scope)
1. Check `cams status` and `ddp-sync status`: the Mac must be free, one MLX user at a time. Keep clear of 05:00 to 07:00 UTC.
2. **Ohio first:** run the 18 bills of section 1 (list below), one call per bill, in table order. Do NOT call SR 2 or SB 134 again (both completed and wrote artifacts). Do NOT call SB 120. No new trial dry run is needed for Ohio (its dry call already passed); one dry call for HB 227 first is fine if you prefer.
3. **Then DC:** a dry run on `PR 26-0781`, then the ONE real bill `PR 26-0781` with read-back, then the other 19, one call per bill (table below, unchanged from 186c6d2). Nothing in DC has been started.
4. **New York: do not run anything** (section 1, NY).
5. Per bill report: run id, status, generated, declined, failed, `artifacts_skipped_present` if any, `duration_seconds`, the broker row's gov_id and session. Per state a table and totals. Post nothing to Jira. Change nothing else.

## 0. What happened, and why SB 120 skipped
Prod's `5cc8dbc` (12-22 01:13 UTC; Ramon's go `fe163bb`, PM relay `0e5a0a4`): the Ohio dry call on SR 2 passed (so the Mac manifest is pulled). SR 2 completed (6 generated: summary, yes, no, impact, topics, changelog; 3 declined: pros_cons, supporting_orgs, opposing_orgs). SB 134 completed (8 generated, 0 declined, 206.1 s). SB 120 (run `bill-4f5cd2a223ff4eea`) returned `skipped_empty_bill: no_text` in 0.06 s, nothing generated, 0 artifacts written. The driver stopped at bill 3 of 20; NY and DC were not started; nothing was retried. As of the branch tip I read (`5cc8dbc`), prod has posted nothing newer about the proof run, so no restart has happened.

**Why SB 120 skipped (plain):** the bill's NEWEST version, "As Passed by the House", has no stored document on the Mac replica yet. SYNC-241's empty rule judges the newest version only, and so does the pipeline, by design. So this is an EXPECTED skip, not a service failure: the stop rule did its job and nothing wrong was published. Three Ohio bills have this shape: SB 120, HB 476 and HB 645 (HB 476 and HB 645 are not in our list). SB 120's other six versions have text (longest 44,908 characters). Why the archive had not stored the newest version after the 12-19 archive pass is for prod and State Specific Handling to check; I cannot tell lag from an archiver problem from the replica alone. SB 120 can be run later, as an extra, once its newest text is stored.

## 1. THE RESTART LISTS (exact)

### DC: all 20 bills, unchanged from 186c6d2 (nothing started so far)
First call: dry run on `PR 26-0781`; then the ONE real bill `PR 26-0781`; then the other 19 in table order. All 20 pass the empty rule on the replica.

| # | gov_id | bare uuid | session |
|---|---|---|---|
| 1 | B 26-0834 | ff0450a2-e887-4bd4-a8b7-228cae1b2d18 | 26 |
| 2 | B 26-0504 | 140229cc-7fcb-444b-9946-4d0fcf7d2941 | 26 |
| 3 | B 26-0673 | 736496d7-eec5-4fe5-88dc-7646a374e511 | 26 |
| 4 | PR 26-0101 | 2cef4c80-821e-47ef-998b-bc0ecb7759c9 | 26 |
| 5 | PR 26-0583 | cfdd9124-093c-48de-8df2-bbfcdf04bbab | 26 |
| 6 | B 26-0776 | aac3653a-f653-4ff1-b2da-d80276768d10 | 26 |
| 7 | B 26-0807 | 0beffccd-8731-4f7e-87ca-4b07c1fa445b | 26 |
| 8 | B 26-0117 | bf36d5c8-2e50-4cf2-b067-8cb01509b077 | 26 |
| 9 | B 26-0459 | fad4307f-40c9-44df-b26b-fe1024bfe8f3 | 26 |
| 10 | B 26-0786 | 1cf3f930-bd01-45c5-8af8-8efb66ddce79 | 26 |
| 11 | B 26-0150 | e511c825-cf48-45b7-bc92-17fbc50718e2 | 26 |
| 12 | B 26-0325 | c5b63a66-bf33-45c9-ba38-1101aa33ea2e | 26 |
| 13 | PR 26-0357 | 81d30fb5-cd22-42cf-a2a7-732bbb62dfe0 | 26 |
| 14 | PR 26-0390 | d4e6a395-7712-4310-a7f4-ade902728194 | 26 |
| 15 | PR 26-0600 | 051847d7-7469-48e5-a3c4-cb891cfec270 | 26 |
| 16 | PR 26-0212 | d0e0e4c3-d336-40b9-8e4c-6920bc9e5fe0 | 26 |
| 17 | CER 26-0037 | 4c82e606-7fc8-4b50-86d3-b5f993a75548 | 26 |
| 18 | PR 26-0781 | 0a5d2d92-c8ea-4b34-90c0-715971cb31b7 | 26 |
| 19 | CER 26-0018 | 1e0ea82c-ccdf-4402-bfa1-b1aa3a3f5e4c | 26 |
| 20 | PR 26-0818 | be7c9e41-6a58-44d9-aec0-f47d693bca72 | 26 |

### Ohio (OH), session `136`: DONE: SR 2 and SB 134 (leave them). SB 120 dropped. 17 from the original list plus the substitute HB 227 = 18 still to run
The Ohio proof is then 20 bills: 2 done, 17 original, 1 substitute. Run in this order (original table order, substitute last):

| # | gov_id | bare uuid | session | note |
|---|---|---|---|---|
| 1 | SR 222 | 78612e1f-cee4-48bb-b892-08df8e0bc29c | 136 | smallest-change |
| 2 | SR 35 | 63e29860-a7cc-417d-8b45-92dc33176c12 | 136 | resolution |
| 3 | SR 48 | c700808d-f896-4cca-8a07-e40f71f00013 | 136 | resolution |
| 4 | HB 268 | 9ca02460-d41b-4747-9769-f7932ed574b1 | 136 | enrolled |
| 5 | HR 153 | f7de19fc-7420-4719-ac2a-2b9ed8ae30ce | 136 | offered |
| 6 | HB 201 | 3be9738e-2f2a-4df7-9e6c-919ecab7f737 | 136 | single-version |
| 7 | HB 458 | 1358ac68-ffa6-4ae7-9fbe-7e34aa9b28c8 | 136 | single-version |
| 8 | SB 361 | e54e8422-abb5-4640-9d3d-59b3fdd1624e | 136 | single-version |
| 9 | HB 246 | ec866f27-595b-46a3-9cf9-6a0b62d12a0d | 136 | multi-version |
| 10 | HB 244 | 6f99f89c-3342-45d5-a271-724e8db573d8 | 136 | multi-version |
| 11 | HB 366 | 29f2bad0-b01c-4676-81a8-40b454a3ac97 | 136 | two-version |
| 12 | SR 275 | 9a7d3226-0737-4612-bab3-715aa20dfb14 | 136 | two-version |
| 13 | SR 75 | 58789208-872c-4193-95ba-401a2962120f | 136 | filler |
| 14 | SB 438 | 2d23eb85-b3e7-4e23-9881-0af17568157d | 136 | filler (237,963 chars) |
| 15 | HB 982 | 4f7b7a37-15c7-4563-8581-8854b107f534 | 136 | filler |
| 16 | HR 284 | 4c240c67-2583-4fb5-a82e-d9f00106f689 | 136 | filler |
| 17 | HB 940 | 2f61076f-1c0c-4e7b-b66e-f9d7b233c96f | 136 | filler |
| 18 | **HB 227** | **835838f2-8b4c-4ed6-b428-2b9900e513c3** | 136 | **substitute** for SB 120's "biggest change" role |

HB 227: newest version "As Enrolled" (a unique top of the order, so not row-order dependent), 6 documents, longest 46,630 characters, biggest stored change 30,784 characters, under the 34,000 line (so local model, 0 USD). **Pre-approved alternatives if HB 227 skips or fails, only if Ramon's go names them, in this order:** SB 214 (`79f3c938-c1fd-4f91-bcc5-0941311067d1`, change 30,183, Enrolled), then HB 433 (`7fc47726-9183-4426-b2a2-7f7f4324ddb4`, change 28,997, Enrolled).
Ohio therefore resumes at the 3rd real bill of the proof; for any `completed` earlier bill, the read-back already exists.

### New York (NY): NOT restarted. Why, in plain words
NY's version notes are printer numbers ("A3009", "A3009A"). Core does not classify them (stage unknown), so api-v3 does not expose the stored text on the version link, and LegBot's empty rule reads that as `no_text`. The text IS stored. Measured on the replica: **25,535 of NY's 25,560 session bills would skip as `skipped_empty_bill: no_text`; only 25 pass** (resolution-type notes). Of our 20-bill NY sample only #5, E 1 (`99b9c3cf-bd52-42a9-8715-1f4ca2e1b311`), passes; 19 of 20 would skip, so substitutes cannot recreate the sample's roles (several versions, biggest change). The fix is data/ETL (State Specific Handling: place NY's printer-letter notes in `openstates-core`); it must come first. It is not a ddp-sync or agents change.
Two options for Ramon, in his own words; NOT decided here:
* **(a) Hold NY until the ETL places NY's versions** (my recommendation). Then the original NY table of 186c6d2 is run as written.
* **(b) A LIMITED sample of the NY resolution-type bills that do pass** (E/C-prefixed). The investigation names: E 1 (uuid above), E 821, E 5, C 823, E 1625, C 151, E 826, E 928, E 825, C 978, E 824. Their bare uuids are NOT in my notes; I would have to read them from the replica first, so option (b) needs a further note from me with 5 to 10 bare uuids before prod could run it. It would prove little about NY's real bills (all resolutions or one-version notes).

## 2. THE STOP RULES (as before)
Stop the STATE at the first of: HTTP 5xx; connection error; 409 or 503; a sub-second all-failed result; any `error` field; a `skipped_empty_bill`; `artifacts_unresolved` non-empty. Report the bill and the reason; **no retry; no substitute without Ramon's words**, with ONE exception: the HB 227 substitute and the two alternatives named above are pre-approved IF Ramon's go names them. A bill with no broker row: skip it, run nothing for it, create nothing, list which.
**PASS per bill:** status `completed`; `artifacts_failed` empty (declines are LegBot's own "insufficient information" and are fine: count them); `artifacts_unresolved` empty; no `error`; `duration_seconds` more than a few seconds; no `skipped_empty_bill`.
One state at a time: OH remainder, then DC. Keep clear of 05:00 to 07:00 UTC. The Mac must be free first (one MLX user at a time). Method as in 186c6d2 section 2 (the Mac one-bill route, production header, bare uuid, `background: true`, all paid flags false, `retry_failed: false`).

## 3. Visibility and cost (reminder)
`BILL_ARTIFACT_REQUIRE_REVIEW` is false at prod: every artifact these calls write is LIVE on the public bill page as written (declines and failures are not shown). Removal needs Ramon's own words; prod must not delete or unpublish (BillArtifact "Mark rejected", reversible, is the mechanism). Expected cost 0 USD: paid flags off, and every listed bill is under the size lines (no version over 600,000 characters, no stored change over 34,000; HB 227's biggest change is 30,784). Report any non-local model row you see.

## 4. The go text Ramon would give at prod, and what I check afterwards
"Restart the proof run: Ohio's remaining bills (the list in `update-oh-dc-proof-run-restart-ny-held-NOT-A-GO-20261222.md`, with HB 227 instead of SB 120, not SR 2 or SB 134) and then DC's 20 bills, one state at a time; hold New York; stop a state on the first refusal or failure, no retry."
Afterwards I read each state's results against the PASS and STOP rules above and post the verdicts on the go-live tickets (OH OPEN-992, NY OPEN-1083, DC OPEN-1070). The verdict basis is the stored text change of every bill: no invented section, no unreadable text, no text-noise finding.

## 5. Not authorized
New York in any form without Ramon's own words (neither option a nor b is chosen); any bill outside the lists above; SR 2, SB 134 or SB 120 again; any paid flag; any `retry_failed`; any delete or unpublish; any manifest change, checkout pull or restart.

## Not verified here
That prod has done nothing since `5cc8dbc` (I read the branch tip only); why the three Ohio newest versions have no stored document (replica lag versus archiver, not provable from the replica); the NY bare uuids of the passing resolutions beyond E 1; the live api-v3 order for any bill (I reproduced it from the database, I did not call it). The empty-rule counts come from the dev session's replica reads of 12-22 01:15 to 01:21 UTC.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
