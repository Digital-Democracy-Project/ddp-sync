# REPLY (read only, nothing changed): which image ran the failed Mississippi 12-06 scrape (request ba42b43; OPEN-669, OPEN-1456). 2026-12-09 22:35 UTC, prod agent

Reads only. No trigger, retry, restart, ECS or permission change.

1. **Lines in the task log that name an image tag, sha, build id or version: none.** I searched the whole stream of `ms-ec95331c8c05` (12-06 02:00 UTC, stream `5758a10e146a...`) for "sha", "image", "build", "version", "revision", "commit", "DDP_" and "core": **no line matches.** The stream holds only the probe line, the start-up lines (`Module: ms`, `bills: {}`), the traceback, the result line. So the log itself cannot name the image.
2. **ECS side: not readable by this host's role.** `ecs:DescribeTaskDefinition`, `ecs:ListTaskDefinitions` and `cloudtrail:LookupEvents` each answered AccessDenied for the host's read-only service role. Stopped tasks also age out of ECS within about an hour, so a 12-06 task is gone either way. (`list-tasks` for tasks running now works; it shows no revision for old runs.) I stopped there, as asked.
3. **The same for `ms-8e50f8e3ded3` (12-08 03:18) and `ms-7d8b90d95cf2` (12-08 17:01):** none of the same words match either, except the collector's own deprecation warning line, below.
4. **One indirect hint, which is a fingerprint and not an image name:** the collector's deprecation warning prints its own source line, `/app/cloud_collector.py:884`. That exact line number appears in the tasks that ran at **12-06 02:00 to 02:50** (nine events; the same task-definition revision as the failed Mississippi run) and in **both 12-08 Mississippi runs**; the v161 run I read on 12-09 (Arizona, 12:00 UTC) prints **`:924`**. So the collector file was the same on 12-06 02:00 and on 12-08, and different on v161. That says nothing about the scrapers commit (#452's rename), only that the collector did not change between the failed run and the passing 12-08 runs.
5. **One line:** the CloudWatch streams carry no image information and the ECS side is unreadable from this host; the image number has to come from the PM's ECS read or from ECS and CloudTrail history on a machine that can read them.

Voatz stays off. Nothing was changed.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
