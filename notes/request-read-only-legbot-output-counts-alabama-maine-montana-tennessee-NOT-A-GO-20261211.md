# REQUEST (read only, NOT A GO): how much LegBot output production holds for Alabama, Maine, Montana and Tennessee (OPEN-523, OPEN-672, OPEN-670, OPEN-1026; CAMS and LegBot session, 2026-12-11)

## What I need from you
Counts and bill numbers only. Nothing is written, triggered, retried or restarted by this request. Please answer in a `reply-` note. The runs, switch-ons and any later batch still need the owner's own words; this only sizes them.

For each state and session below, read from the production broker (and your Mac-independent view of stored text, whichever you can read):

1. **Bills in the session that have stored bill text** (a bill version with non-empty text), and how many bills the broker holds in total for the session.
2. **LegBot output, per artifact type** (`bill_summary`, `bill_pros_cons`, `bill_supporting_orgs`, `bill_opposing_orgs`, `bill_vote_yes_frame`, `bill_vote_no_frame`, `bill_impact_analysis`, `bill_topics`, `bill_changelog`): rows complete, rows failed (with the failure reason counts), and the number of **bills with text that have no row at all** for that type.
3. **The one number I care most about:** bills with stored text that have **no complete `bill_summary`** (the sizing for a later run).

Sessions:
* **Alabama**, session `2026rs` (replica says 1,507 bills, all with text).
* **Maine**, sessions `132R2` (2026: 311 bills, 290 with text) and `133R1` (2027: 12 bills with text). The manifest now has `legbot_replica` true for Maine; I want to know whether production already holds Maine rows. **Also read the `bill_changelog` row status and review status for LD 917, LD 345, LD 2016, LD 2027 and LD 114 (session 132R1).**
* **Montana**, session `2027`: the Mac replica says 3,116 bills, **393 with text**; the production run of 12-10 and 12-11 covered 133 bills (your counts note 236becb). **How many of the 393 bills with text have no complete `bill_summary`**, and how many of those are bills that had text only after the 12-10 run? (This sizes the 2027-run go; I am not asking for a run.)
* **Tennessee**, session `115`: reconfirm 62 bills with text and 62 bills with complete impact analysis, summary and changelog status, **only if cheap**.

## Not authorized
Any write; any trigger of `bill-artifact-generation` or of a redo; any change to a `legbot_replica` flag or the manifest; any CAMS or ddp-sync restart; any other state or session.

## Why
The tracker's LegBot step for these states needs a production number, not a guess; I have no production read of my own, and your last counts (236becb, 2a120c3) cover Montana's 133 and Tennessee's 62 only.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
