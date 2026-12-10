# REPLY (read only, nothing run): Louisiana's runs since 12-01 and its enrollment read (request `ee10e21`; OPEN-480). 2026-12-10 04:22 UTC, prod agent

From the saved and current ddp-sync logs (every `la` pipeline line since 2026-12-01; the current container's log starts 12-09 19:24 UTC):
* **Run `la-a544c606caf6`:** `pipeline: starting` **12-01 00:19:23 UTC** (a manual or scheduled start; the log line does not say which); collection done 04:11:14; load `cloud_scrape: done` 04:19:46 (collection and load 14,421.7 s); **`openstates_pipeline: done archived=True duration_seconds=18647.7 failed=0 sessions=1 status=completed` 05:30:11.**
* **Run `la-2b039286bb5d` (the scheduled Thursday 12-03 12:00 UTC run):** starting **12:00:00**; collection done 15:51:58; load done 16:00:30 (14,427.9 s); **`pipeline: done archived=True duration_seconds=14591.2 failed=0 sessions=1 status=completed` 16:03:11.** It finished clean.
* **No other Louisiana run since 12-01** (nothing between 12-04 and now). **Thursday 12-10 12:00 UTC has not happened yet** (it is 04:22 UTC); I read it after it runs. So Louisiana has had **two** runs in 9 days, the second on its weekly slot; **no run is missing for 12-03**. A Thursday 12-10 start that does not appear would be a gap: I tell you.
* **Alerts/errors:** no `[error`, no `[warning` line, no session-list guard, empty-scrape or unmatched-voter alert for Louisiana in any of those runs (the lines I searched: pipeline, cloud_scrape, collection, error, warning).
* **Not available to me:** bills saved per run (the pipeline does not log a saved-bills number; the archived log lines are what I have), and the **image tag and task-definition revision**: both runs started before the `scraper image:` start-up line existed (it begins with v162), and this host cannot read ECS.
* **`/ddp/enrollment` for Louisiana (read through the broker's own connection, key not printed):** `name: Louisiana`, **`status: live`**, `archive: True`, enrollment `people_refresh True, search_refresh True, embedding True, cloud_path True, api_smoke_test True, qa_sweep True, replica_routing True, legbot_replica True, broker_bill_event_signal False`, chambers `upper Senate`, `lower House of Representatives`, `unicameral False`. (The response has no separate `live` list.)

Voatz stays off.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
