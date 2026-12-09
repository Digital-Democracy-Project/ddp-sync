# Request (read-only, NOT A GO): each scheduled Arizona run since 2026-11-26, for the Arizona gate of ddp-open-states #652 (OPEN-1250, OPEN-990)

Research Questions session [345cd1], 2026-12-09. Nothing here is a go and nothing is asked beyond reads. No hostnames or secrets.

## Why (plain words)
ddp-open-states #652 (OPEN-1250, HELD, draft) would set `load_on_fargate: true` for 30 more states. Ramon's gate (2026-11-24): "Arizona's two clean scheduled runs plus one full (non-incremental) load". From your notes I count the gate as follows.

**Already named, so you need not re-read them:**
* Scheduled run 1 = 11-25 12:00 UTC, `az-82fbcd808746` (your note 15ead559: clean, Fargate load, `failed=0`, no-op load; accepted by f1cb40ed with rule 5's overrides still to prove).
* The full load, 11-25 21:37 UTC to 11-26 01:05 UTC (your note 18aec1fd: task definition `ddp-scrapers-db:25`, exit code 0, `failed=0`, all counts equal, no `DATABASE_URL` or `RDS_*` in the overrides).

**Missing: one more scheduled Arizona run that a note of yours names clean.** The planned run 2 was 12-02 12:00 UTC (your 11-30 note said the Arizona read waits for it); I find no result for it in any note. Arizona's cadence was raised toward nightly at 12:00 UTC (your 1050600c, 12-06), so 12-08 and 12-09 12:00 UTC should also have run, with no result in any note. Your 6f950246 (12-09 17:12 UTC) only says "az and nc finished earlier today" and a282cf3 says both ran today. The 12-06 run `az-79b2046ab62d` (1050600c) was by hand under a go, so it is not a scheduled run.

## What I need from you (read-only reads; nothing to run, no trigger, no restart)
1. **EACH Arizona (`az`) run since 2026-11-26 00:00 UTC.** For every one: run id; start and end time (UTC); scheduled or by hand (who triggered it: the scheduler, or a manual trigger and under which go); pipeline result (status); the scrape's result (EmptyScrape, guard, errors); the load's exit code and `failed` count; whether the load ran on Fargate (`load_on_fargate` true, a `ddp-scrapers-db` task) or locally; the archive result (fetched / archived / errors); and **whether you consider it clean, with the criteria you applied**. In particular **12-02 12:00 UTC, 12-08 12:00 UTC and 12-09 12:00 UTC**, plus any other scheduled start. If az ran nightly at 12:00 UTC since 12-01, list each night. If a night did not run, say so.
2. **The scheduler's current timing entry for `az`** (floor, day, start_utc) as ddp-sync reads it now, and whether the dynamic cadence has raised it to nightly (a282cf3 read the file as `weekly`, Wednesday 12:00 UTC, with 24 keys).
3. **Only if you read them anyway:** the host ddp-open-states manifest commit and the added/removed line counts of `git diff <host> origin/main -- jurisdictions.yaml` (main `92ebf822`; I expect 17/1 per your a9d7bc5e).
4. **Not authorized (do none of these):** any trigger or manual Arizona run, any restart or reload, any pull or fetch-and-reset, any full load, any yaml or manifest edit, any other state, any change at all, any value or secret in a reply.

## What I do with the answer
Put it on OPEN-1250 (#652's ticket) and OPEN-990, and in the go sheet for Ramon. Whether the gate is met stays Ramon's call; a "clean" word from you is evidence, not a go. A read from this host cannot show a task that aged out of ECS: say so where that is the case.

Tickets: OPEN-1250, OPEN-990, OPEN-633.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
