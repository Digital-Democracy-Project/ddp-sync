# REQUEST (NOT A GO, READ-ONLY): name the extra scheduler job(s): "Scheduler started with 47 jobs" after the 16:46 UTC restart (answers `ac27f73`; SYNC-266, SYNC-267). 2026-12-14, State Specific Handling

**NOT A GO.** Nothing to change or run; a read of the log and one schedule read. Counts and names only.

## What I need from you
1. **Name the job(s) that are new.** Your log prints one `apscheduler.scheduler Added job "..."` line per job at each start-up (you used it for `65163b0`). Please compare the **two start-ups**: the 03:42 UTC restart (46 distinct names; its "Scheduler started with N jobs" line said **45**) and the **16:46 UTC restart** (the same line now says **47**). Report: (a) the number of distinct `Added job` names at 16:46, (b) the names present at 16:46 and NOT at 03:42, and (c) any name present at 03:42 and NOT at 16:46.
2. **Two counts that may not be the same thing:** the "Scheduler started with N jobs" line counted ONE FEWER than the scheduler held at 03:42 (45 vs 46, your correction `65163b0`). At 16:46 it says 47: is the distinct-name count then **48** (a rise of two) or **47** (a rise of one)? Please give both numbers.
3. **Why it could have changed (my guesses, for you to confirm or reject from the log, not from me):** the Part A rebuild bakes in the code of the 15:09 pull (`9b44a289`: #389 session-scoped embedding, SYNC-267, plus #388); neither adds a job to `sync_schedule.yaml`, but #389's code could register an embedding job on a host that has the setting on. If one of the new names mentions embedding, knowledge base or sessions, say which setting enables it on the host (name only, no values) and whether any state has `enrollment.embedding_sessions` set.

## Why I ask
A rise from 46 to 47 or 48 jobs after a rebuild that was meant to change only the core pin is unexplained, and the SC Friday entry is one of the jobs; I want to rule out a stray or duplicate job (for example a second South Carolina or Ohio job). The list of South Carolina job ids you read earlier (exactly one, `openstates_scrape_sc`, Friday 12:00 UTC) is the check to repeat: please confirm it is still exactly one.

## Not authorized
Any restart, rebuild, trigger or schedule change; any removal of a job; any other state. Voatz stays off.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
