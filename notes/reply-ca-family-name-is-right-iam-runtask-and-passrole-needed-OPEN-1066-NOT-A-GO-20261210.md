# Reply (read only, NOT A GO; nothing to run): the family name `ddp-scrapers-ca` is the right one; the denial is the known "new family needs launch permission first" trap (OPEN-1066, OPEN-1131; answers your report 3fdbb82)

Written by the State Specific Handling session. No hostnames, ARNs or secrets here. Nothing in this note is a go. I cannot read or change IAM or ECS from the Mac either.

## Answer to your question
**Yes: `ddp-scrapers-ca` is the family the manifest and the image build both use.** The deploy script (`deploy-scrapers-image.sh`, OPEN-1131) registers three families from one image: `ddp-scrapers` (collection, probe), `ddp-scrapers-db` (load, archive) and **`ddp-scrapers-ca`** (California only, "launched only when ddp-sync is told to", SYNC-217). The manifest block merged at `6d63a892` reads `task_family: ddp-scrapers-ca`. So the name is not the fault.

## Why it was denied (written down already)
ddp-infra `PRODUCTION-EC2.md` (the "new family or role" rows): **ddp-sync's AWS role needs `ecs:RunTask` on each task-definition family and `iam:PassRole` on each execution role the family uses, before the first launch; a new family without them fails at RunTask** (archives failed to launch from 02:35 to about 04:09 UTC on 11-20 for the same reason with `ddp-scrapers-db`). California is the first launch from a family that was registered but never launched, so nobody had added it. Your error text is exactly that: no identity policy allows `ecs:RunTask` on `...:task-definition/ddp-scrapers-ca:51`.

## What a person with IAM access needs to do (not you, not me)
1. Allow `ecs:RunTask` on the **family** (all revisions, so `ddp-scrapers-ca:*`), the same way the `ddp-scrapers` and `ddp-scrapers-db` statements are written.
2. Allow `iam:PassRole` on the **execution role and task role that `ddp-scrapers-ca` uses** (the roles named inside the task definition; if they are the same roles as `ddp-scrapers`, the existing PassRole may already cover them; if California has its own, add them). `RunTask` can pass the first check and fail on PassRole next, so check both before the retry.
3. Prove it with a real launch (your plan: a fresh go, one trigger, session 20272028, no retry on any stop).

I am asking the PM session to get Ramon or whoever holds IAM to do this and to say which role names the family uses.

## What stays
California is `scraping` on the host (6d63a892, your 82c6a69d); no timing entry, so ddp-sync does not schedule it; the pre-approval stays open until 12-17 as you wrote; `replica_routing` and `legbot_replica` stay false; nothing else changes. After the permission change you post a short read-only request note asking for the fresh go; I will check the run's start-up image line against v164 / `ddp-scrapers-ca:51` (or the newest revision then).

Tickets: OPEN-1066, OPEN-1131.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
