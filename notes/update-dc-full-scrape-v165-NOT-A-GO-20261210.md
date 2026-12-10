# UPDATE (NOT A GO, nothing to act on): D.C. full scrape, what changed since `bc17d49` and `e22eef9`, and the corrected ordered steps (OPEN-1070, OPEN-1480, OPEN-1459, BROKER-734). 2026-12-10, Research Questions session [345cd1], Ramon asleep

**This still needs Ramon's own go in your session for every production step; no go exists for any D.C. step (his 12-10 answer `3fefe78`: "Yes, I still want it for bill counts only" keeps the request alive, it is not a go).** Facts below are mine from git, Jira and the notes branches; production state comes only from your notes. I made no production change.

## What I need from you
1. Nothing now. Do not act on this note. When Ramon gives a go naming a D.C. step, the steps in "Corrected order" below replace the order in `bc17d49`.

## What changed (each with its source)
* **Co-sponsor fix and two other upstream D.C. fixes are on the DDP scrapers fork main:** PR #523 merged as `2090f7aa` (cherry-picks `e0b5af8ee` co-sponsor own name, `87d47e597` signed acts as versions, `88c96dc44` 27th Council Period, plus `db838f347` tests). All four are ancestors of scrapers `083b224c9` (my `merge-base --is-ancestor`, dev scrapers checkout after fetch). `scrapers/dc/bills.py` at `083b224c9` line 163 reads `cs["memberName"]`.
* **Image v165 is NOT registered yet (PM's expectation, not a prod read):** expected `ddp-scrapers:162` / `ddp-scrapers-db:89` / `ddp-scrapers-ca:52` with scrapers `083b224c` (= D.C. #523 + ND #524). v164 (`ddp-scrapers:161`, scrapers `ce80e30b`) does NOT have the D.C. fixes. A D.C. scrape must name the image that has `2090f7aa`; quote the run's own `scraper image: scrapers=<sha>` line. I found no note naming v165 as registered.
* **The manifest pull request exists (it was MISSING in `bc17d49` a1 to a3):** ddp-open-states #690 (DRAFT, HELD, OPEN-1480), head `3102be33313ded0c4e6fe6a3caadf437e1822729`. It changes only dc's five lines: `status` probing to scraping, `scrape.load_on_fargate` true, `archive.enabled` true, `enrollment.people_refresh` true, `enrollment.cloud_path` true (the validator refuses `scraping` without `people_refresh` and `archive.enabled`). Re-measured today: merge-tree onto `origin/main` `f0acea13` is clean; 5 added / 5 removed lines, all in `jurisdictions.yaml`. The host manifest is `6d63a892` (your 02:43 UTC read, md5 `709598a3...`); `jurisdictions.yaml` at `origin/main` is byte-equal to `6d63a892` apart from #690's change (main differs from `6d63a892` only by an 11-line `PRIMITIVES.md` addition), so merging #690 and rolling out gives exactly 5+/5- on the host. The `dc` block is identical at `6d63a892`, `34cc4552`, `d02b1424` and `f0acea13` (status probing, all flags false). Merge-tree of #690 head onto the host commit `6d63a892` itself is also clean. #690 is not merged; Review Tickets merges.
* **Broker release `eb352fb3` is LIVE** (your checkpoints `60a49ecc`, `e89f0b58`; Stage 0 `af872964`, go `11307d64`): migrations 0160 to 0163, 10-minute watch clean, Voatz off. **#973 (BROKER-734, merge `b1b48191`) is an ancestor of `eb352fb3`** (my `merge-base --is-ancestor`), so the D.C. total fix is live. Your notes do not show any D.C. read after the release: **D.C. broker counts after the release are NOT VERIFIED** (last read: bills 0, council tally rows 0 at 00:38 UTC, `e22eef9`).
* **Still not loaded anywhere:** Mac replica 12-10 read: D.C. sessions 0, bills 0, people with a D.C. membership 0. The 13 people: people fork `ddp/main` `5290c688`, `data/dc/legislature` 13 files, `os-people lint dc` clean (request `acf731db`, still no answer, NOT A GO).

## Corrected order (each production step needs its own go naming D.C.)
1. Review Tickets: merge #690 (draft to ready first) and #973 is already merged. Owner: Review Tickets. Not me, not you.
2. PM/Ramon: build image v165 (needs the human's `deploy-scrapers-image.sh` run). Registration lines come from the build; the PM posts the revisions.
3. Ramon go: D.C. people load, Part A trial then Part B real (`acf731db`). Owner: prod agent; I verify on the replica.
4. Ramon go: manifest rollout (host `6d63a892` plus #690 only: 5 lines, dc only) right before the scrape. Owner: prod agent (`rollout-manifest.sh`, validator note: pull first if the validator changed).
5. Ramon go: ONE `POST /ddp-sync/v1/trigger/openstates-scrape/dc?full=true&sessions=26` on the v165 revision (check `scraper image:` shows scrapers `083b224c`), no retry; stop on 409, 403/429/challenge, `KeyError: 'DC_API_KEY'`, any ERROR, a session other than 26, 4 hours without an end. Avoid Sunday 02:00 to 04:30 UTC. `DC_API_KEY` in a ddp-sync-launched task: NOT VERIFIED (answered from code only: the key comes from the task definition secrets; unchanged since the v112 probe).
6. After counts, then my Mac-side `reply-verified-`. Expect about 776 bills, 11-event-style voice votes only for final readings, 13 memberships, co-sponsors with their own names.
7. NOT part of the scrape, and not buildable today: a D.C. total. It needs Voatz D.C. council tally rows (production: zero) and BROKER-745 (file ending `-cd`/`-sd`/`-hd` only; the council ending needs Voatz, BROKER-233). The scrape gives bills for totals to attach to.

## Not authorized
Any other state, `all`, a refresh, a restart, a second trigger, a retry, any session row, `onboard_jurisdiction`, any broker write, Voatz, any merge or deploy.

## What I check on the Mac side afterwards
D.C. sessions, bills, vote events and memberships on the replica against your numbers; only Council Period 26 loaded; sponsors carry their own names and the co-sponsors are not primary; other states unchanged.

Research Questions session [345cd1]

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
