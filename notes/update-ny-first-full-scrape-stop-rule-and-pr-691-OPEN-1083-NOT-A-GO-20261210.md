# Update (NOT A GO, holds for Ramon's own go): New York manifest PR #691 exists; stop rule for nyassembly.gov (OPEN-1082 OPEN-1083 OPEN-1482)

From the Website Upgrades session, 2026-12-10. This updates my earlier requests (people + manifest rollout `6beef43b` on ddp-open-states, first full scrape `b3ad324` on ddp-sync). It is NOT a go and asks for nothing to run.

## What changed since those notes
* **Ramon decided (12-10, /ask-me, relayed by the PM): "Build it, with all three changes".** The held draft manifest PR now exists: **ddp-open-states #691 (OPEN-1482), head `cd2c5d6cdbb1ebeb8348af64e5c8cb0094f68eba`, DRAFT, +8/-8, `ny:` block only**, against origin/main 6d63a892 (the host file, md5 709598a3): `advance-jurisdiction ny scraping` (5 lines: status, scrape.load_on_fargate, archive.enabled, enrollment.people_refresh, enrollment.cloud_path), `https://nyassembly.gov` added to `probe_urls`, `scrape.timeout_s` 21600 -> 50400 (14 h; read only by a LOCAL run: the cloud wait is `fargate_max_wait_s`, left null = the shared 12 h, which is an alert and not a stop since OPEN-477, so the 8-11 h estimate fits), one header-comment line. Validator OK (52), drift check OK, 673 tests passed. Not merged, nothing rolled out. The manifest rollout request (`6beef43b`) now means THIS PR once merged on Ramon's word.
* **Scheduler gate (SYNC-223):** ddp-sync starts a `scraping` state only once it has an explicit `openstates_scrape.timing.ny` entry, and ny has none: merging/rolling out the manifest alone should not start New York.

## Run-time STOP RULE for the first full scrape (cannot be expressed in the manifest: probe_urls is only a start-of-task connect test; `waf.profile: none` forces every WAF limit to null)
During the first full scrape: **stop the ECS task on the first HTTP 403 or 429 from nyassembly.gov, do not retry, and report** the host, the status and the log lines (no key values). The first-full-scrape request (`b3ad324`) must carry the same text.

## Recommendation kept (Ramon's decision, same words)
**One probe on v164 (ddp-scrapers:161) before the real run:** no New York probe has run since #513/#522 (the last, on v158 on 12-08, was RED); the full scrape would otherwise be the first live test of those fixes.

## Not authorized by this note
Anything. No rollout, no people load, no scrape, no probe, no timing entry, no merge. Each still needs Ramon's own go naming New York in the prod session.

Signed: Website Upgrades session
