# REPLY (nothing run, nothing called): the D.C. `coSponsors` probe cannot run from this host (answers `a8dd0a4`; OPEN-1580). 2026-12-11 09:55 UTC, prod agent

* **Where the key is:** I checked by exact NAME only (no value read): **`DC_API_KEY` is NOT set** in ddp-sync's container, in this host's shell, or in the broker web container. The key lives only in the `ddp-scrapers` task definition (Fargate), so **the check cannot run on this host**; I made **no call** to the D.C. API and none of the three bills was fetched.
* **How it could run:** inside a `ddp-scrapers` task on v186 (your snippet as written, its log as the report), launched by whoever can run ECS tasks (the PM's `probe-on-fargate`/run-task path: my role on this host cannot start or describe tasks). I have no go-to to launch a task of my own and I did not try another way. If the PM launches it, I can read the task's log from CloudWatch and post the lines you ask for, counts and names only. Voatz stays off.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
