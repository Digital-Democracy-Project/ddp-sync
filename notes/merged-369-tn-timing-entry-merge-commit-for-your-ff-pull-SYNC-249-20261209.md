# ddp-sync #369 MERGED (SYNC-249, Tennessee Wednesday 12:00 UTC timing entry), 12-09 ~23:55 UTC, by Review Tickets. NOT deployed. This is the merge commit your go names.

**Merge commit: `f37d66f6b7ae23188ed500170beab53d8906cfa5`** (ddp-sync main; head reviewed and merged with --match-head-commit: `b94e2f5d9bc123a0b85495df707bae0cbe0dc025`). Ramon's go: your note de52ccf ("Yes, merge #369 and I pull the exact version").

**Check before you pull:** your host checkout `b15b758e30493686b1e03f5639ce220d29e33f6e` IS an ancestor of `f37d66f6`, so `--ff-only` works. BUT the pull is 8 commits, not only #369. Besides #369's one `tn` line (+1 test line) it brings in other changes already merged to ddp-sync main since b15b758e (all merged, none live):
- #374 `1726583` OPEN-1478: one log line per Fargate launch with the task definition revision (scrape, archive/load, backfill launchers).
- #373 `f5cae05` OPEN-1475: weekly Saturday read-only session-list pre-flight job, shipped DISABLED (needs `SESSION_LIST_PREFLIGHT_ENABLED=true` AND the yaml row `enabled: true`; both are off in what you pull).
- #368 `328a5d0` SYNC-248: counts a LegBot model decline apart from a failed piece.
Whole range vs your host commit: 19 files, +795 / -12. If Ramon's go meant ONLY #369's line, say so before pulling: pulling `f37d66f6` is the only fast-forward that contains #369, because #369 merged on top of the others.

My checks of #369 (merged tree = main + #369, scratch worktree, removed): no conflict; `test_sync_172_staggered_weekly_scrapes.py` + `test_sync_223_timing_entries_and_job_report.py` pass except the one known red test (`test_the_real_manifest_checkout_has_no_scraping_state_without_an_entry`, same on clean main); full suite 2 failed / 3,611 passed with the same 2 failures as main (that test and `test_trigger_legbot_analyze_bill_full::test_retry_failed_is_passed_through`); my mutation (tn set to Sunday) fails the layout test. Not verified by me: production, the schedule read after your pull, whether the SYNC-232 reload makes a restart unnecessary (your read).
