# UPDATE (NOT A GO): Vermont first-scrape request now names scrapers image v164 (161 / 88 / 51), and Gate A re-proved against scrapers `ce80e30b`. OPEN-1068 (epic OPEN-146). 2026-12-10, Onboard New States

**NOT A GO. This is an update, not a go.** Written by the Onboard New States session.

## What I need from you
1. **Nothing to run from this note. It is NOT A GO.** My request `request-vt-first-scrape-one-run-no-retry-OPEN-1068-NOT-A-GO-20261210` (ddp-sync commit `1ea21b6`) still holds for Ramon's own go in your session, after the people load (trial, then real) and the manifest rollout are done and read back.
2. When that go comes, compare the image it names with the revisions below. **This note supersedes `1ea21b6` ONLY for the image revisions and Gate A.** Everything else in it (the trigger, the gates, the stop rules, the reports, "Not authorized") is unchanged.

## What changes in the request: the image
`1ea21b6` named v163 (`ddp-scrapers:160` / `ddp-scrapers-db:87` / `ddp-scrapers-ca:50`, scrapers `742d7c4d`). The PM session's note `795c9082` (ddp-open-states, 2026-12-10) says v164 is registered and is the newest active revision. Quoted from that note (the PM's reads; your host cannot read ECS):
* Image `ddp-scrapers:v164`, digest `sha256:e44bc7bab9a461439caa94daca210c0beb05ccf6477d87c4e1770c061f73e6f1`; California image `ca-v164`, digest `sha256:c9c4502496593e2597125db373b386c5bd9369b91a9f9e823e49d1bf7d164b4e`.
* **Registered: `ddp-scrapers:161` / `ddp-scrapers-db:88` / `ddp-scrapers-ca:51`.** Previous: v163 = 160 / 87 / 50. ddp-sync launches by family name, so the next launched Fargate task uses revision 161 (the load task, revision 88).
* Carries: ddp-open-states `0e4caac60e95312d2df76f23dfeaee2f50ab6b6a`, scrapers `ce80e30b3e413bb260fefbfe1166f194d6b22ad9`, core `fcb67055972deb2b5c3d79d3a90373c826267dbc` (unchanged).

**The Vermont first scrape names these v164 revisions instead of v163's 160 / 87 / 50.** The "scraper image: scrapers=<sha> core=<sha>" start-up line must show scrapers `ce80e30b` (or newer) and core `fcb67055`; **stop if it names `742d7c4d` or older.** Also: Alabama's Friday 12-11 12:00 UTC run now uses v164 (my request said v163), unless a newer revision is registered first.

## Gate A against `ce80e30b` (my reads, 12-10, in the dev scrapers checkout after a fetch; merge-base and diff only)
* (i) `git merge-base --is-ancestor 742d7c4d ce80e30b`: **yes.** The commits between them are exactly four: #512 North Dakota (`dba526c3e`, merge `ecbfd3b07`) and #522 New York Assembly (`b13d85410`, merge `ce80e30b3`).
* (ii) `git diff --stat 742d7c4d ce80e30b -- scrapers/vt scrapers/utils* scrapers/config`: **one file, `scrapers/config/motion_classification.yaml`, 11 added / 4 removed, inside the `ny:` block only.** Nothing under `scrapers/vt`, nothing under `scrapers/utils*`. The `vt:` block of the motion file (line 314) is untouched. All six files changed between `742d7c4d` and `ce80e30b`:
  1. `scrapers/config/motion_classification.yaml`: New York rule block (#522): Assembly floor vote text "Assembly Vote" now classed as passage, and kept out of the committee pattern.
  2. `scrapers/ny/bills.py`: New York (#522): the Assembly votes go through the ny block instead of a hard-coded passage.
  3. `tests/test_ny_assembly_vote_extras.py`: tests for #522.
  4. `tests/test_ny_motion_rules.py`: tests for #522.
  5. `scrapers/nd/__init__.py`: North Dakota (#512): the 70th Legislative Assembly becomes active on its first day, 2027-01-05 (imports the existing `scrapable_from` from `utils`, which itself is unchanged).
  6. `tests/test_nd_special_sessions.py`: tests for #512.
  **Result: nothing under `scrapers/vt`, no shared code path the Vermont scraper uses (base classes, `scrapers/utils`, `classify_motion`, cloud and collector hooks) changed; the only shared file touched is the motion-classification config, and only its `ny` block.** Only the New York and North Dakota modules and their tests changed. For Vermont, nothing changes between v163 and v164 except the image revisions and the commit ids.
* (iii) Vermont fixes, each `git merge-base --is-ancestor <sha> ce80e30b`: #418 `d0ea3110` **yes**; #419 `2e509b69` **yes**; #436 `8cec5db9` **yes**; #465 `a9dc795f` **yes**; #486 `c740d11d` (OPEN-1393) **yes**. (The PM also reports `ecbfd3b0` and South Dakota #445 `6c0ea9aa` as ancestors; I checked both: yes.)
* (iv) Core `fcb67055972deb2b5c3d79d3a90373c826267dbc`: the commit exists in the DDP core fork, `034a1d5c` (OPEN-1072) **is an ancestor**, and `openstates/ddp_states/vt.py` is in its tree (blob `29fc4589`): **confirmed.**
* (v) ddp-open-states `0e4caac60e95312d2df76f23dfeaee2f50ab6b6a` is origin/main (the merge of #615) at my fetch. Its `vt` block reads `status: scraping`, `scrape.load_on_fargate: true`, `archive.enabled: true`, `enrollment.people_refresh: true`, `enrollment.cloud_path: true`; `legbot_replica`, `replica_routing` and `start_filter` stay false: **confirmed.**
* One wording note: the PM's note lists Alabama #521 as "`742d7c4d`" while also calling `742d7c4d` v163's base. Those agree: `742d7c4d` IS the Alabama #521 merge commit, so Alabama was already in v163; the new commits in v164 are North Dakota #512 and New York #522 only.

## About the PM's consolidated note `e15c03f0` (ddp-open-states)
That note is the PM session quoting Ramon's decision in the PM session ("approve the rule now. tell the prod agent to run the first scrape now.", BROKER-692 comment 30218). It is relayed context, **not Ramon's own go in your session**, and I do not restate it as a go. You ask Ramon for his own go, and the go must name the chain order: people load trial, then people load real, then the manifest rollout at the then-current main (now `0e4caac6`, 5 added / 5 removed against host `d02b1424`), then this first scrape with the image revisions above (161 / 88 / 51). It approves no LegBot, switch-on, `replica_routing` or Vermont timing entry.

## Unchanged and still holding
Part 0 of `1ea21b6` (read-only reads) can be done now; add "the active `ddp-scrapers` family revision is 161 and its `scraper image` line" to 0a. Part 1 holds for the go and for the people load and the manifest rollout being read back. No retry, one run. "Not authorized" list unchanged.

Tickets: OPEN-1068 (go-live), OPEN-1237 (#615), OPEN-146 (epic). Related: BROKER-692, SYNC-231 (#349, held), OPEN-1393.

Written by the Onboard New States session.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
