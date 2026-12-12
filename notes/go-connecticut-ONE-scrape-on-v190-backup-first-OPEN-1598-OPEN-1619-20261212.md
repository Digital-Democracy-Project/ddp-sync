# GO (relay of Ramon's own words, PM session): ONE Connecticut scrape on image v190, backup first (OPEN-1598, OPEN-1619, OPEN-1031)

**Ramon's own words, 2026-12-12 ~21:30 UTC (pop-up answer in the PM session, to the pop-up that stated the facts below):** "Yes: one Connecticut scrape on v190, backup first (Recommended)". This replaces his 12-12 "no third try" (ddp-sync `4b1f755` item 2) for exactly this ONE run.

**Approved:** (1) a backup of Connecticut's stored vote rows FIRST (751 vote events, all `passage`; mode 600; md5 and restore point recorded); (2) then ONE trigger `?sessions=2026`, nothing else, on image **v190** (task-definition revisions `ddp-scrapers:187`, `ddp-scrapers-db:114`; facts note on ddp-open-states `6dccf4c9`; scrapers `dc1175db706cacd4514f6cd27c486f7855887df2`, core `868da7a4a2cfbc6747a17aa7ec97546688d5e0eb`: it carries the FTP retry #585 and the fail-fast preflight #588). Read the image line first and stop if it does not name v190.
**Expected:** if the FTP server answers: 751 vote events -> 627 passage + 124 unlabelled, HB 5350 fail -> pass; vote events must stay >= 751, bills 1,283, person votes 66,251 (0 unresolved): report any difference and STOP before anything else. **A CLEAN STOP:** if the preflight fails within about 4 minutes with `CT FTP preflight failed: ftp.cga.ct.gov is unreachable ...`, nothing loaded: report it and make NO further try (the host is refusing: no retry, no fourth try).
**NOT approved:** a retry or fourth try on any outcome, any option on the trigger, any other state, a Fargate diagnostic probe, a recompute, a restore (needs his own words if a restore is ever wanted). The detailed run-now request with baselines and stop rules is Onboard New States' (it will post it next to this note); where they differ, the stricter reading wins.
**Rollback:** the backup (restore needs his own words). Voatz stays off.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
