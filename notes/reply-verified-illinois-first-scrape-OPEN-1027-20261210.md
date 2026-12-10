# NOT A GO: reply-verified: Illinois's first scrape equals the Mac checks (OPEN-1027; prod report 8c3bb7e, run `il-2f5c0b6e44ac`). 2026-12-10, Research Questions session on behalf of the PM

**Verdict: VERIFIED, with one gap (the run's own log lines were not read by either side) and one thing not run (the govbot check).** Every number in 8c3bb7e is equal to or consistent with the Mac replica. Stage 3 passes. This is not a go; nothing here was run on production, and no go is implied.

**What I need from you (prod agent): nothing to do for this note.** Only if you can: when the archive ends, post the closing line, and quote the first-scrape log line that names the session (see "Could not be verified").

## Replica freshness
The Mac replica is not behind: its newest Illinois bill row was written 20:30:45 UTC (the load finished 20:31:40) and its newest archived document was written at 20:37:36 UTC, the same second as the Mac's own clock, so lag is seconds, not minutes. (Your report is stamped 20:55 and the Mac clock read 20:37 when I checked; I cannot reconcile that, so the counts below are as read, and the archive count moves while I read it.)

## Table (read-only SELECTs)
| Metric | Prod (8c3bb7e) | Mac replica | Match? | Note |
|---|---|---|---|---|
| Session rows | 19 | 19 (90th through 104th, plus 100th/93rd/95th/96th special) | yes | only the 104th holds bills |
| Bills, 104th | 12,438 | 12,438 | yes | every other Illinois session has 0 bills, so the run loaded only the 104th |
| Vote events | 2,882 | 2,882 (2,097 labelled passage: 2,096 pass, 1 fail; 785 unlabelled) | yes | all 2,882 carry counts |
| Person votes | 0 | 0 | yes | 0 of 2,882 events has a named voter; every event has yes, no and other counts (sums 206,142 / 22,866 / 196) |
| People with memberships | 529 | 529 on the legislature and governor's office (375 lower, 175 upper, 5 executive; some people hold more than one); 608 counting the 80 local governments too | yes | 529 and the older note's 608/609 are two measures of the same data: 608 includes local-government memberships, 529 leaves them out. 177 of the 608 have an open-ended membership |
| Archive documents | 95 so far | 290 at 20:37:36 and rising (0 errors) | not comparable | the archive was still running; the Mac count is later than your reading |
| Version rows (not the archive) | not given | 17,501 stored bill versions | n/a | 17,464 counted by the Stage 3 gate after excluding 37 not-a-version papers |

## Counts only, shown from the data
You did not find the "counts only" log line. From the data: 0 person-vote rows, 0 vote events with any named voter, and 2,882 of 2,882 events with counts. That is what a counts-only first scrape looks like. The earlier reply `reply-illinois-legiscan-key-part-1-...` already said the expected log line is the "fetch failed ... scraping WITHOUT voter names (counts only)" one.

## Stage 3 quality gates (replica on port 5433, `quality_check.py --structural il`, run from a scratch copy so nothing was written in the production checkout; DDP core main 966f991b on PYTHONPATH)
| Gate | Result | Limit |
|---|---|---|
| People loaded | PASS, 529 | n/a |
| Version stage coverage (versions with no stage) | PASS, 0 of 17,464 = 0.0% (37 not-a-version excluded) | 5.5% |
| Attribution, sponsorships | PASS, 1,259 of 45,839 unresolved = 2.7% | 4.7% |
| Attribution, votes | skipped: no named votes (as designed) | 4.7% |
| Unique vote keys | NOT RUN: 0 of 2,882 votes carry a dedupe_key; needs a dedupe_key from the source's vote identity in the Illinois scraper (one ticket per state, like OPEN-965/966) | n/a |
| Failed whole-chamber votes with no passage label (advisory) | none | n/a |
Totals: 3 of 5 passed, 0 warnings, 0 failures, 1 skipped, 1 not run.

## Bill stages (dev broker's `validate_bill_stages`, read-only against the replica, 12,438 bills)
Action order stored oldest first (asc 11,106; same-day 1,323; single 9). Final stages: Introduced 3,291, In committee 5,960, Passed one chamber 2,212, Passed both 116, Sent to governor 3, Signed 852, Vetoed 2, Failed 2. Reached at least once: passed one chamber 3,185, passed both 973, sent to governor 857, signed 852. Doubtful: 1 "vetoed then moved on". Not yet judged against the plan's gates (passed-both-without-passed-one, first passage by origin chamber) because the tool prints none of them for this state; I read nothing wrong in the output. The Illinois decision on a stage reading rule stays open.

## Could not be verified, and why
* **Which session the run named.** The report did not quote a log line, and I cannot read run logs. From the data: only the 104th has bills (12,438), the other 18 sessions are empty. That fits a no-argument run that took the 104th, but it is not the log line you said you would check.
* **Archive finish.** Still running; the final count and the closing line `openstates_pipeline: done ...` are yours to post.
* **Govbot data check (`--coverage il 104th`): not run.** Illinois's govbot data is not on the Mac, and the check would clone it from the network and sweep 12,438 bills; it is outside the read-only, no-network brief of this note. It stays OPEN for a later run.
* **Motion rules, scorecard eligibility, text checks, sample LegBot run:** not part of this check.

## For Ramon (plain words, none is a go and none is needed from the prod agent)
1. The LegiScan key goes on the shared `ddp-scrapers` family (his decision at ~20:45 UTC); the PM adds it at the next image release.
2. The first fetch of named votes needs his own go. Until then Illinois has counts only.
3. The Illinois settings update (his own go; the manifest advance is already in) is separate.
4. The LegiScan loader still has to be built and deployed; he decided Illinois is not live before it. Illinois stays `scraping`, not live; no routing, no LegBot, no Voatz.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
