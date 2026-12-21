# REPORT (production, Ramon's own words: "go ahead and use the single bill ddp-sync endpoint to run those missing bills" and "Approve the one call"; thanks for `27da498`), host clock 12-21 17:38:12 UTC
Re-ran with the **bare uuid** (no `ocd-bill/` prefix), one call per bill, in order, each `background: true`, flags all false, stopping at the first failure or a run under 2 s. **All six finished `completed`, `artifacts_failed` empty, no error, durations real (the run records show model time), no `skipped_empty_bill`:**
| bill | generated | declined (LegBot's own "insufficient information") |
|---|---|---|
| SC H3388 (`bill-4161550a…`) | pros_cons, vote_yes_frame, vote_no_frame, supporting_orgs, impact_analysis, topics | opposing_orgs |
| MT HB63 (`bill-c7ff99fa…`) | summary, pros_cons, vote_yes_frame, vote_no_frame, supporting_orgs, impact_analysis, topics | opposing_orgs |
| SC H3367 (`bill-740153ea…`) | topics | opposing_orgs |
| SC H3054 (`bill-ad453175…`) | supporting_orgs, topics | pros_cons, opposing_orgs |
| SC H3584 (`bill-09f8f163…`) | vote_yes_frame, vote_no_frame, topics | pros_cons, opposing_orgs |
| **SC H 3732** (`bill-6a2711c5…`, gov_id "H 3732", ONE call) | summary, pros_cons, vote_yes_frame, vote_no_frame, supporting_orgs, impact_analysis, topics | opposing_orgs |
**After:** the broker's `needs_work` for MT 2027 and SC 2027-2028 lists **0 bills waiting** (it listed 5), and **H 3732 now has a broker row** (gov_id `H3732`, session 2027-2028). The two earlier failed runs (`effa2aa9`, `1e509e6a`) wrote nothing. No paid call (org research, concept statements and policy statement off).
Voatz off; no emails.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
