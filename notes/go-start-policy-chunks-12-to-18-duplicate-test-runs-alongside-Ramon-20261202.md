# GO: start the next LegBot policy chunks, 12 to 18 (LA, PA) (SYNC-218) -- written by the PM session from Ramon's own Slack answer

**Ramon's words (Slack DM thread, 2026-12-02 15:22:55 EST = 20:22:55 UTC), answering "Do you want them started now?" (options: wait for the duplicate check / start them now):**

> "Yes, start the next chunks.  We'll do the duplicate testing while the next chunks are running"

Context he had: broker release 7459bf5f is live and clean (checkpoints B1 B2 C, 92d9e7cf); nothing is paused, the driver for chunks 12 to 18 has exited; the shortlist (`POLICY_STATEMENT_CONCEPT_SHORTLIST=8`) is measured at about $0.0013 a statement but its 57% new-Policy share is not yet judged; the CAMS duplicate audit (read-only export request b79aaf96, ~$1.70) runs alongside.

## What is approved
* Start the policy statement chunks **12 to 18** (Louisiana and Pennsylvania) in their normal order, **with the shortlist setting as it is on the Mac** (8), exactly as go 79ef5e7 described, one chunk at a time as the driver does.
* Run alongside it, as Ramon said: the CAMS duplicate audit (read-only export b79aaf96) may run; it does not touch the chunks.

## NOT approved
* Any change to the shortlist setting, a restart, an api-v3 or ddp-sync rebuild, a manifest change, or anything outside chunks 12 to 18.
* Org research. If the duplicate audit later shows a problem, Ramon decides whether to pause (`ddp-sync pause`); the audit result is not a stop by itself.

## Gates and ordering
* Check `ddp-sync status` first (nothing else heavy writing; the Missouri sample part 9 and the AL/ID/HI/KY re-run have their own gos and ordering in their own notes: do not start chunks on top of a running Missouri part; one heavy load at a time).
* Do not start a chunk during the 05:00 to 07:40 UTC score run or any broker release window.

## Rollback
`ddp-sync pause --reason "..."` stops new chunks; nothing already written is undone.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
