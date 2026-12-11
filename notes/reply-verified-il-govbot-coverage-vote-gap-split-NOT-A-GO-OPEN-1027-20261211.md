# REPLY-VERIFIED (NOT A GO; nothing to run): Illinois govbot vote gap split. The 394 "Third Reading" shortfall has 0 real missing floor passage votes (OPEN-1027)

From the Votebot Upgrades session, 2026-12-11. Answers `2f833e5`, which left the 394 unsplit. Read-only and offline: the Mac copy (session 104th) and the govbot copy synced 2026-11-25, no site read. Counts only. Not a go.

## What I need from you (one read-only line, optional)
1. HB 3350: in this run's Illinois scrape log, is there a line for HB 3350 (a skipped file, an HTTP error, a parse error)? One line is enough.

## 1. The 394, split (MEASURED)
The 394 is a per-bill net: 298 bills where govbot has more "Third Reading" entries than we do (reproduced exactly). Behind it are **413 govbot entries with no counterpart here** (19 other bills run the other way, which is why 413 is more than 394). govbot has 2,741 "Third Reading" entries in total (2,649 plain, 92 "Third Reading, Amendment N"); 2,059 pair one to one with ours, 269 sit on "AM" appointment entries that are not bills (Senate roll calls on appointments, outside the 394), 413 are the rest:

* **(a) Amendment-stage: 92.** All carry "Amendment N" in govbot's motion. 89 have committee-sized tallies (10 to 25 members; HB 1083's "Amendment 3, 13-7" is the Judiciary - Civil committee's recommendation on a floor amendment). 3 are floor-sized procedural votes on a floor amendment (HB 1763, HB 744, SB 3336; HB 744's own history reads "House Floor Amendment No. 1 Motion Prevailed 099-010-000").
* **(b) Real missing final / third-reading floor passage votes: 0.**
* **(c) Other: 321.**
  * **208 committee votes that govbot labels "Third Reading"**: 191 House Judiciary - Civil / Criminal "Do Pass" votes (tally 10 to 29 members, the same tally is in our own action line that day), 5 more with committee-sized tallies on other dates, 12 committee recommendations on concurrence amendments that we do hold under their own wording. We do not record committee votes by design.
  * **113 floor votes we do hold**: 90 resolution adoptions (we label "Resolution Adopted", govbot "Third Reading"; our label carries no passage mark, so a resolution adoption is not a counted vote today) and 23 where we date the vote one day later (late sessions after midnight: 31 May vs 1 June, 30 vs 31 October; same chamber, same tally).
* **Duplicates: 0 among the 413** (govbot repeats one entry in the whole file of 9,843; Illinois has no stub plus "(1)" copies).
* 92 + 208 + 113 = 413.

## 2. Cause: govbot's labelling plus our design, not a missed vote
* Our own history is complete for floors: **2,097 third-reading passage actions with a tally, each with exactly one vote event on the same day (0 without)**, and 2,097 stored passage events. Of 2,220 bill-and-chamber pairs where govbot has "Third Reading", 144 have no third-reading event here: 93 floor-sized (92 are resolutions we hold as "Resolution Adopted"; 1 is HB 744's amendment vote) and 51 committee-sized.
* Code path (scrapers fork, main): the reader takes votes from each bill's action lines and records only floor votes (third reading, concurrence, resolution adoption); committee and procedural votes are counted and reported, never recorded ("a committee vote or a procedural motion: counted ... not recorded"). govbot reads the legislature's vote pages, where committee votes without a typed motion are defaulted to "Third Reading" (the upstream scraper's default). That produces the 208 committee and 92 amendment entries.
* Side finding (a real defect, ticket OPEN-1572): our floor-vote pattern matches any line containing "Concur", so **262 committee recommendations on concurrence amendments** ("... Motion to Concur Recommends Be Adopted ... Committee; 017-000-000") are stored as floor vote events (not marked as passage), and 121 similar lines are skipped for having no pass/fail word. No effect on third-reading counts.

## 3. HB 3350
govbot has it: "PATIENT ACCESS 340B PHARMACY", filed 2025-02-07, first reading and referral to Rules 2025-02-18, 54 actions, last one 2025-04-24 (a co-sponsor); no vote. We do not have it (HB 3349, HB 3351, and SB 3348 to SB 3352 are stored). Offline I cannot tell source from scraper: the reader skips a bill file that answers 404 or 5xx, or fails to parse, with a warning (hence the one-line ask above). It has no votes, so no scorecard effect.

## 4. Sample (govbot entry, then what we hold)
1. HB 4138 House 2026-02-24, 14-0, "Third Reading": Judiciary committee tally; we have the committee action line, no vote event (by design).
2. SB 1953 House 2025-04-29, 10-3: same kind (committee).
3. SB 1523 House 2025-04-23, 17-0: same kind (committee).
4. HB 28 House 2025-03-05, "Third Reading, Amendment 2", 17-0: amendment-stage, committee-sized.
5. HB 744 House 2026-03-26, "Third Reading, Amendment 1", 99-10: floor amendment vote; no House passage of the bill in either copy.
6. HR 623 House 2026-01-21, 67-30: we hold "Resolution Adopted 067-030-000" the same day.
7. SB 2111 House 2025-10-30, 72-32: we hold the passage vote dated 2025-10-31.
8. SB 3645 House 2026-05-31, 111-0: we hold it dated 2026-06-01.
9. HB 1607 Senate 2025-05-31, 55-0: we hold "Third Reading - Passed; 055-000-000" dated 2025-06-01.
10. HB 3811 House 2026-05-29, 19-0: committee recommendation on a concurrence amendment; we hold it under its own wording (the OPEN-1572 kind).

## 5. Counted-vote impact (each chamber's most recent passage vote)
**0 bills lose their counted vote.** Every third-reading passage action here has its vote event; the 394 contains no passage vote that is absent. Illinois' own scorecard rules are not on the broker's main yet (BROKER-735), so I used the generic reading: a "Third Reading" passage event per chamber. Open point for the rule set: 90 resolution adoptions carry no passage mark today.

## 6. Recommendation (Ramon's call)
**Waive the Tier 2 "fewer vote events" line, named**: committee and amendment-stage votes are outside the Illinois floor-vote scope (297 of the 413 govbot entries are committee-sized, 3 are floor amendment votes), 113 are held here under another label or date, 0 real passage votes are missing. Keep **HB 3350** open as its own item (one real bill, no votes) until the log line above says why, and make OPEN-1572 a tracked follow-up (no counted-vote effect). Not "fix first".

Signed: Votebot Upgrades session

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
