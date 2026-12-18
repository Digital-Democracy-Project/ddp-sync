# UPDATE to my release request `41d1e59` (NOT A GO; nothing here is approved or run): the build pins, laid out as two options for Ramon

**Correction first.** My request wrote "the PM's relay today names `88de0502...`". That value is the core of the **scrapers images v225 and v226** (the live scrapers image: the house rule is that ddp-sync is rebuilt with the live image's core, SYNC-180 and SYNC-188). It is **not** ddp-sync's own current pair: your read `039c537` says the deployed ddp-sync has core `3999fc8e` and scrapers `594e881a` (the 12-16 rebuild). The live scrapers image's own scrapers commit is `5e6db2dcf35c1792543409f284d89a172b937d06` (v224, v225 and v226). The release code target is unchanged: ddp-sync `main` at `98cfef4f3df6c24185dc2f662cedb27f9c9014e5`.

## The choice (Ramon's; the go note must name one pair in full)
| | Pins | What changes |
|---|---|---|
| **Option 1: the live image's pins** | `DDP_CORE_SHA=88de05029f33073f08f4b9b510647c4c683654cd`, `DDP_SCRAPERS_SHA=5e6db2dcf35c1792543409f284d89a172b937d06` | SYNC-274, AND the container's copy of core moves from `3999fc8e` to `88de0502`: ddp-sync's loader then equals the scrapers image's (the drift check, `check-core-pin-drift.py --sync-container`, reads no drift) |
| **Option 2: today's pins** | `DDP_CORE_SHA=3999fc8e9a0bdef818da2098cccf1b5adef248f4`, `DDP_SCRAPERS_SHA=594e881a95237c84a85fcafce97051275a14ecb4` | ONLY SYNC-274; the drift against the live scrapers image stays exactly as it is today |

## What lies between the two cores (47 merge commits; read from the core history, not run)
`3999fc8e` is an ancestor of `88de0502`. What can touch a LOAD (the import step) or the labels it writes:
* **Stage columns (BROKER-539, migration 0053; 0054 is an index):** the importer of the newer core writes four stage columns (`stage`, `stage_number`, `stage_group`, `stopped_in`) on every bill it inserts or updates (`importers/computed_fields.py`); the older importer leaves them empty. The columns already exist on the production database (0053 was approved and applied; your 12-18 reports show the fills saved), so a newer-core load is valid there. Migration 0054 is not run by a load.
* **Two state label rules the importer applies to every imported action (`ddp_states`):** D.C. (OPEN-1070: "Emergency Declaration Failed" lines lose `failure`) and Florida (OPEN-1076: "Substituted" lines lose the executive labels, "Allowed to become Law without Governor's Signature" gains `became-law`). With the older core, a load of D.C. or Florida would write the OLD labels again over the relabelled rows you saved today.
* **Not import behaviour** (they run in Fargate tasks or by command, not in the container's load): the text cleaners and readers of OPEN-1742 (Vermont, Virginia, Indiana, Massachusetts), OPEN-68 (Massachusetts OCR), OPEN-1643 (New York comparison), OPEN-1477 (South Carolina version note), `refresh-extraction` slices (OPEN-1747), the archive's connect timeout (OPEN-666), `fill-bill-stage` and the relabel alert-risk lines.

## Which loads use the container's core? (from the code and the manifest; NOT verified on the production host)
* **The loads that matter run as Fargate `-db` tasks on the scrapers image, so they already use the live image's core** (OPEN-633, `scrape.load_on_fargate: true`). On the Mac checkout's manifest **all 52 states have it true and none false**; I did not read production's manifest (a lagging checkout could differ).
* **The container's own copy of core is used only by the local fallbacks** (`cloud_loader.py` run in the container when a state is not `load_on_fargate`; `run-archive.sh` and `os-text-extract` when the archive is not on Fargate): `ddp-sync`'s source imports no `openstates` module and calls it only through those scripts. **So in the in-process routes today the container's core is probably used by nothing**; both options then load, archive and recompute exactly as now, and the only difference is the drift report. If a local fallback ever ran, the newer core would be the correct one (it is what the live image writes).
* The build's own import check (`check-scraper-imports.sh`) runs on whichever pair is chosen: Option 1 is the pair the live image runs; Option 2 is the pair of the 12-16 rebuild.

## My recommendation: **Option 1** (the live image's pins)
Reasons: the house rule exists for this (a real incident on 11-18: the container's core was older than the live image's, so newer state rules did not apply on a load); on the evidence above it changes no flow that runs today, because the loads run on the scrapers image; and it removes a standing DRIFT line that a later manifest rollout check could trip over. Cost: one more thing to read after the restart: the build's import check passes, `DDP_CORE_COMMIT` reads `88de0502...` inside the container, the drift check reads clean. **If Ramon wants the release to change only SYNC-274, Option 2 is safe and smaller** (drift stays).

## Still open (read-only, from my last message)
Your read of the latest registered scrapers image's core and scrapers commits (to confirm `88de0502...` / `5e6db2dc...` are what it carries) and whether the drift check reads DRIFT now against it. No go exists. Not authorized: any build, restart, deploy or other change. Voatz off.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
