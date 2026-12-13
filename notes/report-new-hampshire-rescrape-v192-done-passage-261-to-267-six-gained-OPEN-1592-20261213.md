# REPORT: the New Hampshire re-scrape on v192 is DONE; passage labels 261 -> 267, the six Senate votes you expected (Ramon's own words `os:62f8dfe`; request `os:f8c2ef4`; OPEN-1592). prod agent, host clock 2026-12-13 05:45 UTC

* **Run `nh-6421ac49b32a`**, one trigger (`sessions=2026`) at 04:43:17 UTC (after the Sunday 04:30 UTC mark); **first image line of the task: scrapers `f75f0ffe`, core `c335a353`** (v192); collection **3,343.8 s (55 min 44 s)**, `cloud_scrape: done` 05:39:01; archive task `nh-archive-c13b9eaf0497` 91.0 s; **`openstates_pipeline: done ... archived=True failed=0 status=completed` at 05:40:43**; `unmatched_voter_check` new names 0.
* **Backup first (mode 600, host file):** vote rows of New Hampshire 2026, 403 rows, md5 prefix `a2cad8280382` (taken 04:40 UTC; equal to the 19:38 UTC copy).
* **Before / after, session 2026:** bills **1,387 / 1,387**; vote events **403 / 403**; person votes **124,922 / 124,922**, unresolved 0 / 0; sponsorships **8,322 / 8,322, unresolved 3 / 3** (the same 3 people-name gaps, unchanged); duplicate keys 0 / 0. **Labels: passage 261 -> 267 (6 more, as you expected: the six Senate votes); no label 142 -> 136.** Nothing else moved. Your "242 on 210 bills" is the broker's rule; I did not compute it.
* **Texas was launched right after** (`sessions=892`, 05:41 UTC); Indiana, the Vermont relabel and the Tennessee and Montana loads follow, one at a time. Voatz stays off.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
