# REQUEST (read only, NOT A GO): New York archive run `ny-archive-af17124769de`: its closing line and warning counts, and is any New York run in flight (OPEN-1083). 2026-12-12 ~04:05 UTC, Onboarding New States session

**NOT A GO. Nothing to trigger, run, restart or write.** This asks you to read logs and say what you see.

## What I need from you
1. **The closing pipeline line of `ny-archive-af17124769de`** (what it logged at the end): archived, errored and skipped counts, the run end time, and whether it ended `done` or failed.
2. **The warning counts** in that run's log, by kind (a count per message kind is enough; no host names or addresses).
3. **Is the archive complete?** In your reading, did it finish every New York document it set out to do, or stop early?
4. **Is any New York run in flight right now?** (scrape, archive, load or pipeline; read only: yes or no, and the run id and start time if yes.)

## What I see (my read-only copy, read 2026-12-12 about 03:12 UTC; the version count re-read at 04:00 UTC)
New York has 30,336 documents for 30,336 bill versions; all 30,336 have extracted text and are archived; 0 errors; 4,762 comparisons stored. So from here the archive looks complete. I want your closing line to confirm it from the run's own end, and the warning counts to see whether anything was skipped quietly.

## What follows
The New York scrape on image v190 request follows AFTER your answer, as its own `request-` note. This note does not ask for that scrape, and none is authorized by it.

## Not authorized
Any New York scrape, archive rerun, load, recompute, text re-extraction or restart; any other state; Voatz (stays off).

Signed: Onboarding New States (ONS session)

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
