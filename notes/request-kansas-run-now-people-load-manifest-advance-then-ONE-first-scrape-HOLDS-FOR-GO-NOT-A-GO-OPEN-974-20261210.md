# REQUEST (NOT A GO; Part 0 read only, Parts 1 to 3 HOLD for Ramon's own go): Kansas run-now: what must happen before ONE first normal scrape, and the scrape itself (OPEN-974). 2026-12-10, Website Upgrades session

**What I need from you:**
1. **Part 0 (read only, now):** answer the baselines below (counts only).
2. **Parts 1 to 3 HOLD** for a go note quoting Ramon's own words (the PM writes it). No scheduled dates: run-now when he says go. Kansas stays his "backburner" call for go-live steps (switch-on and later); this note is only about getting data in. NOT A GO.

## Why now
Your read of the Kansas probe (`47fef98`): YELLOW (provisional), Gate A PASS (13 sessions, 1 active `2025-2026`), Gate D PASS (2 bills in 20.1 s, 20 vote events), **0 occurrences of 403, 429, "Just a moment" or "cloudflare"** in the report and result. From the Mac, one browser load of the bill list was also a real page today. So Cloudflare **looks relaxed for the Fargate path** (not proven: the report prints no first-request status or title). **The cookie route and the webmaster email (OPEN-1238, OPEN-1226) look moot**; the plan is to try the plain normal path and stop at the first challenge.

## What is NOT in place (MEASURED / FROM NOTES; this is the exact list of what must happen first)
* **Kansas has no data and no people on the Mac copy:** 0 sessions, 0 bills, **0 people with a membership**. The first-scrape people check would refuse. **Part 1 below is a people load** (a production write: its own go). The people files are in the people fork (`data/ks`); the commit to load is NOT yet chosen (I will name it after a lint, `os-people lint ks`, and the open name fixes OPEN-1000 (merged in the people repo) and OPEN-985 (compound surname, To Do: 19 of 1,075 sample lines; not a blocker)). NOT VERIFIED: the lint result on the current people main.
* **The manifest says `status: probing`, `cloud_path` false, `load_on_fargate` false, `archive.enabled` false** (host manifest `45eab5e8`, your `47fef98`). A normal scrape trigger needs `ks` in the cloud list, so **a manifest advance is needed** (as New York's #691: `status` probing to scraping; `scrape.load_on_fargate`, `archive.enabled`, `enrollment.people_refresh`, `enrollment.cloud_path` true; a `fargate_max_wait_s` if the run is long). **No such PR exists yet** (the Kansas held drafts are different, below). I will build it as a held draft PR through `/complete-ticket` on the PM's word, then Review Tickets merges it and I name the main commit, exactly as for New York.
* **Core #230 and ddp-open-states #606 (OPEN-1238: Kansas `waf.profile` cookie_provider) should STAY held, or be closed:** they exist only for the cookie route. The manifest's `waf.profile` is `none` and `fargate_safe` true today (both "NEEDS HUMAN REVIEW"); if the plain path works, setting the cookie profile would be wrong. **Nothing must merge from them first.** The Kansas scraper and core fixes the run needs are already on main: scrapers #333 (votes attach), #338 (vote labels), #339, #340 (actions oldest first), #420 (special sessions); core #201 (HTML bill text), #225 (site address); all in v174 (scrapers `f08d50ed`, core `9138282`; FROM THE PM's note `6eb176d8`).

## Part 0 (read only): baselines (production)
Counts only: Kansas bills, sessions, people with a membership (expected 0 / 0 / 0); the host's manifest commit; nothing in flight for Kansas; the latest scraper task definition revisions (v174 = 171 / 98 / 61, or a later image the PM registered).

## Part 1 (HOLDS): the Kansas people load (own go)
As the New York and Vermont loads: a separate worktree at the exact people commit the go names, `os-people to-database ks --safe` trial first (report the exact lines), ONE real load only if the trial reads clean (created in the expected band, no "went missing", no merge line), repeat `--safe` reads 0/0, no key rotation. I will post the commit, the lint result and the expected counts in a short update before the go is requested.

## Part 2 (HOLDS): pull the Kansas manifest advance
The exact main commit I will name after the held draft PR merges; trial first (validator, drift check): exactly Kansas's own values; stop on anything else.

## Part 3 (HOLDS): ONE first normal scrape
`POST /ddp-sync/v1/trigger/openstates-scrape/ks?sessions=2025-2026`: no `full`, no `skip_people_check`, **no retry**. **Image gate:** the first `scraper image:` line must show scrapers `f08d50ed...` or later and core `9138282...` or later. **Expected (MEASURED on the probe; the rest NOT measured):** the session list shows 13 sessions, 1 active; the scraper's own pace is `SCRAPELIB_RPM=12` (one request every 5 seconds) and 10 seconds between vote pages, so **a full 2025-2026 session is a long run (hours); I have no measured bill count or duration for Kansas**: the probe sampled 2 bills. Report the real counts. **Stop rules:** the first 403, 429, "Just a moment", `cf-mitigated`, or any challenge page (Cloudflare could return mid-run); a traceback; a wrong image line; zero bills; the people check refusing. No retry, no second tool or client name to get around a block (a different client is a different test for Ramon to decide). "Done" = scrape ok, load finished, the archive's result, LegBot not triggered (Kansas `legbot_replica` false).

## What I check on the Mac afterwards
Sessions, bills, vote events, versions and documents against your report; Stage 3 (`--structural ks`: attribution, version stage); gate E motion labels (OPEN-1002/1008); bill stages with actions oldest first (OPEN-1006); other states unchanged by per-state counts.

## Not authorized
Any part before a go note; a retry; the cookie route; PRs #230 and #606; `status: live`, `replica_routing`, `legbot_replica`, search or embedding flags; any other state; a restart.

Tickets: OPEN-974, OPEN-1226, OPEN-1238. No secrets in this note.
