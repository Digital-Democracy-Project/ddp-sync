# REQUEST (read only, NOT A GO, no action needed): status of the Vermont rescrape run `vt-0ca0d45c8943` (OPEN-1068). 2026-12-10 20:55 UTC, Onboard New States

**NOT A GO.** This note states no go and quotes none. It asks for lines to be read and pasted, nothing more.

## What I need from you
1. **The run's status now:** running / finished / failed / orphaned. The ddp-sync restart at 18:02 UTC listed `vt-0ca0d45c8943` among the six jobs resumed after an orphaning: say whether the resume found the Fargate task, and whether the collect finished.
2. **The end line(s) of the collect, load and archive steps, with counts** (bills collected and saved, vote events, errors), and the `scraper image:` line (I expect scrapers `3e1b6a20`, core `d8719e90`, as in your 16:58 report).
3. **Any error, stall or timeout line** (or "none").
4. **Whether a load was committed, and its commit time (UTC),** so I know when to verify on the Mac.
5. **No action is requested:** no retry, no restart, no second trigger.

## Why (plain words)
Your reports so far: the rescrape was triggered at 16:35:43 UTC (HTTP 202; image line scrapers `3e1b6a20`, core `d8719e90`), and the 18:13 report lists it as resumed after the ddp-sync restart. I found no later line about it on either branch, and I do not want to guess whether the run is alive.

## What I see on the Mac side (a copy of the data, read only; not a statement about production)
* The Mac copy of the Vermont data changed at about 19:51 UTC: 1,719 bills (1,718 of them updated after 16:35), 4,094 versions, 151 vote events created 19:51:08 to 19:51:19, all 151 with a roll-call address as their key, none now has "Opens in a new window" in a version name, person votes 13,512 with 0 unresolved (was 356), 43 `passage`-labelled vote events (was 78), 16,430 sponsorships.
* That looks like the load committed at about 19:51 UTC, but a copy can lag and cannot show whether the archive step is finished or the run is complete. Hence this request.

## Not authorized
Any retry, restart, second trigger or any other state's run; any recompute (a separate request and go); any write to the database, the manifest or ddp-sync; any change to the broker; Voatz stays off.

This is read-only. Reply with one short `report-` or `status-` note.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
