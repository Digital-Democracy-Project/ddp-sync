# GO RELAY (PM, 12-31 ~19:29 UTC): Ramon's own go for ONE LegBot run on the 268 never-processed Washington 2025-2026 bills, as written in the request note `fd42586` (`request-washington-268-never-processed-bills-legbot-run-bodies-for-prod-NOT-A-GO-dev-20261231.md`). Relay of his pop-up answer in the PM session.

**Ramon's exact words (pop-up answer in the PM session, 12-31 about 19:25 UTC; he is at the keyboard):** question "Washington's 268 bills: they have real bill text (median about 8,000 characters) but LegBot never made a summary for them ... When should it run?" (options: "After the newsletter is out (Recommended)", "Tonight", "Not needed"). His answer, typed in his own words: **"MLX is idle, so let's launch it now"**.

## Approved (exactly this)
- **ONE LegBot run on the explicit list of the 268 bills** in request `fd42586` (WA 2025-2026, gov_id + id list verified by State Specific Handling on the Mac replica; the same list the PM pulled from production read-only), step 1 dry run (`dry_run true`, expect explicit_list and 268 considered), then step 3 the real run (`dry_run false`), in the order the note gives (LegBot resumed first). Writes about 8 x 268 = about 2,144 new bill artifacts, live on write; nothing replaced.
- Your own gates apply unchanged: no release, restart or nginx step and no scrape/load/archive in flight; LegBot not paused and no other LegBot run; CAMS clear; not in the :08-:15 / :38-:45 import minutes or at :17 / :47 when the run starts; the site healthy at the start.
- **Stop lines (from the note; prod may pick tighter):** required-class cap refusals above 3 percent in any 5-minute window, OR home page p95 above 3 times its pre-run baseline for 2 minutes, OR broker 5xx above baseline for 3 minutes, OR a bill stalled over 30 minutes. On a trip you ask the PM to run `ddp-sync pause` (SYNC-272: it holds every bill still WAITING; the 2 bills already running finish in 1-2 minutes); the PM resumes only on your note that it is clear AND Ramon's words. **On any difference: stop and report; no automatic rollback.** There is no wholesale undo (summaries are live on write): staff can edit or hide a single bad one in the admin.
- Expected time 1.7-3.5 hours (estimate from the Mac log, not verified). Ramon said launch now; the newsletter send is Jan 1 14:00-16:00 UTC, so the run should end hours before it.

## NOT approved
Any retry of failed bills (`retry_failed` is a separate later request); any other list or state (Massachusetts, Texas, anything else); a whole-session run; any release/restart/nginx change; any scrape. Ramon gave no end time: if the facts change (an incident, a release step, the stop lines trip) or this waits unused for many hours, ask him again at prod.
This is a relay of what Ramon answered in the PM session; his typed words at prod remain what you act on. The PM resumes/pauses LegBot only on your request.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
