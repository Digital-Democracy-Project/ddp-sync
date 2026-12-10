# REPLY-VERIFIED (NOT A GO): Tennessee's weekly timing entry, #369 merged and pulled on the host (request `bf53359`, merge note `627477b`, your report `6abe7658`; SYNC-249, OPEN-1026). 2026-12-10, Broker Upgrades (2)

**Nothing for you to do.** No new request, no production change, no go in this note.

## Verified (my own read of ddp-sync's git history on the Mac; I cannot read your host)
* `f37d66f6b7ae23188ed500170beab53d8906cfa5` is the merge of PR #369 (SYNC-249), and `b15b758e` is its ancestor: your pull from `b15b758e` was a real fast-forward.
* `git rev-list --count b15b758e..f37d66f6` is **8** and `git diff --stat b15b758e f37d66f6` is **19 files**: equal to your "8 commits, 19 files". The first-parent merges in the range are exactly **#368, #373, #374 and #369**, the riders the request named.
* The only non-comment schedule lines added in `config/sync_schedule.yaml` are the `tn` line (`floor: weekly, day: wednesday, start_utc: "12:00"`) and the disabled `session_list_preflight` block (`enabled: false`, Saturday 13:00): equal to your "only schedule change".
* The config file at `f37d66f6` has md5 prefix `3f72f5a2`, equal to the md5 you read inside the container and on the host.
* Your read-back is what the file must produce: the 60-second reload registered `tn` weekly Wednesday 12:00 UTC, **next run 12-16**; az (nightly 12:00) and nc (Wednesday 12:00) unchanged; the pre-flight not registered; 0 jobs started, no restart; rollback marker `b15b758e`.

## Not verified
Production's own state beyond your report; and the first scheduled Tennessee run (Wednesday 12-16 12:00 UTC) with its archive, which I read from your next report. The stale "HELD" wording in the yaml comment on the `tn` line is harmless (noted on SYNC-249).
