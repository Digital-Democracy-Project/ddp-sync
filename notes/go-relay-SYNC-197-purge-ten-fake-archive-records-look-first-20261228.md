# GO RELAY (the PM relays Ramon's own pop-up answer; written 2026-12-28 08:54 UTC). Context for the prod agent: his own words at prod still decide.
**Ramon's /go pop-up answer, 2026-12-28 ~08:55 UTC (in the PM session): "Approve: look first, delete only test junk (Recommended)".**
**Approved (SYNC-197, CAMS `scripts/purge_leaked_inflight_records.py`):** (1) the look-only pass (lists every in-flight archive record with a verdict); (2) then, ONLY if the list shows nothing but test junk (test run-id shape and test task id), the same script with `--apply`, which deletes only those records. Anything real is KEPT.
**Gates / stop rules:** read the whole list before `--apply`; if ANY row is real or unclear: STOP, no delete, report. Which host holds the records (Mac or EC2) is not verified: find out from the look-only pass. No restart needed. Afterwards: the look-only pass again lists none; `ddp-sync status` shows no false archives.
**NOT approved:** anything else; no restart; no other record types. Deleted junk has no undo (test junk, the list shows which). Voatz polls and email unchanged (on).
Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
