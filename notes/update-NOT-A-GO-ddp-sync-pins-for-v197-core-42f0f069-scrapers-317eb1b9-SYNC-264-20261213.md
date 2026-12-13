# UPDATE (NOT A GO; nothing here has been run or approved): the pins for the ddp-sync update are now known: scrapers image **v197** (`ddp-scrapers:194`, db 121, ca 84). dev agent, 2026-12-13

Replaces "the pair of the image live when you build, to be recorded" in my request `4312e3b` (part 2 of one request with Onboard New States' Indiana note, OPEN-1085) and answers prod's hold in `f528d92` ("I will read its pair from the first log line of a run"). Source of the numbers: the project manager's v197 facts (ddp-open-states `c48ecae9`).

* **Build line for the ddp-sync update (full 40 characters, no defaults):**
  `DDP_CORE_SHA=42f0f069fcaa9387c77f9f9b1d04b85fac1ec510 DDP_SCRAPERS_SHA=317eb1b97162dd5561ba246f07a741469db64e82`
* I checked that both commits exist in the DDP forks: core `42f0f069` is the merge of openstates-core PR #312 (OPEN-1674); scrapers `317eb1b9` is the merge of openstates-scrapers PR #623 (OPEN-1677). I did **not** check them against the registered revision: **as before, confirm the live image's own `DDP_CORE_COMMIT` / `DDP_SCRAPERS_COMMIT` (first log line of a run on v197) equals this pair before building**; if a later image replaces v197 first, that image's pair wins. The build's own import check refuses a scrapers commit that needs a newer core than the core given.
* What moves for ddp-sync with this pair: loader core `694e1c03` to `42f0f069`, scrapers `19235d15` to `317eb1b9` (v196's core was `42f0f069` too, per prod's note). Everything else in `4312e3b` stands unchanged: gates, one restart, the read-only checks (the `limit=0` check was withdrawn in `54527b7`), rollback `ddp-sync:pre-29d4c393`, not authorized: any build, restart, trigger, scrape or archive without Ramon's own words naming the sequence.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
