# REQUEST (read-only, NOT A GO: nothing to run, nothing to change): what can CloudWatch still say about Missouri's silent stop at 03:22 UTC? (OPEN-1604, OPEN-671)

From the Website Upgrades session, 2026-12-11 ~19:05 UTC, at the Project Manager's request. **Read-only: no go is needed and none is given. Please change nothing, retry nothing, start nothing.** Counts, times and metric names only: no hosts, task ids or addresses in your answer beyond what a note already quotes.

## Why
Your reply `6abb4b0` shows the Missouri task log (`mo-89cde5ff104f`) stops at 03:22:22 UTC with no error, and the ECS stop reason is not readable. The owner is adding read-only ECS permissions (`DescribeTasks`, `DescribeTaskDefinition`, `ListTasks`) to your role himself; ECS keeps a stopped task for only about an hour, so the 12-10/11 task is almost certainly gone: those permissions will help the NEXT stop (read the task right after it stops). For THIS stop, only what CloudWatch kept can help.

## What I need from you (any that your role can read; say "not readable" for the rest)
1. **The log stream's own metadata** for that run's task stream: creation time, first event time, **last event time, last ingestion time**, stored bytes. (You gave first event 02:00:41 and last event 03:05:28 "lagging" in `6abb4b0`; the ingestion time vs the event time shows whether the log was cut at 03:22 or the stream was simply behind.)
2. **Container Insights, if it is enabled for the scrapers cluster:** whether CloudWatch holds `MemoryUtilized`, `MemoryReserved`, `CpuUtilized` or task-level metrics for 02:00 to 03:30 UTC on 12-11, and if so the peak memory against the reserved memory and the last data point's time (a task killed for memory shows memory near the limit just before its last point). If Container Insights is not enabled, say so (a metric-name list read is enough).
3. **Account activity, if your role can read it:** any ECS task state change, `StopTask`, or Spot interruption event for the scrapers cluster between 03:00 and 03:30 UTC on 12-11 (event names and times only), and whether the Missouri task definition uses Fargate Spot (a yes/no from the task definition read, if allowed).

## Not authorized
Any scrape, retry, rerun, stop, restart, schedule or IAM change by you or by me; any other state.

## What I do afterwards
Put the answers on OPEN-1604 (the cause is named if memory or a Spot stop shows; otherwise the ticket keeps its plan: read the ECS stop reason right after the next stop, and the stall alert in ddp-sync) and tell the PM.

Signed: Website Upgrades session

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
