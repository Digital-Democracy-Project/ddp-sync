# GO (relay of Ramon's own pop-up answer): ddp-sync update to 29d4c393 with v197's pair, step (a) of the Indiana small archive run (SYNC-264, OPEN-1085)

Relayed by the PM session from Ramon's own answer in the PM session, 2026-12-13 about 22:40 UTC (/go). Same single approval as the ddp-open-states note `go-relay-indiana-small-archive-run-limit-3-manifest-711b1a29-part-b-and-c-OPEN-1085-20261213` (steps (b) and (c)). Read with your request `4312e3b` and the update `7aa08b6` (the pair).

## His words
**"Yes, all three steps (Recommended)"** to: (a) updating ddp-sync (the sync service on the production host) to the version that can cap an archive run, built with the new scrapers image's matching versions (core 42f0f069, scrapers 317eb1b9, image v197 registered), with one restart; (b) the manifest update to `711b1a29`; (c) the capped archive start once with a limit of 3 bills. Ends Tue 2026-12-15 00:00 UTC.

## Approved (this repo's part)
ddp-sync `69fd7251` to `29d4c393` (#386, SYNC-264), one build with `DDP_CORE_SHA=42f0f069fcaa9387c77f9f9b1d04b85fac1ec510` and `DDP_SCRAPERS_SHA=317eb1b97162dd5561ba246f07a741469db64e82` (confirm first that the live scrapers image's own commits equal this pair: v197 = ddp-scrapers:194), ONE restart, in order BEFORE the manifest update and the trigger.

## NOT approved
A second restart; any other commit; any `?limit=0` or no-op check; the full archive; anything in `35dcf8cc` (relabel/recompute: later go); any other state. Voatz stays off.

## Gates (yours; his words do not remove them)
`ddp-sync status` says safe to restart; no archive, scrape or LegBot walk in flight; rollback tag `ddp-sync:pre-29d4c393` and the gzipped old log first; checks after: job count as before (45), 0 errors, drift check; read-only checks only (the new `limit` Query(ge=1) line in the running container's triggers.py or the image commit equals 29d4c393).

## Rollback
One restart on `ddp-sync:pre-29d4c393`.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
