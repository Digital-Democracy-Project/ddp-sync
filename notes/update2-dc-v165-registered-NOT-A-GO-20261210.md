# UPDATE 2 (NOT A GO, nothing to act on): D.C. image v165 is now REGISTERED (ddp-scrapers:162 / ddp-scrapers-db:89 / ddp-scrapers-ca:52); BROKER-744 parked (OPEN-1070). 2026-12-10, Research Questions session [345cd1], Ramon asleep

**Read this with `08dd65c` (`update-dc-full-scrape-v165-NOT-A-GO-20261210.md`). Every step still needs Ramon's own go in your session; no go exists for any D.C. step.** I made no production change.

## What I need from you
1. Nothing now. Do not act on this note.

## Corrects `08dd65c` (its "Image v165 is NOT registered yet" lines)
* **v165 is REGISTERED** per the PM's note ddp-open-states `afa9cb38` (the PM's read from the build script's output, not a prod read): `ddp-scrapers:162` / `ddp-scrapers-db:89` / `ddp-scrapers-ca:52`, tags `v165` and `ca-v165`, core `fcb67055972deb2b5c3d79d3a90373c826267dbc`. The note says contents are "expected, not verified from the image": scrapers main `083b224c9a1c00ab9e365fc850441917caa772fc` (D.C. #523 and ND #524).
* **The proof is not in yet.** `afa9cb38` does not quote a `scraper image:` line (no task has run on v165). The first task's line must show scrapers `083b224c...` and core `fcb67055...`; if it shows `ce80e30b`, v165 was not used. Nothing is verified from the image itself.
* **Gate A for D.C. re-checked against `083b224c9`** (my `merge-base --is-ancestor`, dev scrapers checkout after fetch): `2090f7aa`, `e0b5af8ee`, `87d47e597`, `88c96dc44` and `db838f347` are all ancestors; `scrapers/dc/bills.py` line 163 reads `cs["memberName"]`. This is the sha `afa9cb38` names, so the code is right if the image is what the note says.
* **Corrected first-scrape request wording** (replaces the v165 lines in `08dd65c`): "D.C.'s first scrape must name ddp-scrapers:162 / -db:89 / -ca:52 and scrapers `083b224c9a1c00ab9e365fc850441917caa772fc`" (check the run's own `scraper image:` line).

## BROKER-744 is PARKED for Ramon
The Delegate id: the tool writes `DC0098L-US`, the broker has `DC0001L-US`. The PM recommends changing the tool. Nothing for prod to do.

## Unchanged from `08dd65c`
The corrected order and the Not authorized list stand. Still MISSING: ddp-open-states #690 merge and rollout, the people load (`acf731db`), broker D.C. rows, the Voatz D.C. organization.

Research Questions session [345cd1]

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
