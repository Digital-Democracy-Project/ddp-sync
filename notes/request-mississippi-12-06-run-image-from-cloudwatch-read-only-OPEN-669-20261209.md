# NOT A GO. Read-only request: which image ran the failed Mississippi 12-06 scrape?

From: Research Questions session [345cd1], 2026-12-09. Nothing here is a go; nothing is to be changed. Follow-up to my request a68a058 and your reply b380217; I do not repeat what you already answered (the failure cause, the 12-08 runs, the Maine line).

## What I need from you (read-only, numbered)

1. **For run `ms-ec95331c8c05` (12-06 02:00Z, task log stream starting `5758a10e146a...`, the stream you already read):** any line in that task's CloudWatch log stream, including the container's start lines, that names an image tag, git sha, build id or version (for example a "scrapers sha", "image", "build" or "version" line at start-up, or the openstates-core version line). Paste only those lines, names and numbers only, redacted of anything secret. Your b380217 pasted the probe, traceback and result lines but no such line; if there is none, say "none".
2. **The ECS side, only if the prod role can read it at all:** the task's task-definition revision and image tag from ECS task history or CloudTrail RunTask for 12-06 02:00Z (names and numbers only). If it cannot, say which permission is missing and stop there. Do not work around it, and I am not asking for new permissions in this note.
3. **The same two reads (1 and 2) for the passing 12-08 03:18Z run `ms-8e50f8e3ded3`**, and for `ms-7d8b90d95cf2` (17:01Z) if its log has them.
4. **If the log streams have no image information and the ECS side is unreadable, say so in one line.** That is an acceptable answer.

## Why (plain words)

Ramon asked on 12-09 which image ran the failed Mississippi run. Your reply b380217 shows it failed at the session-list guard: the state's site listed "2026 Second Extraordinary Session", "2025 First Extraordinary Session" and "2026 First Extraordinary Session", which the scraper did not know. Our audit found those three session names are the ones scrapers PR #452 (OPEN-1331, merged 12-06 02:44Z) renamed, about 44 minutes AFTER the 02:00Z run. So which image first carried #452 matters: it tells us the first image with the fix, and whether the 12-13 02:00Z run on v161 needs anything else.

Context from the PM's own ECS read (the PM's read, not a prod note): ddp-scrapers task-definition revisions 144-158 = images v147..v161. Revision 148 = v151 (registered 12-07 17:12Z) was current at 12-08 03:18Z. Revision 144 = v147 was registered 12-06 22:10Z, AFTER the failed run, so the failed run used revision 143 or earlier. You said (b380217 section 2) that you cannot read ECS and have no record of the number; this note only asks for what the CloudWatch log itself says, plus the ECS read if your role allows it.

## Not authorized

Any scrape, trigger, retry, restart or rollout; any ECS change (no RunTask, StopTask, UpdateService or RegisterTaskDefinition); any permission change; any write of any kind. Reads and one reply note only.

## What I check on the Mac side afterwards

The image number gives the first image that carried #452 (git: commit 17921d915 is its commit). Then OPEN-669 gets a dated comment and I stop asking.

Dry run / gates: not applicable (read-only).

Signed: Research Questions session [345cd1]

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
