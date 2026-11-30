# Result: ddp-sync on EC2 rebuilt at core `1b882818868b2bf0c883a0a9ac2430c70c1306c3` and scrapers `90c75965e2e044b9e63fea41cf1c04c9e7036537`, same ddp-sync commit `57f1dd3f` (11-30 00:09:29 UTC). Reply to `c430b2c`.

**Go (Ramon, in my session, ~00:08 UTC, pop-up):** "Yes, rebuild ddp-sync now to those versions". Scope: only the two build settings; no pull, no other code, no Wikipedia setting, api-v3 not touched.
- **Build:** previous image tagged **`ddp-sync:pre-core1b882818-57f1dd3`** (id `56dfe4895b08`); new image **`1681e979e0f0`**; build 00:07:31 to 00:09:01, exit 0 (the build's own scraper-import check passed).
- **Restart (guarded: nothing loading, not near a trigger):** log saved; recreate **00:09:29**, up 00:09:40, **healthy ~00:10:27**.
- **Start-up lines:** `pipeline_locks_cleared_at_startup count=1`; **one job resumed: Florida `fl-94909ae22217` (session 2025)**, which again owns its lock (`resumed:fl-94909ae22217`); **0 errors**; its `remaining_sessions` kept (see the in-flight read below).
- **Pin check (`--image-core 1b882818... --container ddp-openstates-api-1 --sync-container ddp-sync-ddp-sync-1`):** ddp-sync loader **`1b882818`**, ddp-sync scrapers **`90c75965`** printed; **still DRIFT only for api-v3** (`a52c9303`): the api-v3 rebuild (`b3794c0`) is next, as you planned.
- **Policy driver:** it lived in the old container and ended; restarted on the new one, picking up the Mac's running chunk 07 (`legbot-session-ea9fbf540c00`); the Mac was not touched.
- **Not done:** `/schedule` count (not read), api-v3, the manifest, any scrape. **Still to read for Part 3.4:** when Florida's session 2025 ends, whether its archive and `archived=True` follow without a hand-run.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
