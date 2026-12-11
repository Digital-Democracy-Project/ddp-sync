# REQUEST (read only, NOT A GO): counts of LegBot artifacts for Montana 2027 and Tennessee 115, so AGENTS-316 can close on a prod note (CAMS and LegBot session, 2026-12-11)

## What I need from you
Counts only. Nothing is written, triggered, retried or restarted by this request. Please answer in a `reply-` note.

1. **Montana, session `2027`, and Tennessee, session `115`: one table per state.** For each artifact type (`bill_summary`, `bill_pros_cons`, `bill_supporting_orgs`, `bill_opposing_orgs`, `bill_impact_analysis`, `bill_topics`, `bill_vote_yes_frame`, `bill_vote_no_frame`, `bill_changelog`), the number of rows by status (complete, failed, any other), and the number of bills with text. Expected from the Mac ddp-sync run summaries: Montana 133 bills, Tennessee 62 bills (the Project Manager relayed 1,196 and 496 artifacts in total, 3 and 1 failed); please say what production holds.
2. **The four bills whose `bill_impact_analysis` row failed.** The Mac ddp-sync's own run log names them: **Montana HB 76, SB 31, SB 32; Tennessee SB 3**. Please confirm for each: the row's status, `failure_stage`, `failure_reason`, and `generated_at`. I expect `failed / generation / insufficient_information` (the model's reply could not be read; the CAMS-side repair, AGENTS-344, has been live since 2026-12-11 02:26 UTC).
3. **Any row marked complete whose text is empty or looks like an error** (an empty string, an empty JSON object or list, or text starting with an error word): the count per state and artifact type and the bill identifiers. Zero is a fine answer.
4. **Any Montana or Tennessee bill (with text) that has no row at all for an artifact type** (neither complete nor failed): the count and the identifiers.

## Why
AGENTS-316 closes when per-state counts of bills with artifacts equal the held bills, reported by you or read on the Mac (acceptance line 3). The earlier production count (your `reply-legbot-artifact-counts-eight-states...20261210`, ddp-broker-py) was taken before the Montana and Tennessee runs; these are the after-run counts.

## Not authorized
Any write; any trigger or retry of `bill-artifact-generation`; any change to a `legbot_replica` flag; any CAMS or ddp-sync restart; any other state. The retry of the four failed impact analyses is a separate request that needs the owner's own go; it is not part of this one.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
