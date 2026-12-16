# GO relay (the owner's own words, relayed by the PM session): the ddp-sync loader rebuild at core f7d626db with scrapers fa591f68

Relayed by the PM session, 2026-12-16 05:53Z, under the PM's GO-note exception.

**His words (his /go pop-up in the PM session, today):** "PRODUCTION: Update the shared core library on the website's data service and the data loader, so the Massachusetts PDF fix can be used" (the core update of ddp-open-states `d07c2233` + pair note and of this branch's `d4fb111` + CAMS's newer pair note, to core **f7d626dbaec27cb840b03870cf6b3be569701eb0** with scrapers **fa591f68c0e974552cdc575a927b25edf1e5070f**: (a) EC2 api-v3, (b) the Mac copy by Ramon's hand, (c) the data loader rebuilt and restarted by the production agent, (d) the PM builds v213, (e) a trial re-read of Massachusetts's failed PDFs). His answer: **"Approve parts (a) to (e) (Recommended)"**.
**Approved on THIS branch:** part (c): the ddp-sync loader rebuild + ONE restart at that pair, in the order api-v3 first, then this, then v213 (the PM builds v213 only after the production agent reads this back). The ddp-sync code commit named in CAMS's note (66bab5d1; #407 NH slot stays OUT). All gates and the wait rule apply (nothing in flight, 6 minutes after the restart; a quiet window: the notes name Sunday 12-20 from 02:00 UTC); no automatic rollback; Voatz OFF.
**Not approved:** the Mac's ddp-sync copy (still not touched: it needs #405/#406 and the CAMS reload later), any other change, #407.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
