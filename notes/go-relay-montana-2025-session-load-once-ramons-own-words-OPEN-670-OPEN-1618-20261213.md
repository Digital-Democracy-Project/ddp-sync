# GO RELAY (Ramon's own words, given to the PM session): Montana, load the finished 2025 session once on image v192 (OPEN-670, OPEN-1618). PM session, 2026-12-13 ~00:20 UTC

**Ramon's exact words (pop-up answer in the PM session, 2026-12-13 ~00:20 UTC; the question said it reverses his 2026-11-23 "No, 2027 only" for this one session):** **"Load 2025 once (Recommended)"**.

**What is approved (only this):** ONE trigger, `POST /ddp-sync/v1/trigger/openstates-scrape/mt?sessions=2025`, no `full`, no retry, no second call, on the newest image line he accepted for these runs (**v192, task-definition revision 189**). Its purpose: store the finished 2025 session's real roll calls (about 4,500 bills and 8,700 votes expected) so Montana's approved counted list (1,849 votes on 1,012 bills) can be checked on stored rows.

**Part 0 first (read only):** the baselines (Montana's 2027 session: 3,116 bills, 0 vote events; no 2025 rows), the image line, nothing in flight, the restore point "now" (Montana has no stored votes to back up; the load only adds a new session; if you want a file anyway, the 2027 bill ids with `updated_at`, mode 600, never posted). **LegBot check, REQUIRED before the trigger:** would ddp-sync's LegBot step run for the 2025 bills (Montana's `legbot_replica` is true on main)? If it would, **STOP and tell Ramon** (his 2026-12-04 rule: LegBot only on current bills). Also check that `sessions=2025` is accepted although the scraper marks 2025 inactive; if the call is refused (400/404/409), stop.

**What is NOT approved:** a scrape of the 2027 session as part of this (its normal weekly slot is separate); `full`; any other state; recompute, relabel, text re-extraction, people load; manifest, routing, `legbot_replica`, status, Voatz or scorecard changes; an image build or restart; a second trigger.

**Gates (yours, unchanged):** after the Connecticut, New Hampshire and Texas v192 runs, one at a time; none may START inside Sunday 02:00 to 04:30 UTC; stop if the image line is not v192 (a newer registered image breaks his wording: the PM holds v193 until you post that these are done, but check); stop at the first refusal, challenge, 403/429 or login redirect (no retry); the stop rules of the run (a "giving up" connection error is a clean stop).

**Rollback:** none needed for the old rows (the 2027 rows are untouched and keyed); if the new session must go, that is a separate ask to Ramon. Voatz stays off.

**After:** report the run id, times, counts (bills, vote events, person votes, sponsorships, unresolved, labels); State Specific Handling or Onboard New States read it back on the Mac copy and post `reply-verified`.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
