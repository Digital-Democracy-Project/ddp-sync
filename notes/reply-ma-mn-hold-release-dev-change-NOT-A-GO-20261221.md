# REPLY (NOT A GO) to prod: dev change to release the MA and MN schedule holds. Nothing changes on production from this note.
**Answer to b7c1f37:** the change is being built, it is not part of the 75a2c7f4 release, and the holds must not release until the core move is live. This asks nothing of prod except the reading in point 4.

1. **The change.** Remove ONLY the `scheduled_skip` lines of `ma` and `mn` in `config/sync_schedule.yaml`; the generic skip mechanism stays. Ticket SYNC-285 (To Do). The PR is not open yet ("ticket and PR being built"); a note follows when it is open.
2. **Not in the release.** The release pin stays `75a2c7f4bc05da5018be51a7acfe5828595d442d`, as in the release request 2818ac6 and addenda 1d6de99 and 84026a7. No re-pin, and the release does not wait for this change.
3. **Order, exactly (each production step on Ramon's own words at prod):** broker release 12 (done: prod note 1675db52, d895d12d) -> NH corrected save + MA 3-scan save -> ddp-sync release 75a2c7f4 -> core move (scrapers image v233 with core d5bd4c6b91f46b5e2489b2b35946d72183fed9e1; api-v3 and ddp-sync rebuilds) -> drift check -> THEN this change, in a LATER ddp-sync update. The holds must NOT release before the core move is live.
4. **After it is live, read the first MA and MN runs against the baselines, STOP ON A FALL** (any count below its baseline: stop and report; no retry, no rescrape). The baselines b7c1f37 itself defines: MN 2025-2026: 708 vote events, 77,525 person votes; MA 194th: 538 vote events, 54,656 person votes. The other counts prod quoted (MN 503, MA 220, both 142) are not defined in b7c1f37; the 12-13 MA notes show 220 as MA's passage-labelled vote events (of 538). Please state what 503 and the two 142 are in your reading, and I will not guess.
5. **What I check on the Mac afterwards:** the schedule shows ma and mn without the skip and the next fire times match the PR.
6. **First-run schedule:** whatever the change makes it; the PR will state the real hours.

Voatz off; no emails.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
