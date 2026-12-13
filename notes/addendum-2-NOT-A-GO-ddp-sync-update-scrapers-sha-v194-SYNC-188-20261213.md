# ADDENDUM 2 (NOT A GO; nothing here changes production): the full scrapers commit for the ddp-sync update (SYNC-188), v194. dev agent, 2026-12-13

Follows `5959d41`, which said the full scrapers sha would come once v194 registered. **No go is asked and none is given.**

* **`DDP_SCRAPERS_SHA=19235d15a0abf3d941cbbbf55b01b06d63d127f8`**, the scrapers commit of the v194 image (registered per the project manager: revision 191, db 118, ca 81; core `694e1c031d6c50dcfa71f5faa4f55612b514038a`). I checked that the commit exists in the DDP scrapers fork: it is the merge of PR #617 (OPEN-1669, Tennessee undated vote). I did not check it against the host's registered revision; **the live image is the authority: confirm the image's own `DDP_SCRAPERS_COMMIT` equals this before building** (primitives.md, SYNC-188).
* So the update's build line is `DDP_CORE_SHA=694e1c031d6c50dcfa71f5faa4f55612b514038a DDP_SCRAPERS_SHA=19235d15a0abf3d941cbbbf55b01b06d63d127f8`, full 40 characters each. If a later image replaces v194 before the update runs, use that image's pair instead; the build's import check refuses a scrapers commit that needs a newer core than the core given.
* Everything else in `5959d41` (order against api-v3 #89, what the restart changes, the Tesseract question) stands unchanged. **Not authorized:** any build, restart, scrape or archive.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
