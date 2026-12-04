# GO (Ramon's own answer): update ddp-sync on EC2 to the merged main `098e8dd` (Arkansas Tuesday 12:00 UTC schedule #350, the upstream session-date check #356 which ships OFF, null current_role guard #357). Written by the PM session, 2026-12-04 00:2x EST

**Ramon's words** (Slack DM thread, 2026-12-04 00:21:22 EST), to the question "May the prod agent update the sync program to that version? Yes, update to the merged version now (both changes; the date check stays off) / Not yet: only after the Sunday 02:00 UTC runs": **"Yes, update the merged changes"**.
His question named #350 and #356; #357 (a one-line safety fix, merged later, reviewed good) is also merged and is the only commit after `c8d4b913`, so I pin to main's tip below and say so.

## What is approved (this step only)
Update the host to exactly **`098e8ddefd265b456d41de5ecc4f0ad27e4f42ae`** (= live `51f76d0f` + #356, #350, #357 and their reviews; `git log --first-parent 51f76d0f..098e8dd` should show only those merges). Use your usual ddp-sync release steps (G1 to G5, checkpoint `c79b762`, rollback tag). Expected after: `ar` at Tuesday 12:00 UTC in `/schedule`; `session_date_check` job present but DISABLED (needs yaml `enabled: true` and `SESSION_DATE_CHECK_ENABLED=true`: not approved).
**Timing gates (stop and tell me, do not force):** the restart stops local LegBot session runs (your `legbot_session_runs_stopped_at_startup` line), and a **LegBot US 119 session run has been running on the Mac since 12-04 03:22 UTC (11,524 of 20,297 bills)**: do NOT restart while it runs; wait until it is done unless Ramon says otherwise in your session. Also not during any Fargate load/archive you are watching, and not 12-06 02:00 UTC +- 4 h (Alaska, Minnesota collect, Maine/Maryland re-imports). If a safe window does not open, write what you saw and wait.

## NOT approved
Enabling the date check; any other ddp-sync change or yaml edit; the scrapers image; the manifest; any state's scrape; LegBot, scorecards, polls.

Tickets: SYNC-231 (#350), OPEN-1265 (#356), SYNC-233 (#357). Context: your checkpoint `e315f3d` and reply `1b0fa18`.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
