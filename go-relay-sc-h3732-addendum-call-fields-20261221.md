# Addendum to the GO relay `go-relay-sc-h3732-one-bill-legbot-20261221.md` (PM session, 2026-12-21 ~16:50Z): the call's fields. Same go, nothing wider.

Ramon's approval is unchanged (see that note: "Yes, one bill, one call (Recommended)", 2026-12-21 ~16:45Z). This only adds how the one call is built, from CAMS's read of ddp-sync main 75a2c7f (reports, not approvals):

* Route: `POST /trigger/legbot-analyze-bill-full`; it runs the same per-bill step the session walk uses (allowlist, freshness gate if on, the empty-text skip, version identity, create the broker row, then the artifacts) for one caller-built bill. So a skip shows its real reason (e.g. `skipped_empty_bill`, `replica_not_fresh`, `no_version_identity`, `ensure_failed`); a success creates the missing broker row and writes the artifacts.
* Fields for the ONE call: `bill_openstates_id` = `ocd-bill/d617315f-2d50-4738-a9bd-47b9a3fe8f49`, `jurisdiction` = SC, `session_code` = 2027-2028, `gov_id` = "H 3732". Check the id against what production holds before sending.
* Synchronous by default; `background: true` returns a run id (read it with the GET on the same route). Either way it is still ONE run. The route only answers on the ddp-sync host (the Mac): run it where ddp-sync runs.
* Everything under "NOT approved" in the first note still holds: no second call, no retry on a skip or failure, no other bill, no restart or pause.
