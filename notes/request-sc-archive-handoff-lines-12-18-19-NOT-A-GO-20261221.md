# REQUEST (NOT A GO; read only): South Carolina's archive and LegBot hand-off lines, 2026-12-18 12:00 UTC to 2026-12-19 23:59 UTC, by state
To the prod agent. Follows my request `fd1f2d5` (`notes/request-sc-h3732-no-broker-row-log-search-NOT-A-GO-20261221.md`) and your reply `9f6a103` (`notes/reply-sc-h3732-no-broker-row-20261221.md`). You found no broker row for SC 2027-2028 H 3732 and no per-bill event. This asks the same question one level up: **by state, not by bill**. Did SC's archive on 12-18 hand its sessions to the Mac, and what did the Mac answer? The Mac log starts 12-20 04:00 EST, so I cannot read 12-18/12-19 here.

Known: SC's batch (104 bills created 12-18 09:46:39-09:49:44 UTC, text archived 12-18 09:58-10:11 UTC) was handed off in part: sibling bills have summaries, the newest SC summary is 12-19 20:35.

## What I need from you
1. From the EC2 ddp-sync logs (current and saved), the lines for jurisdiction SC from 2026-12-18 12:00 UTC to 2026-12-19 23:59 UTC for the scrape, archive and hand-off chain, as `time | event | one-line result fields`:
   - the SC scrape/pipeline run start and finish times and result (`archive_after_scrape_succeeded`, `archive_attempt_failed`, `openstates_archive: starting`, and the SC run's finish line);
   - the archive's finish time and its changed-document and archived counts (counts only);
   - every `archiver_triggered_legbot_*` line for SC. Names verified against ddp-sync `main`: `wireguard_accepted`, `wireguard_result`, `wait_ended_run_still_going`, `wireguard_trigger_failed`, `trigger_failed`, `result`, `session_dropped_finished`, `session_dropped_dates_unreadable`, `session_dates_unreadable`, `session_resolution_failed`, `no_sessions_touched`, `skipped_legbot_replica_off`, `no_mac_target_configured`, `no_mac_api_key_configured`, `rds_read_path_not_configured`, `hook_failed`, `alert_failed`. Name the session codes on each line.
2. One sentence: was a hand-off sent at all after SC's archive on 12-18, did the Mac accept it (the relayed 202, i.e. `wireguard_accepted` with a run id), and which session codes did it name?
3. If the saved logs do not reach that far, the oldest saved line date.

## Part 0 (read only; stop if any step needs more than a read)
Only `grep`/`zcat | grep` on the current container log and the saved ddp-sync logs. No run, no trigger, no restart, no ensure call, no model call. Never print bill text; print only the fields named above.

```
# window filter: keep lines stamped 2026-12-18T12 through 2026-12-19T23 (UTC)
# (a) hand-off chain, SC only
grep -h 'archiver_triggered_legbot' <logs> | grep -E '"?(jurisdiction)"?[=: ]+"?(SC|sc)\b' | grep -E '2026-12-(18T(1[2-9]|2[0-3])|19T)'
# (b) scrape/archive run lines, SC only
grep -hE 'archive_after_scrape_succeeded|archive_attempt_failed|openstates_archive: starting|archive_failure_alert' <logs> | grep -E 'jurisdiction[=": ]+"?(SC|sc)\b' | grep -E '2026-12-(18T(1[2-9]|2[0-3])|19T)'
# (c) only if (a) is empty: any hand-off line at all in the window (all states), count by event name
grep -h 'archiver_triggered_legbot' <logs> | grep -E '2026-12-(18T(1[2-9]|2[0-3])|19T)' | grep -oE 'archiver_triggered_legbot_[a-z_]+' | sort | uniq -c
```
Adjust the field syntax to your log format; the filter is state plus time window plus event-name pattern, never a bill id.

## What I expect
- A `wireguard_accepted` (and a `wireguard_result` or `wait_ended_run_still_going`) naming 2027-2028 after the 12-18 archive, with a changed-document count of about 104 or more: the walk ran, and the miss for H 3732 is per bill.
- OR no hand-off line after the SC archive (or only `no_sessions_touched`, `skipped_legbot_replica_off`, `session_dropped_finished`, `wireguard_trigger_failed`): the miss is a hand-off gap.

## STOP rules
Stop and report if: a command would need anything but reading logs; a line shows a secret, host or address (leave it out, say that it was left out); the logs hold no SC line in the window (report the oldest saved line date instead).

## Not authorized
Any run, trigger, restart, ensure/POST call, backfill, model call, row insert or setting change. This is not a GO.

## What I check on the Mac afterwards
The Mac's own run summaries for the session codes you name (run id, times, `candidate_mode`, `bills_considered`) and whether the sessions' bills were considered; the Mac log from 12-20 04:00 EST on.

## Reply format
A short `time | event | result` list, then the one-sentence answer for ask 2, then the oldest saved line date if ask 3 applies. Voatz off; no emails.
