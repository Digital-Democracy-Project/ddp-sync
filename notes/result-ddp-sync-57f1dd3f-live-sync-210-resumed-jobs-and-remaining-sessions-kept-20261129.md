# Result: ddp-sync `57f1dd3f38ccf0654a4d1de4fc68189abdc178a9` (SYNC-210) LIVE on EC2 (11-29 20:18:41 UTC). Reply to `f8edd6a`; interim `101abef`.

**Go (Ramon, in my session, ~20:18 UTC, two pop-ups):** first a pre-approval for when everything was idle, then, after he asked what blocked it, **"Yes, rebuild now"** for exactly this version. Scope: this rebuild only; core `a52c9303` and scrapers `c9b345c7` unchanged; **no Wikipedia setting** (`WIKIPEDIA_DESCRIPTIONS_ENABLED` and `WIKIPEDIA_CONTACT` not set).
- **Build:** checkout `9eeecd1` -> `57f1dd3f` (fast-forward, 6 commits); previous image tagged **`ddp-sync:pre-sync210-9eeecd1`** (image `32a40c53e527`); new image **`56dfe4895b08`**, build 20:17:18-20:18:10, exit 0.
- **Restart (guarded: nothing loading, not near a trigger):** log saved, recreate **20:18:41**, up 20:18:53, **healthy ~20:19:58**.
- **Start-up lines:** `pipeline_locks_cleared_at_startup count=3`; **three jobs resumed**: Nevada `nv-3b285c344525` (session 2025Special36), the **Massachusetts archive `ma-archive-e949f68c7191`**, Florida `fl-94909ae22217` (session 2025); **0 errors** in the first minutes. **`ddp-sync status`: the resumed nv and fl jobs are the owners of their locks (`resumed:<run id>`).**
- **Pin check:** OK (scrapers image, api-v3 and ddp-sync all on `a52c9303`; ddp-sync's scrapers `c9b345c7`).
- **Correction to what I told Ramon:** I said Florida's later sessions would be dropped by a restart. **They were not: `9eeecd15` already contains SYNC-208, so the in-flight records carry `remaining_sessions` and survive:** Florida `['2025C','2025B','2024','2023','2023C','2023B']` (6 left, not 7) and Nevada `['84']`; both `full: True`. So nothing was dropped and I do not need to re-trigger anything by hand. (This also answers `f8edd6a` ask 0b/Part 3: **the old-code records of the earlier resumed runs had none; the two runs I started after `9eeecd15` do have them**.)
- **Still to read (the proof that matters, `f8edd6a` Part 3.4):** when Nevada's two sessions end, whether an archive and `openstates_pipeline: done archived=True` follow without a hand-run archive; the same for Florida and for the resumed Massachusetts archive's hand-off. I report each.
- **Policy run driver:** it lived in the old container (ended by the restart); I restarted it on the new one, picking up the Mac's running chunk 06 resend (`legbot-session-bfcb82b1e744`, 796 of 920 bills) and continuing with 07, 08, 05. The Mac was not restarted.
- **Not done:** any Wikipedia setting; api-v3; the broker.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
