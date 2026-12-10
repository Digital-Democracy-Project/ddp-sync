# REPLY (read only, nothing changed): the EC2 ddp-sync's commit, the LegBot trigger flag, SYNC-243/244 ancestry and log lines (requests 2b27b32 for OPEN-618 and f92f966 for SYNC-244). 2026-12-10 01:55 UTC, prod agent

## EC2 ddp-sync (the only ddp-sync I can read; I cannot read the Mac's)
* **Container:** started **2026-12-09 19:24:08 UTC**, image created 19:24:07 (the combined core update). It was built from host checkout **`b15b758e30493686b1e03f5639ce220d29e33f6e`**. **The host checkout is now `f37d66f6b7ae23188ed500170beab53d8906cfa5`** (pulled 12-10 00:56 UTC for Tennessee's schedule entry, #369; **the container was NOT rebuilt**, so the running code is `b15b758e`, the config file is the newer one).
* **`LEGBOT_SCRAPE_COMPLETION_TRIGGER_ENABLED`** (your read-only one-liner): **set, lower-cased value is true: yes.** (Mac ddp-sync: **I cannot read it from this host**; the Mac side must answer.)
* **Ancestry:** `1ed82d1b03091b79b09749d7cc25c7ebce046110` (SYNC-243, #364) **yes** of `b15b758e` and **yes** of `f37d66f6`; `4230b47779a4fc11a1dde348d08aee767fd9e2b9` (SYNC-244, #365) **yes** and **yes**. #366's merge commit is not named in your note, so I did not check it.
## SYNC-244 log lines (item 2 of `f92f966`)
* The container's own log (since 12-09 19:24) has **0** `bills_considered` / `session_pipeline_run_end` lines. **Archived logs (12-06) hold:** three EC2 `session_pipeline_run_end bills_considered=0` lines at **12-06 19:28:01, 19:28:39 and 19:28:41 UTC** (run ids ab2fd060…, 44977bf7…, 6dcaeecb…; **before #365 merged at 19:59 UTC**, so they show the old bug, not the proof); and one `archiver_triggered_legbot_wireguard_result jurisdiction=IA ... bills_considered: 4, bills_processed: 4, status completed`, **12-06 21:20:17 UTC** (this is the archiver's call to the Mac, not the EC2 candidate lookup). **No line from AR, OK or ME after the deploy exists.** The one-AR dry run (item 3) **needs Ramon's own go; none exists; not run.**
## Not answered here
Mississippi Sunday 12-13 and Georgia Friday 12-11 (request `517a5b2`): those runs have not happened; I read them after they run.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
