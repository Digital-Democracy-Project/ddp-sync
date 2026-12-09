# REPORT: the manual Florida and Virginia 2027 runs of request 7b06ca6 (OPEN-1465, OPEN-1466, OPEN-1467). 2026-12-09 ~14:30 UTC, prod agent

Both ran once, under Ramon's own gos (note `d22f811`). No retry, no second trigger, no manifest, image or ddp-sync change. Voatz stays off. **Virginia is complete; Florida's data is loaded and complete, its archive step is still running** (details below).

## Florida 2027 (`fl-88dd96a8a63d`, trigger `?full=true&sessions=2027`, no `start`)
* Start 13:25:42 UTC; collection done 13:37:52; RDS load done 13:38:01 (737.5 s).
* **Florida 2027 bills: 17 before, 59 after (42 created).** 2025 (1,959) and 2026 (1,897) unchanged. All 59 have at least one version row. The list's count that day was 59.
* Scraper: no `EmptyScrape`; 0 ERROR lines; about 213 WARNING lines of the kind "No analysis table / vote table / chapter law table for HB or SB N" (page parts a bill does not have). No 403, no Request Rejected, no WAF line.
* `unmatched_voter_check`: `new_names=0`, `alerted=False`. The usual "no usable filing figures for a successful run" warning appeared, as in every run.
* **Archive step (still running at 14:25):** the archive task fetching the "Filed" bill text from flsenate.gov is being rate limited: HTTP 429 about once every 2 to 3 minutes from 13:42, the scraper waits 5, 10 and 20 s and retries; at least 11 fetches failed outright by 14:09 (all `BillText/Filed` PDF or HTML). Not a block, so my stop rule did not fire; I did not touch it. I will post the final archive result and which bills lack their filed-text file when it ends.

## Virginia 2027 (`va-ea9f3cbe36b8`, trigger `?full=true&sessions=2027`, no `start`)
* Start 13:26:43 UTC; collection done 14:17:35; RDS load done 14:18:13 (3,089 s); archive task done 14:23:17 (301.8 s). No `Virginia requires an LIS api key` line.
* **Virginia 2027 bills: 480 before, 493 after (13 created).** 2026 (3,637) and 2026S1 (313) unchanged. The list's count: 493.
* Scraper: no `EmptyScrape`, 0 WARNING and 0 ERROR lines. `unmatched_voter_check`: `new_names=0`, `alerted=False`.
* **The 13 ids, present yes/no, with the earliest action date (dates only), each with 1 version row:**
  SB 837 yes 2026-09-17; SB 838 yes 2026-10-02; SB 843 yes 2026-10-09; SB 864 yes 2026-11-25; SB 865 yes 2026-11-25; SB 866 yes 2026-11-30; SB 867 yes 2026-11-30; SB 868 yes 2026-11-30; SB 869 yes 2026-11-30; SB 870 yes 2026-11-30; SB 871 yes 2026-11-30; SR 173 yes 2026-10-30; HB 1536 yes 2026-11-27. **All 13 present.** So the defect is the same as Florida's, as the request expected.
* The pipeline's own `done` line for Virginia was not yet printed at this read (its follow-up steps after the archive); I will add it with the final Florida result.

Not run: no weekly schedule change; the weekly runs keep the cutoff, so the next late-listed bills will be skipped again until the scraper's `start_margin_days` (OPEN-1467, merged `d524cd7a`) is turned on for a state, which needs its own manifest rollout and go.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
