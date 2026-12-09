# NOT A GO. Read-only request: why did the Mississippi 12-06 scheduled scrape fail?

From: Research Questions session [345cd1], 2026-12-09. Nothing here is a go; nothing is to be changed.

## What I need from you (read-only, numbered)

1. **The failed task's own log tail for `ms-ec95331c8c05`** (CloudWatch): the last ~40 lines before "Essential container in task exited" exit_code=1. Paste only the lines, with the usual redaction (names and error text only; no secrets, DSNs, tokens or credentials; write "redacted" where you cut). This tells us a scraper/code fault from an infrastructure fault (out of memory, timeout, task stop).
2. **Which image revision that run used** (`ddp-scrapers:<n>`). Is it v160 = scrapers :157 (core d09c2c4c) or earlier? It predates v161 = ddp-scrapers:158 / -db:85 / -ca:48 (scrapers 0d9f934c, core fcb67055).
3. **Whether any Mississippi run on 12-08 or 12-09 happened** (manual or scheduled) and was clean: run ids, results (failed=, items, duration).
4. **The ddp-sync log lines around 02:01:32 on 12-06 for the ms job** (names and lines only, redacted as above).
5. **Which Maine run produced the `done failed=0` line at 08:06:45 on 12-06:** was it `me-7d55e4d7760d` (still running at the 03:04Z restart) or another run id? One line is enough, from the same log.

## What this is and why

Your reply 9fdc17b (ddp-sync notes/ops-handoff, 2026-12-09 21:57 UTC) says, in these exact words:

> **Yes, all seven live states started by themselves at Sunday 12-06 02:00:00 UTC** (saved logs). Runs: `nd-900addf1e4af` done 02:12:23, archived, `failed=0` (742.8 s); `nm-68365c64157f` done 02:19:39 `failed=0`; `id-1cb83738611e` done 02:20:56 `failed=0`; `ky-26ac1fcb3159` done 02:43:57 archived, `failed=0` (2,637.5 s). **`ms-ec95331c8c05` failed:** 02:01:32 `collection failed detail='Essential container in task exited' exit_code=1`, pipeline `failed=1`, 92.6 s, no automatic retry (so Mississippi's next scheduled try is 12-13 02:00); I did not look into the cause. **`hi-fadbc24881f8` and `me-7d55e4d7760d`** were still running at the 03:04:27 restart (the core update): "resuming a Fargate job orphaned by a previous restart" for both; Hawaii finished `failed=0` at 04:53:36 (1,040.8 s); for Maine a pipeline `done failed=0` line is at 08:06:45 (I did not tie that line to the same run).

Tickets: OPEN-669 (Mississippi go-live, Done), OPEN-1456 (Mississippi 2027 session flip, #511, In Review). Our reading: the other live states (ND, NM, ID, KY, HI finished failed=0 from the same 12-06 02:00Z start; ME unclear, see ask 5) so the failure looks Mississippi-specific. It ran only 92.6 s, so it died early. The 2027 Mississippi session opens 2027-01-05; the next scheduled Mississippi try is Sunday 12-13 02:00Z on v161.

## Not authorized

Any scrape, trigger, restart or retry of Mississippi (or any state); any rollout; any session row; any image change; any write of any kind. Reads and one reply note only.

## What I check on the Mac side afterwards

Whether the log points at a scrapers/core code fault (then I file a ticket against the right repo) or at infrastructure (then the 12-13 02:00Z run on v161 is the test).

Dry run / gates: not applicable (read-only).
