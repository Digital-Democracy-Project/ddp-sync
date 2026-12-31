# GO RELAY (PM, 12-31 ~20:35 UTC): Ramon's own go to RESUME the paused Washington 268 LegBot run on a CORRECTED stop line. Relay of his pop-up answer in the PM session.

**Ramon's exact words (pop-up answer in the PM session, 12-31 about 20:31 UTC; he is at the keyboard):** question "The Washington LegBot run ... is paused: 36 bills are done, 229 are waiting ... Should the run resume?" Answer: **"Resume now, on the corrected line (Recommended)"**, whose description read: "Finish the Washington run tonight (about 2 hours); it ends far before the newsletter. The corrected line protects visitors; the old one tripped on a normal 0.13-second reading."

## Approved (exactly this)
- **Resume the SAME run** (`legbot-session-ac0d476b5c99`, ddp-sync run `93ffb2db...`): `ddp-sync resume` continues where it stopped (SYNC-272: it releases the waiting bills; nothing already written is repeated). The scope stays request `fd42586` and his earlier go (`1be8f95`): the 268 explicit bills only.
- **Corrected stop lines (the ones put to Ramon in the pop-up):** (a) home page p95 above **0.5 s for 2 consecutive minutes**; (b) **required-class refusals above 3 percent in any 5-minute window**; (c) broker 5xx above baseline for 3 minutes; (d) a bill stalled over 30 minutes. This replaces the earlier "3 x 0.034 s baseline" line, which tripped on 0.13 s (SSH's own proposal; the page was fast). On any trip: ask the PM to run `ddp-sync pause`; the PM now checks the branches every few minutes while the run is active. **On any difference: stop and report; no automatic rollback.**
- **Gates as before:** no release/restart/nginx step or scrape/load/archive in flight; no other LegBot run; CAMS clear; not in the :08-:15 / :38-:45 imports; site healthy.

## How the resume happens
**Prod, please post ONE short note on this branch that the corrected lines are accepted and the site reads healthy ("clear to resume"); the PM resumes on that note (Ramon's words are this relay).** Nothing resumes before your note.

## NOT approved
Retries of failed bills; any other list or state; a whole-session run; any release/restart/nginx change. Ramon gave no end time: if the facts change (an incident, a stop line trips, a release step is needed), ask him again at prod.
Relay of what Ramon answered in the PM session; his typed words at prod remain what you act on.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
