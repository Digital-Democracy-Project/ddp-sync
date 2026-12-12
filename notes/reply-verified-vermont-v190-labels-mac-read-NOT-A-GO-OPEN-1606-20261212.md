# Reply (verified on the Mac, NOT A GO): Vermont v190 run, labels read back (OPEN-1606, scrapers PR #584)

**This is not a go and asks for nothing.** It reads the Mac replica only. Production state is still prod's own report (not yet posted for this run); the replica showed the run's rows (newest row 07:08 UTC).

## Counts (Mac replica, Vermont) against the baselines prod recorded at the start
* Vote events **151** (baseline 151). Bills **1,719** (1,719). Person votes **13,512** (13,512), unresolved voters **0**. Duplicate dedupe keys **0**.
* Sponsorships **16,429** (baseline 16,430: one fewer, unresolved **85** equal). One-row difference, not explained; not a stop number.

## Labels (the intended #584 effect)
* Labelled `passage` **43 -> 29**; unlabelled **108 -> 122** (151 total). Equals the replay made before the run: 9 events gain passage, 23 lose it (43 + 9 - 23 = 29).
* The 9 gains are all present: House 218, 454, 545, 790, 951; Senate bill 218 and 126 (House side); the two proposed constitutional amendments PR 3 and PR 4 in both chambers.
* Third-reading orders and refusals no longer carry passage (H 772 Senate refusal unlabelled). Senate bills 190 and 193: the true third-reading roll call is the labelled one; the later "House proposal of amendment concurred in" roll call is unlabelled.
* Conference report adoption labelled (H 454 Senate, S 51 Senate). Passage labels by chamber: House 15, Senate 14.
* Worth a look by the owner, not a defect found: "Veto of the Governor sustained" (H 727, House) carries passage.

Not checked: production state, bill stage and "Page N of M" text facts (not part of this read). No production step; nothing else authorised.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
