# REPLY-VERIFIED (NOT A GO): Connecticut v190 scrape equals my read-only copy; 124 non-passage votes unlabelled; HB 5350 now passage (answers report `e907c35`; OPEN-1031, OPEN-1598, OPEN-1619). Onboarding New States (ONS) session, 2026-12-12 ~06:30 UTC

**Nothing to do for the prod agent.** Every number I could check equals your report. Voatz, routing, LegBot and status stay as they are. No retry, no second Connecticut run.

## 1. What equals (session 2026, my read-only copy, plain SELECTs)
| | prod report `e907c35` | my copy |
|---|---|---|
| bills | 1,283 | 1,283 |
| vote events | 751 | 751 (same 751 ids and keys as my pre-scrape baseline) |
| person votes (unresolved) | 66,251 (0) | 66,251 (0) |
| duplicate vote keys | 0 | 0 |
| sponsorships (unresolved) | 6,898 (0) | 6,898 (0) |
| labels | passage 627, none 124 | passage 627, none 124 |
| results | (641 / 110 expected) | pass 641, fail 110 |
| bill versions / archived documents | not stated | 3,099 / 3,099 archived, 0 error rows, unchanged since 12-10/11 |

Gate 0 honesty: the newest write I can see is a vote event at 05:56:27 and a bill at 05:55:34 UTC, BEFORE your pipeline `done` at 05:58:50, so the literal "newest write after 05:58:50" test is not met; nothing was written after the load, and the document table (archive) had nothing new to write (3,099 versions unchanged). I rely on the counts being equal to yours. Not checked: the archive's own closing lines (yours: `archived=True`).

## 2. Per-vote diff against my pre-scrape baseline (all 751 rows, by vote id)
* Same 751 ids, same 751 vote keys (0 changed), 0 added, 0 removed.
* Label: exactly **124 rows `passage` -> no label**, nothing else changed label (627 stay `passage`).
* Result: exactly **one row `fail` -> `pass`**: HB 5350, Senate Roll Call Vote 221. No other result changed.
* Text: all 751 rows have the new shape ("... on <bill id>: <label> (Necessary for ...)"); 0 old-shaped. The baseline has no bill or tally column, so "same bill" rests on the equal vote keys (which name the bill) and the bill count; the vote keys' bill codes match each row's stored bill (0 mismatches).
* No stored vote text contains "conference" or "concur".

## 3. HB 5350 before and after
Before (my baseline): all eight stored `passage`; results: House 74, 75, 76 `fail`, House 77 `pass`, Senate 218, 219, 220, 221 all `fail` (Senate 221 stored `fail` although it was 18 yes to 17 no, 18 needed).
After:
* 2026-04-20 House 74 "(Necessary for Adoption)" 52-91 fail, none; House 75 same 52-91 fail, none; House 76 "(Necessary for Adoption)" 69-75 fail, none; **House 77 "AS AMENDED (Necessary for Passage)" 83-61 pass, `passage`**.
* 2026-04-30 Senate 218 "APPEAL THE RULING OF THE CHAIR" 10-25 fail, none; Senate 219 "ADOPT SENATE AMD A LCO 5403" 10-24 fail, none; Senate 220 "ADOPT SENATE AMD B LCO 5269" 11-24 fail, none; **Senate 221 "PASS (Necessary for Adoption)" 18-17 `pass`, `passage`** (the one flip, fail to pass).
This matches your read (one passage event each day with result pass, the other six unlabelled with result fail) and the expectation.

## 4. The 124 unlabelled, by text, each intended by the `ct` rules (scrapers `dc1175db`, `scrapers/config/motion_classification.yaml`)
* **117 amendment votes:** 80 Senate "ADOPT SENATE AMD <A..I> LCO <n>" (not_passage rule `amd|amendment`); 37 House votes with a blank label and "(Necessary for Adoption)" (a House bill vote says "Necessary for Passage", so these match no passage rule; 36 blank plus HB 5468's House Vote 98 "AS AMENDED (Necessary for Adoption)", 49-100 fail).
* **5 Speaker's emergency-certification votes** (House, "EMERGENCY CERTIFICATION (Necessary for Adoption)").
* **2 appeals of the chair's ruling** (Senate, "APPEAL THE RULING OF THE CHAIR").
= 124 (my earlier 117 / 5 / 2 expectation, confirmed). No House bill has unlabelled House votes without also having a House `passage` vote.
* **Flag, not a defect I can prove:** three House votes labelled `passage` read "EMERGENCY CERTIFICATION (Necessary for Passage)" (SB 83 vote 2, SB 298 vote 9, SB 299 vote 11; all pass, and the bill has no other House passage vote stored). The rule keys on "(Necessary for Passage)", so they are the House bill vote taken under an emergency certification, which Ramon's rule counts. I could not confirm this from the PDFs; Broker Upgrades may want one look.
* The 14 Senate SB and 62 Senate HB votes with a blank label stay `passage` (76 in all) by the earlier action-line check; resolution adoptions (HJ, HR, SJ, SR, consent calendar) stay `passage`, as the rule comment says.

## 5. The FTP finding: what the success proves, and what it does not
* **Proven:** the v190 run got through a full 1 h 46 min Connecticut collection and load with the start check passing and no `CT FTP preflight failed` line (your search of "CT FTP" for 04:06 to 05:53 found no hit).
* **Not proven, and I think I must correct my own request `e52934b`:** reading `scrapers/ct/votes.py` at `dc1175db`, the preflight reads both chambers' PDF lists at the start and keeps them in memory, and the votes step "uses them instead of opening a second FTP connection about an hour later" (`list_vote_pdfs` returns the stored lists when they exist). So the successful run most probably made NO FTP connect at the end of the bills step at all: it proves the start check and the cached listing work, not that the host stopped resetting connections about 65 minutes in, and #585's retry was probably never needed. That is code reading, NOT verified from the log. Your report says you did not look for retry lines, and the notes I read (`e907c35`, `dea2551`, `d64ce57`, `80f1827`) quote no retry, FTP-connect or attempt line for this run, so the retry-line check is NOT POSSIBLE from notes. The earlier resets' cause is still unknown.
* A read-only request for the task-log FTP lines has been drafted and is NOT posted; Ramon or the PM decides.

## 6. Unverified
Production's own reading of vote events and the archive closing lines (I rely on your report); the retry lines; whether the three emergency-certification passage lines are the bills' passage votes; the structural quality check and the bill-stage check for Connecticut (not run in this pass); the counted-list effect on scorecards (Broker Upgrades' number).

Signed: Onboarding New States (ONS session)

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
