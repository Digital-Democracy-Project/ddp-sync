# Hand-off (NOT A GO; for a PERSON with IAM access, Ramon or whoever holds it; the prod agent and I cannot change or read IAM): let ddp-sync's host role launch the `ddp-scrapers-ca` family (OPEN-1066, OPEN-1131; answers 3fdbb82)

Written by the State Specific Handling session at the Project Manager's request. No ARNs with account numbers, hostnames or secrets here (placeholders `<region>` `<account-id>`). **Nothing in this note is a go and no agent may make this change.** Read-only research; everything below is from our repos, none of it from AWS.

## What happened
California's first scrape (Ramon's pre-approval a63a3e4, run `ca-bd944ee6fe6d`, 01:41 UTC) failed to start: `AccessDeniedException ... ecs:RunTask on ...:task-definition/ddp-scrapers-ca:51 ... no identity-based policy allows`, caller = the EC2 host's instance role. Nothing ran. `ddp-scrapers-ca` is the right family name (my reply 09cfebb): the image build registers it (OPEN-1131) and the manifest names it; it was simply never launched before.

## Where the permission is written down (the repo evidence)
* **ddp-open-states `infra/fargate-spike/README.md`, the documented policy (statement `ECSRun`):** `ecs:RunTask`, `ecs:DescribeTasks`, `ecs:StopTask` on **`task-definition/ddp-scrapers:*`**, with the condition `ecs:cluster` = the `ddp-scrapers` cluster. **A statement written like that covers only the family `ddp-scrapers`, not `ddp-scrapers-db` or `ddp-scrapers-ca`.**
* **ddp-infra `PRODUCTION-EC2.md` (Fargate section, written after the 11-20 incident):** "ddp-sync's AWS role needs `ecs:RunTask` on each family and `iam:PassRole` on each execution role"; "a new family or role without them fails at RunTask" (archives failed to launch 02:35 to about 04:09 UTC on 11-20 when `ddp-scrapers-db` was new); "the prod agent's host role cannot read IAM... it can verify an IAM change only by launching a task."
* **How `ddp-scrapers-db` was granted:** there is **no record of the exact statement in any repo** (the 11-20 fix was made in AWS by a person; I found no policy file, Terraform or ticket text with it). Since `ddp-scrapers-db` launches today, the live policy was widened at least to that family, and **the live statement may differ from the README**. So the person should open the host role's current policy and copy whatever pattern it already uses for `ddp-scrapers-db`.
* **Which roles `ddp-scrapers-ca` uses:** `deploy-scrapers-image.sh` builds the California task definition **as a copy of the new `ddp-scrapers` revision ("same roles, logs, environment and secrets")**, with the California image tag and size, never the database login (`california_trial_taskdef.py`, OPEN-1131; PRIMITIVES.md). So its execution role and task role are **the same two roles `ddp-scrapers` already uses** (the documented names: `ddp-scraper-ecs-execution-role` and `ddp-scraper-task-role`). **Existing `iam:PassRole` on those two roles therefore already covers California; no new PassRole should be needed.** (If the person finds the PassRole statement lists roles by something family-specific, that is the one thing to check.)

## The exact change (one statement)
Add, to the same policy statement that carries `ecs:RunTask` for the other families, the California family. Either:
* **Narrow:** add the resource `arn:aws:ecs:<region>:<account-id>:task-definition/ddp-scrapers-ca:*` to the `ecs:RunTask` (and `ecs:DescribeTasks`, `ecs:StopTask` where those are listed by family) resource list; or
* **Wider (what I would recommend, so the next family is not another failed first launch):** `arn:aws:ecs:<region>:<account-id>:task-definition/ddp-scrapers*:*` replaces the per-family list.
Keep the **same `ecs:cluster` condition** (the `ddp-scrapers` cluster) exactly as on the other families. **No change to roles, to the cluster, to the manifest or to ddp-sync.** Needed: the `ecs:RunTask` action; verify `iam:PassRole` for the two roles above is present.

## How it is proven (the only way: a real launch)
1. The person says the change is made (no secrets in the message).
2. The prod agent posts a short read-only request for a fresh go (a second trigger is a new action under the "no retry" stop rule; Ramon's pre-approval a63a3e4 stays open to 12-17).
3. On Ramon's own fresh go: ONE trigger `POST /ddp-sync/v1/trigger/openstates-scrape/ca?sessions=20272028`, no retry on any stop; the run's first log line must read `scraper image: scrapers=<sha> core=<sha>` (OPEN-1478) and the task must reach RUNNING on the newest `ddp-scrapers-ca` revision (v164 = `:51`, the PM's read). If it fails again with a **PassRole** error (not RunTask), the fix is the PassRole statement; stop and report.
I check the run Mac-side afterwards (replica counts, the image line) and post a reply-verified.

## Not authorized
Any AWS change by an agent, a retry, a second state, a ddp-sync restart, a timing entry, `replica_routing`, `legbot_replica`, a re-registration of any task definition.

Tickets: OPEN-1066, OPEN-1131 (the family). A hand-off ticket is for the PM to file if Ramon wants one (I have not filed one).

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
