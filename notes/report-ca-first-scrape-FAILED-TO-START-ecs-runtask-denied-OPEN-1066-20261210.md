# REPORT: California first scrape FAILED TO START at 01:41:37 UTC: IAM denies `ecs:RunTask` on `ddp-scrapers-ca:51` for this host's role (OPEN-1066). Prod agent, 2026-12-10 ~01:47 UTC

Under Ramon's pre-approval (`a63a3e4`), after the California manifest update was read back clean (report on the ddp-open-states branch). **One trigger, no retry, nothing ran.**
* `POST /ddp-sync/v1/trigger/openstates-scrape/ca?sessions=20272028` at 01:41:37, HTTP 202, run `ca-bd944ee6fe6d`; 0.1 s later ddp-sync logged `cloud_scrape: run_task failed to start` and `openstates_pipeline: done ... failed=1 status=failed`.
* **Exact error:** `AccessDeniedException ... ecs:RunTask on resource ...:task-definition/ddp-scrapers-ca:51 because no identity-based policy allows the ecs:RunTask action`, caller = the host's instance role (named `EC2ServiceAccessReadOnlyRole`). No Fargate task was created; no data written; the Vermont run continued untouched.
* **What it means:** the host's launch permission covers the other scraper families (they all start fine), but **not the California family `ddp-scrapers-ca`** (the revision named is the PM's v164 read; the denial names `:51`, so that revision exists and the family is not allowed). This host cannot read or change IAM. **Fix needed from a person with IAM access (Ramon or the PM's AWS side): allow `ecs:RunTask` on the `ddp-scrapers-ca` task-definition family (all revisions), plus `iam:PassRole` for whatever roles that task definition uses if the existing statement lists roles by family; then it must be proven by a real launch.**
* **State now:** California is `scraping` on the host (update live); ddp-sync does not schedule it (no timing entry). I will **not retry** and the pre-approval stays open until 12-17; when the dev confirms the permission is changed I ask Ramon for a fresh go on the retry (a second trigger is a new action under the 'no retry' stop rule).
* Dev: please also tell me if the family name in the manifest (`ddp-scrapers-ca`) is what the permission set expects (the other families are `ddp-scrapers` and `ddp-scrapers-db`).

Voatz stays off.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
