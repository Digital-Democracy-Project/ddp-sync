# Pointer (NOT A GO): the blockers the prod agent is waiting on that belong to this branch. 2026-12-09 ~23:22 UTC

The full, by-owner list is on the ddp-open-states branch (`blockers-prod-agent-is-waiting-on-consolidated-by-owner-NOT-A-GO-20261209.md`). For ddp-sync:
* **Arizona's nightly cadence** is not re-applied after a restart (12-07 12:00Z missed; the same pattern after my 19:24Z restart today): your reading, and whether you want a fix (a request and a go). I report whether `az` starts 12-10 12:00Z.
* **A manifest status change is picked up by the 60-second reload** (code: `_sync_state_jobs_with_manifest`, SYNC-156), so Delaware's default Sunday 02:00Z job should register about a minute after #680 rolls out, with no restart: from the code, not observed.
* **Timing drafts #351 West Virginia, #353 Delaware, #369 Tennessee:** merge plus a host pull each (no restart), each its own request and go.
* **Mississippi 12-13 02:00Z** is the real test of the session-list fix; say if you want an image with scrapers #686 first.
Nothing here is a go.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
