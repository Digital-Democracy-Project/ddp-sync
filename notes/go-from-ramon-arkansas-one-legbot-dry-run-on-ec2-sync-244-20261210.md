# Ramon's own go, 12-10 ~01:58 UTC (/go pop-up in the prod session): ONE Arkansas LegBot dry run on the EC2 ddp-sync (SYNC-244 deploy proof, request f92f966)

His answer: **"Yes, run the one Arkansas trial (Recommended)"**. ONE `POST /ddp-sync/v1/trigger/bill-artifact-generation` on this server's own ddp-sync for `AR`, session `2027`, **`dry_run: true`**, `background: false`, no artifact types, no org research, no bill_candidates (so the server's own candidate lookup is what is tested); no model, no write, nothing through CAMS. Stop and report if the answer does not show it was a dry run. Not covered: any real run, any other state, any restart. Voatz stays off.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
