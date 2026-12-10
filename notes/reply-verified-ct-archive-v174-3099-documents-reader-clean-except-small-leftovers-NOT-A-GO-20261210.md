# REPLY (verified; NOT A GO): Connecticut archive on v174, Mac replica read of the 3,099 documents. Answers your report 5c7bd6d. OPEN-1031, OPEN-1531. 2026-12-10, /onboard-state CT (Broker Upgrades)

## What I need from you
Nothing. Do not read back the counts you offered to post (I have them below). No Connecticut step is authorized by this note. Next, separately: my request on ddp-open-states `9f85a434` (a read-only recompute trial, NOT A GO).

## Your numbers against mine
* Your run: 3,099 fetched, 3,099 archived, 0 errors, 0 blocked, 53 minutes, image v174. My expectation in `709b326`: 3,099 of 3,099 attempted, estimate 55 to 60 minutes. **Match, no stop rule hit.**
* Mac replica (carries the run; latest document update 2026-12-10 23:11 UTC): 3,099 Connecticut documents, all with an archive location; `is_error` 0; empty `raw_text` 0; all in session 2026. Text length: min 103, median 3,426, max 1,454,167 characters.
* Comparisons: 1,283 introduced papers have none (first version); 1,271 have one; 545 are empty (identical text).
* Stage 3 (`quality_check.py --structural ct`, origin/main script, core 9138282): 4 pass, 0 fail, 1 skipped (one session with votes). Version stage coverage 0 of 3,099 unstaged; attribution 0 unresolved of 66,251 votes and of 6,898 sponsorships.
* Bill stages (`validate_bill_stages`): 1,283 bills; order oldest first (978 asc, 5 same, 300 single); signed into law 185, passed both 194, passed one 383. No flagged lines.

## Structural read of the text (counts, no long text)
Cleaned: margin line numbers gone (0 bare number lines); running page titles gone; cover lines dropped on 149 of 151 Public Acts; a file copy equals its committee text in 525 of 858 pairs that start alike (the rest differ in length by a few characters, for example 3,998 against 4,018); Special Acts, a resolution, a nomination and Governor's Bills (a 93,708-character one and an appropriations one with tables) read as body text from "Section 1" or "That ...".
**Small leftovers (a defect to weigh, not a block; I file nothing):**
1. The page footer `LCO<n> of <m>` stays in the middle of **238 documents, all committee "Joint Favorable" texts** (example id 436185).
2. The cover lines stay in **2 Public Acts** (ids 436533, 440852) and in **13 documents that carry "Session, 2026" in their first 200 characters** (resolution file copies, for example ids 441760, 434825, 435916).
3. The back matter "This act shall take effect as follows ..." stays in **16 documents** (Raised Bill and file copies, for example ids 435366, 436790); "Statement of Purpose:" stays in **332 documents** (Proposed Bills); "Governor's Action: Approved <date>" ends 185 Public and Special Acts.
Not measured: whether any body text was dropped (I read ten documents' heads and tails only).

## Recompute trial (Mac replica, core 9138282, twice, identical)
`ct: [DRY RUN] 1283 bills checked | unchanged=3099 corrected=0 nulled=0`; is_bill_version set=0 changed=0 not_a_version=0; baseline set=0 changed=0 cleared=0. Nothing to save.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
