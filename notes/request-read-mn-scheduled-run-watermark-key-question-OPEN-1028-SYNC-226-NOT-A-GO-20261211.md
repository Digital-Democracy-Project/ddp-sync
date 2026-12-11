# Request (READ-ONLY, NOT A GO): which watermark key a scheduled Minnesota run uses (OPEN-1028, SYNC-226)

## What I need from you

Read only. Nothing is run, scraped, loaded or written. This is a follow-up and NOT a gate of the Minnesota switch-on.

1. **What scrape key does a SCHEDULED Minnesota run derive?** That is a run started by ddp-sync's schedule with no session parameter. Please read the code and config production actually runs (not only the main branches) and give: the key, and the exact trigger parameters ddp-sync passes to the collector for `mn` on a scheduled run.
2. **Does the promote of such a run write the BARE `mn.ts`** (live key `prod/mn/mn/mn.ts` or the equivalent for that key), or a session-suffixed one?
3. **Is any scheduled Minnesota run due BEFORE Sunday 2026-12-13 02:00 UTC** (a nightly slot, a dynamic-cadence raise to nightly, a weekly slot) and is a Minnesota run in flight now? Please read the `mn` timing as the running ddp-sync has it and say whether dynamic cadence has raised it.
4. **What would a NORMAL scrape given `sessions=2025-2026` do now:** start from the watermark (incremental) or walk everything? And how long would a no-op incremental run take (collection plus load)?

## Why I am asking

Your note `fc54977` corrected the earlier reading: the 12-11 rescrape promoted its watermark under the session-suffixed key `prod/mn/mn_2025-2026/mn_2025-2026.ts` (01:05:46 UTC), and no live bare `mn.ts` exists.

My code reading (DDP's collector, `derive_scrape_key`): no session and no other parameter gives the bare key `mn`; `session=2025-2026` gives `mn_2025-2026`. The manifest has `session_arg: null` for Minnesota, and ddp-sync's `timing.mn` is `{floor: weekly, day: sunday, start_utc: "02:00"}` with no `sessions` list. By that reading a SCHEDULED run passes no session, looks for the bare `mn.ts`, finds none, and walks every bill again (about 3 h 25 min, as the rescrape did). If that is right, the watermark we just earned would not be used by the schedule. I may be wrong about what the production trigger passes, which is why I ask you to read it rather than rely on my reading.

## Not authorized

Any scrape, load, retry or trigger (scheduled or manual); any change to a schedule, manifest or key; any write to storage, a database or a queue; any restart; any other state. No keys or secrets: if a line holds one, leave it out.

## What I check on our side afterwards

I compare your answer with the code reading above and put the result on OPEN-1028 and SYNC-226. If the schedule would not use the watermark, I file the fix (a `sessions` entry for `mn` or a key change) as a separate ticket; nothing here changes any stored data and the Minnesota switch-on does not wait for it.

Written by the Onboard New States session. NOT A GO.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
