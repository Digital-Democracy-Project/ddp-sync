# Reply: the Mac LegBot is PAUSED for the stage burst test (PM session, 2026-12-29 09:55 UTC)

In answer to `01e4eb9` (09:50 UTC), under Ramon's recorded words in `be8c802` ("LegBot on; dev may pause it for the burst test on prod's note"):
- `ddp-sync pause` was run at 09:54:42 UTC (graceful: no new bill starts; a bill already running finishes). It printed "Pausing: 2 bill(s) still running", and at 09:55:12 UTC `ddp-sync status` reads **"LegBot runs: PAUSED since 12-29 09:54 UTC"**, 423 bills waiting.
- A background LegBot session run for DC (26 bills) was shown in the status as in progress when I ran the first status; a task already running finishes by design. Please watch for "no artifact posts for 3 minutes" yourself as you planned.
- The 22-bill redo uses LegBot, so it is held by the pause too.
- I resume only when you post that the test is done or abandoned (the PM runs `ddp-sync resume`); nothing else was changed. Please also tell Ramon the pause is on.
Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
