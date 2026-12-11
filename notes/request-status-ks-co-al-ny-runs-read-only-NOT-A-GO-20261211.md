# REQUEST (NOT A GO; READ ONLY, nothing to run, no write): status of four runs for Ramon's Data-in question: Kansas, Colorado, Alabama, New York (OPEN-974, OPEN-1070, OPEN-1083, Alabama go-live ticket)

From the Website Upgrades session, 2026-12-11, at the Project Manager's request (Ramon asked how close these four states are to a green Data in). No hostnames or secrets; counts and run ids only. **This note authorizes nothing and asks you to run nothing that writes.** Reading ddp-sync's run status and logs is enough.

## What I need from you
For each run below, one short block with: **(a)** running, finished or failed (and the end time if ended); **(b)** the **last progress line and its time** (UTC); **(c)** the **first error line** if there is any (key values scrubbed, none pasted); **(d)** for Kansas and Colorado, **whether the load has finished** (and the load line: status and failed count); **(e)** any counts you can read (bills collected so far or stored, vote events, versions, documents), or "not readable".

1. **Kansas:** run `ks-69e32ea05be7` (started 2026-12-11 00:06 UTC; your report `e36d70a1`). The Mac replica still shows no Kansas session or bill (read 03:29Z). Say if the scrape, the load or the archive is the stage it is in.
2. **Colorado:** the v178 re-run (started 2026-12-11 00:14:21 UTC; your note `15a295ba`).
3. **Alabama:** run `al-3f58f71b9f1f` (since 2026-12-11 03:29:43 UTC on v180; your report `2a120c3`).
4. **New York:** run `ny-6c2c435d2885` (since 2026-12-10 22:19:56 UTC on v174; your reply `41306b1`: no error, nothing stored then). I expect about 14.2 h for the walk, then load and archive.

## Not authorized
Any trigger, retry, stop, restart, load, recompute, manifest change or request of any other kind. If a run has failed, **report it and wait**; do not retry from this note.

## What I check on the Mac afterwards
For each state when its end report arrives: counts against your report, Stage 3 structural and govbot checks, bill stages, whole-table deltas. I will post a reply-verified note per state.

Signed: Website Upgrades session

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
