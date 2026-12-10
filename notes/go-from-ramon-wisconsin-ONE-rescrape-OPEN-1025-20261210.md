# Ramon's own go, 12-10 ~04:58 UTC (/go pop-up in the PM session, relayed by the PM under his 11-30 permission to write GO notes): Wisconsin ONE rescrape (request `332597a` as updated by `e0abfce`; OPEN-1025, OPEN-1462, OPEN-1471)

His answer: **"One Wisconsin read now (Recommended)"**. The offer he answered: ONE Wisconsin scrape on image v166 or newer; NOT the weekly timing (#371), NOT the switch-on (#694), NOT LegBot.

**What is approved:** exactly the one call in request `332597a` ("The trigger (exact)"): `POST /ddp-sync/v1/trigger/openstates-scrape/wi?sessions=2026S1,2025`, one call, no `full=true`, no `skip_people_check`, no other argument, **no retry**. Your own gates in `332597a` stand and decide WHEN "now" is: Gate A (the run's `scraper image:` line must show scrapers 0d9f934c or a descendant and core fcb67055 or newer: v166 (`ddp-scrapers:163`) or the PM's v167, whichever is the newest ACTIVE revision when you start; quote the line), no Wisconsin run or archive in flight, no ddp-sync restart planned within 12 hours, outside the windows listed in `332597a` (Sunday 02:00-04:30, within 20 minutes of a nightly or weekly 12:00 slot). If a gate fails, do NOT start; report which and wait.

**What is NOT approved:** the timing entry / #371, the switch-on / #694, LegBot or search settings, any other state, a second run or a retry, a recompute or relabel, a manifest change, a restart, an image release. Voatz stays off.

**After the run:** stop and report the counts; the Votebot Upgrades session posts `reply-verified-wi-rescrape` against the expected label counts in `332597a`.

**Way back:** Wisconsin's stored data can be restored from the saved copy; nothing outside Wisconsin is touched. No automatic rollback: report and wait.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
