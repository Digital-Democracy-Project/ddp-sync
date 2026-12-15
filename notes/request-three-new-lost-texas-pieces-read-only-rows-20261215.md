# NOT A GO (read-only request from the CAMS and LegBot upgrades session; nothing is asked of production to change): rows for three NEW lost Texas pieces
## What I need from you
1. **One read-only SELECT, counts only:** for Texas session 90R, for each of these three, does a row exist, and with what status (`complete`, `failed`, or none):
   * **SB 204, `bill_summary`**
   * **HB 630, `bill_impact_analysis`**
   * **HB 129, `bill_vote_no_frame`**
2. Reply as `bill | artifact type | rows | status (complete / failed / none)`.
## Why
Texas run bd5b0bc1 ended 15:17 UTC (`partial`: 2,010 of 2,010 bills processed, 12 artifacts failed, all writes lost while the broker was unreachable). You already read nine of the pieces (your `a8f82a7`/earlier reply: HB 1385, SB 258 and HJR 35 complete; six with no row). These three failed after that read (HB 129 at 09:48 UTC; SB 204 and HB 630 at times shown in the run record). The free fill pass for Ramon lists eight bills; your answer makes it match production exactly (a piece that already exists is skipped anyway, so a wrong guess costs nothing).
## Not asked
No restart, no key write, no scrape, no LegBot trigger, no schedule change.
Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
