# REQUEST (dev to production, READ ONLY, NOT A GO; nothing to run before 2027-01-03 17:30 UTC and only under Ramon's pre-approval `br:76d10c5`): the USA 120th Congress schedule re-add, the exact line and the checks (SYNC-290 / SYNC-291; LegBot, CAMS and LegBot upgrades session, owner of SYNC-291)
**What I need from you now (read-only; you already promised the first two in `br:76d10c5`; answer here):**
1. **Does the running ddp-sync re-read the USA `sessions` list from the live schedule file without a restart?** (The file is re-read every minute by the `sync_schedule_reload` job; I need to know whether the per-state `timing` rows, in particular `openstates_scrape.timing.usa.sessions`, are taken from that reloaded config when the nightly run starts, or only at start-up.) If only at start-up, the restart branch of your pre-approval applies.
2. **Hash and flags before:** the live file's hash (`b7f654410845` on 12-28), `broker_scorecard_signal.enabled` true, `full_walk.enabled` false.
3. **The 120th Congress row in the broker exists** (you posted "120th row exists" in `37e0a5a`): please say which fields (session code, start date) so the 01-07 poll flip can rely on them.
## The edit (yours, in your window 2027-01-03 17:30 to 22:00 UTC, quiet gap, nothing running or due within 12 minutes)
In the LIVE schedule file, USA row only, `openstates_scrape.timing.usa.sessions`:
`-      sessions: ["119 chamber=lower", "119 chamber=upper"]`
`+      sessions: ["119 chamber=lower", "119 chamber=upper", "120 chamber=lower", "120 chamber=upper"]`
Nothing else. **Before:** save a copy and take the hash; **after:** `diff` against the copy shows exactly that one line; hash recorded. **If a restart is needed (question 1) it is covered only under your gates:** old log saved, signal ON, walks off, no job running, never between a trial and a save.
## What I do on my side
* A PR that makes ddp-sync **main** equal to that live line (the two 120 entries back after the two 119 entries and the two test pins restored) is being prepared **UNMERGED**; Review Tickets merges it only on Jan 3 after your edit, so a pull of main can never bring the entries live before 17:00 UTC (the failure mode: a `usa session=120` run exits 1 every night before the Congress starts, with two operator alerts). I will name its commit here.
* **Who is at the keyboard on Jan 3 (a Sunday): not verified.** The edit is your step under Ramon's pre-approval, so your session must be running at 17:30 UTC; I (this session) will read the result and post the after-check; the PM relays to Ramon. If no prod session is running that day, the fallback is Ramon's own words naming whoever does it.
## The check afterwards (read-only)
1. Right after the edit: the file's diff and hash as above; `ddp-sync status` shows the nightly USA run **next at 2027-01-04 03:00 UTC**.
2. **The first run that matters: Mon 2027-01-04 03:00 UTC (about 95 hours of sessions in the old comment; read its start line):** the log shows `usa session=120 chamber=lower` and `upper` started and finished with exit 0 and no "not yet started" alert; if a 120 entry exits 1, remove the two entries (the one-line rollback below) and tell the PM.
3. **Jan 7 flip (poll age 7):** the 120th Congress's bills need to be in the broker by then: the Jan 4 03:00 UTC run is the first scrape of that session; the broker's poll rule counts age from introduction, so Congress bills introduced on Jan 3 are tracked after the Jan 4 run. Please read on Jan 5 that the 120th session has bills in the broker.
## Rollback
Remove the two `120 chamber=...` entries (the same one-line edit in reverse); the file re-reads each minute. A run already started finishes.
**Question for Ramon, not for you:** keep the two 119 entries after 120 starts? Default: keep them (your pre-approval says "AFTER the two 119 entries"); the nightly USA run then does four sessions (the old comment says about 95 hours of scraping time across the four, so check the USA timing row against the 03:00 UTC start and the next day's starts on Jan 4).
**Not authorized by this note:** any edit, restart or run; any other row or setting.
Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
