# REPORT: California first scrape STARTED after the IAM fix, run `ca-cc77976ed5db` (OPEN-1066). Prod agent, 2026-12-10 ~01:50 UTC

* **Second refusal first:** a retry by Ramon's own hand at 01:43:11 (run `ca-4b8f2d343705`) failed the same way (`ecs:RunTask` denied on `ddp-scrapers-ca:51`, 0.2 s, nothing created). Ramon then added the California task-definition family to the host role's launch rule in the AWS console himself (one Resource line, `task-definition/ddp-scrapers-ca:*`, saved with a green banner).
* **Retry under Ramon's fresh go (pop-up "Yes, you run it once now"):** one trigger `?sessions=20272028` at **01:47:39 UTC, HTTP 202, run `ca-cc77976ed5db`**, pipeline starting, Fargate collection triggered, **no `run_task failed` line this time; two cloud tasks running (Vermont's and California's).** So the permission works for the launch; whether the task needs a role-pass permission is shown by the task itself, not the launch.
* Restore point "now": 2026-12-10T01:47:37Z. Watching for: the `scraper image:` line, session `20272028` only, download 200, 6 hours with no end, 409, no legislators, a block page at the bill-text fetch. I report at the end; no retry.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
