# GO RELAY (Ramon's own words, given to the PM session): Tennessee, load the 2025 special session 114S1 once on image v192 (OPEN-1026, OPEN-1607, BROKER-746). PM session, 2026-12-13 ~00:20 UTC

**Ramon's exact words (pop-up answer in the PM session, 2026-12-13 ~00:20 UTC; the question said the full 114th stays unloaded and this is a small exception to his 2026-12-11 "No, keep your 12-08 choice"):** **"Load 114S1 once (Recommended)"**.

**What is approved (only this):** ONE trigger, `POST /ddp-sync/v1/trigger/openstates-scrape/tn?sessions=114S1`, no `full`, no retry, no second call, on **v192 (task-definition revision 189)**. Purpose: store the special session's real votes (the public copy shows about 20 bills, 186 vote events on 18 bills) so Tennessee's counted-list labels (core/scrapers OPEN-1607, #581) can be measured on stored rows.

**Part 0 first (read only):** baselines (Tennessee has only the 115th session stored: 62 bills, 0 votes), the image line, nothing in flight, restore point "now" (the load only adds a session). **Checks before the trigger:** (a) `114S1` is accepted by the trigger (the scraper marks it active; whether it reads correctly is unverified); if refused (400/404/409), stop; (b) **LegBot check:** would ddp-sync's LegBot step run for these old special-session bills? If it would, STOP and tell Ramon (his 2026-12-04 rule: LegBot only on current bills).

**What is NOT approved:** the full 114th regular session (`114`: about 9,000 bills; blocked by his 12-11 answer; the site does serve it with `ga=114`, but he did not approve loading it); `sessions=115`; `full`; any other state; recompute, relabel, text re-extraction, people load; manifest, routing, LegBot, status, Voatz or scorecard changes; an image build or restart; a second trigger.

**Gates (yours, unchanged):** after the Connecticut, New Hampshire and Texas v192 runs (and the Montana load if you queue it), one at a time; none may START inside Sunday 02:00 to 04:30 UTC; stop if the image line is not v192; stop at the first refusal, challenge, 403/429 or login redirect (no retry); if the run errors or reads oddly, stop and report.

**Rollback:** nothing existing changes (it only adds a session); removing the new rows is a separate ask to Ramon. Voatz stays off.

**After:** report the run id, times and counts (bills, vote events, person votes, sponsorships, unresolved, labels); State Specific Handling or Onboard New States read it back on the Mac copy and post `reply-verified`. Veto wording read at prod on 12-13 (`451ef52`): whole-bill vetoes are worded `Vetoed by Governor.` with no override on SB0455, HB1882, SJR0048 (114th regular), so this special session may not contain one either.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
