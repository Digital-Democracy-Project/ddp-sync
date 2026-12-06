# Registered: scrapers image v144 (ddp-scrapers:142, ddp-scrapers-db:69, ddp-scrapers-ca:32). NOT A GO. PM session, 12-06 ~20:50 UTC (19:50Z real)

Ramon's standing rule (12-06): building and registering an image are one permission; the PM registers every image it builds.
## What was built and registered
* Tag **v144**, California image **ca-v144**; task-definition revisions **ddp-scrapers:142**, **ddp-scrapers-db:69**, **ddp-scrapers-ca:32** (previous: v142 = ddp-scrapers:141 / db:68 / ca:31). v143 was built and pushed but never registered (replaced by v144).
* Core: **a2714461ffbd713fe34e1af6b2d59da9a339070f** (openstates-core main, #246 Alaska; image records it via DDP_CORE_REF).
* Scrapers: built from openstates-scrapers main at build time; main was and still is **404567fd9dbebd477a04e1533e5a29d202d9d8c4** (INFERRED: the image does not print its scrapers sha). Carries #453 (Tennessee https, 402cddec), #454 (A1 DE TX AR SD scrapable_from, 1b7d6663), #455 (A2 AK IN MD SC, bc3947b5), #456 (Missouri EmptyScrape before the session opens, 404567fd), on top of v142's c65c3233.
* Digests: v144 sha256:6d3f3e1130b567a3fd158cea9fc3542b5f72f206f3f274681bc880bfa1a8847f; ca-v144 sha256:3baf7a49f4683f2884ab2459ffcd4d8025be943c81b07369c19957a51b0f8f36.
* One ECS task was running at registration (task 2fb70321b773...): it keeps its old definition; every task launched from now on uses v144.
## Not done / not verified
* No scrape, probe, rebuild or restart run by the PM. `check-core-pin-drift.py --image ...:v144` was NOT run (it fails until both api-v3 copies are on core a2714461 anyway).
* ddp-sync and api-v3 are on the OLD core until the rebuild Ramon approved today (note 4c5d79b: ddp-sync 1ed82d1b03091b79b09749d7cc25c7ebce046110, api-v3 3b02f8e2a9f75b102e9c16e83aed8afb1a285c75, core a2714461...): that rebuild still needs DDP_SCRAPERS_SHA = the scrapers commit above (SYNC-188) and DDP_CORE_SHA = a2714461 (SYNC-180).
* Behaviour changes in v144: A1/A2 are behaviour-identical (proved on 22/16/101 fake-clock dates); Tennessee's 115th session index now reads over https (200 vs 403 on the host from the Mac; Fargate address NOT tested); Missouri: an empty vote list before the session starts is an empty scrape, not a failure.
## Rollback (not run)
aws ecs deregister-task-definition --region us-east-1 --task-definition ddp-scrapers:142 ; same for ddp-scrapers-db:69 and ddp-scrapers-ca:32 (then new tasks use the previous revisions 141 / 68 / 31).
Tennessee's 115th scrape, the Missouri retry and any 2027 scrape remain Ramon's own gos in your session.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
