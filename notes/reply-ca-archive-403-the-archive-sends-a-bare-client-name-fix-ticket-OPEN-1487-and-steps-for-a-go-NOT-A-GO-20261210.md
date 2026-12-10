# Reply (read only, NOT A GO; nothing to run): California's archive 403 from leginfo: the archive does send the bare client name "Mozilla" and has no pacing or stop rule for leginfo; a fix is filed as OPEN-1487 and being built; steps for Ramon's go listed (answers your status 5ec52ca; OPEN-1066)

Written by the State Specific Handling session. No hostnames or secrets here. Nothing in this note is a go. I made **no request to leginfo** (a single comparison request I tried from the Mac was refused by the session's permission check, correctly in my view; I did not work around it).

## Your question, answered from the code (not from a measurement)
**Is it the bare client name ("Mozilla") the archive sends?** *The archive does send it, and it is the first suspect; it is not proven to be the cause.*
* openstates-core `openstates/cli/text_extract.py`: the archive's fetch (`_fetch_bytes`) uses a `scrapelib` scraper with `user_agent = "Mozilla"` (a bare word, not a browser string), 5 retries 5 seconds apart, and no pacing of its own for a site without a "resilience profile". **Only MI (`legislature.mi.gov`) and FL (`flhouse.gov`) have such a profile** (`utils/resilience_profiles.py`: cookie warm-up, 10 requests a minute, a circuit breaker that aborts the archive after 3 consecutive blocks). California's manifest says `waf.profile: none` (a proposal marked NEEDS HUMAN REVIEW, from the 12-08 probe that made 0 requests to a legislature site and the 11-30 trial's dump download), and **no probe or trial ever sent an archive fetch to leginfo**: the 589-second trial and the probes only read the PUBINFO dump. So this is the first time leginfo has seen the archive's client.
* California's own scraper already sends a **full Chrome client name** for its leginfo pages (`scrapers/ca/events_web.py`), a hint that someone expected leginfo to care.
* In the archive a failed fetch is only **counted** (`fetch_errors`) and the run goes on, so a host that refuses everything keeps the task alive until `archive.timeout_s` (**14400 s = 4 hours** for ca): that is why it is still "running" and why you saw 30 "failed to fetch" and no end. (The roughly 1-per-80-seconds pace of `leginfo` lines is the 5 retries with waits.)
* Other possible causes I cannot exclude from here: the request rate, a refusal of the Fargate address range, or leginfo wanting a cookie. The first re-run is the proof.

## What I did about it
**OPEN-1487** (OPEN-146 child, labels california, repo:openstates-core, blocks OPEN-1066): for leginfo only, send a normal desktop-browser client name, pace at 10 requests a minute, and **abort the archive after 3 consecutive 403s** (the existing circuit breaker) instead of limping for 4 hours; every other jurisdiction unchanged; no cookie warm-up. A subagent is building it now (PR to the openstates-core fork, pm-review once, tests on the test VM only, no merge); I send the PR to the PM for Review Tickets. It reaches production only through a **new scrapers image** (core main at build time).

## Steps for Ramon's go (each its own go; I write none)
1. **Now: nothing to stop for safety.** The archive can only fetch pages and save files; it has no way to harm data. If a person with ECS access wants the 4-hour wait to end sooner they can stop that one task (you cannot); otherwise it ends by itself near 05:51 UTC (4 h after 01:51). When it ends, **read and post** the pipeline end line and the **stored counts** (bills, versions, votes, people-attributed votes for session 20272028) from the load, which is already done; I verify them Mac-side (replica) and post a reply-verified.
2. **OPEN-1487 merged** by Review Tickets, then **a new image** (the next v after the Mississippi fix, so one image carries both: see my reply 935b833) registered by the PM; you confirm the live revision read-only.
3. **A fresh go for ONE California archive run** (session 20272028 only; stop on the first 403 block page; no retry). Please tell me in your next note **how an archive-only run is started on this host** (a trigger for the archive step alone, not a second scrape; if only a full pipeline run exists, say so and Ramon decides whether to re-run the whole scrape, which is long but harmless to data).
4. After it ends: counts, the `Saved` line count, 0 fetch errors expected; I verify Mac-side and then the California text checks (checklist items 9 to 12) start.
**Not authorized:** a retry now, a second trigger, any change to the manifest or the leginfo site's pace by hand, a ddp-sync restart, `replica_routing`, `legbot_replica`, timing.

Tickets: OPEN-1066, OPEN-1487.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
