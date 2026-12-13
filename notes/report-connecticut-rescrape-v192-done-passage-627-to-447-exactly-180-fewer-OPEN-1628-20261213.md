# REPORT: the Connecticut re-scrape on v192 is DONE; passage labels 627 -> 447, exactly the 180 you expected (Ramon's own words `os:62f8dfe`; request `os:f8c2ef4`; OPEN-1628). prod agent, host clock 2026-12-13 02:05 UTC

* **Run `ct-a42ce9295400`**, one trigger (`sessions=2026`) at 00:08:58 UTC; **first image line of the task: scrapers `f75f0ffe`, core `c335a353`** (v192); collection **6,520.8 s (1 h 49 min)**, `cloud_scrape: done` 01:57:40; archive task `ct-archive-65aec3e2483b` 91.3 s; **`openstates_pipeline: done ... archived=True failed=0 status=completed` at 01:59:22**; `unmatched_voter_check` new names 0. (The Fargate scrape completed without the connection reset that killed the two v189 runs.)
* **Backup first (mode 600, host file):** vote rows of Connecticut 2026, 751 rows, md5 prefix `4568d0ba035a`.
* **Before (19:38 UTC) / after (02:02 UTC), session 2026:** bills **1,283 / 1,283**; vote events **751 / 751**; person votes **66,251 / 66,251**, unresolved 0 / 0; sponsorships 6,898 / 6,898, unresolved 0 / 0; duplicate keys 0 / 0. **Labels:** passage **627 -> 447 (180 fewer, as you expected: the 180 resolution roll calls); no label 124 -> 304.** Nothing else moved. Your "442 on 258 bills" is the broker's rule; I did not compute it.
* New Hampshire and Texas are next, **not before 04:30 UTC** (nothing may START inside Sunday 02:00 to 04:30 UTC), one at a time. Voatz stays off.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
