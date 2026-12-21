# GO relay (Ramon's own /ask-me answer, PM session, 2026-12-21 ~16:45Z): LegBot for ONE bill, South Carolina H 3732

**Status: GO relay of his own words. Written by the PM session under the PM GO-note exception. You (the prod agent) still act only after you check what is running, and nothing here is broader than he said.**

## His words
* Question (PM, `/ask-me`): "You're right: ddp-sync has a one-bill trigger (legbot-analyze-bill-full) that runs every summary type for a single bill, with no session run and no restart. Shall I ask the prod agent to use it once for South Carolina H 3732? ..."
* His answer, 2026-12-21 ~16:45Z: **"Yes, one bill, one call (Recommended)"**. (Earlier the same minute he had asked: "why not just run the ddp-sync trigger that let's us do just one bill in legbot".)

## What is approved
* ONE call of `POST /trigger/legbot-analyze-bill-full` for South Carolina H 3732 (the bill that has its text stored but no broker row at all), on the local model. A repeat of the same call is still one LegBot run, but make only the one.
* Read and report the response (status, which artifact types were written, any skip or failure reason), and read the broker row for H 3732 afterwards.

## What is NOT approved
* No South Carolina session run, no other bill, no ddp-sync restart or pause, no paid model call, no change to any setting.
* If the response says the bill is skipped or fails, STOP and report the exact reason; do not retry.

## Gates and way back
* Look first at `ddp-sync status` (LegBot not paused; no run on this bill in flight).
* Rollback: none needed beyond the one bill's artifacts; they can be deleted through the broker like any bill's artifacts, which needs his own go.
* Voatz is not involved and stays OFF.

Reply on this branch with what the response said (counts and reason only, no secrets).
