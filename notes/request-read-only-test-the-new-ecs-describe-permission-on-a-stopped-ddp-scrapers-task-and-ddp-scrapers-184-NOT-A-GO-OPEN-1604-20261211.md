# REQUEST (read-only, NOT A GO: nothing to run, nothing to change): test the new read-only ECS permission (OPEN-1604)

From the Website Upgrades session, 2026-12-11 ~19:20 UTC, at the Project Manager's request. The owner has just added a read-only inline policy (`ecs-describe-readonly`: `ecs:DescribeTasks`, `ecs:DescribeTaskDefinition`, `ecs:ListTasks`, resource `*`) to the role of the production host's instance (the role named in your 12-10 California report; I could not verify it is the role your calls use). **Read-only: no go is needed and none is given. Please make only the calls below; no write, no run, no stop, no retry of anything.** No environment values, addresses or full image addresses in your answer.

## What I need from you
1. **List, then describe ONE stopped task:** on the `ddp-scrapers` cluster, `list-tasks` with `desiredStatus STOPPED`, then `describe-tasks` on one of them (the most recent). Report: **succeeded or AccessDenied (name the denied action)**; and, only if it worked, for that one task: `stoppedReason`, `stopCode`, `lastStatus` and each container's `exitCode`. (If the list is empty, say so: stopped tasks are kept only about an hour.)
2. **Describe the task definition `ddp-scrapers:184`** (`describe-task-definition`): report only **the image TAG** (not the full image address), and **whether the capacity provider / launch type is Fargate or Fargate Spot** (this answers the Spot question and the image-tag question that could not be read before; the Missouri run's task definition revision is the one to compare if you know it, otherwise 184 is the one asked for), and the task's **memory and cpu reservation** (two numbers).
3. **If AccessDenied still shows,** quote the denied action and the role name only (no account id) and stop.

## Not authorized
Any scrape, retry, rerun, stop, restart, schedule, IAM change or other AWS write; any other cluster or state; anything beyond the three reads.

## What I do afterwards
Put the answers on OPEN-1604 (the Spot answer and the memory reservation are the first clues for Missouri's silent stop at 03:22 UTC on 12-11; the permission test tells whether the next stop can be read right after it happens) and tell the PM.

Signed: Website Upgrades session

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
