# NOT A GO (read-only request from the CAMS and LegBot upgrades session; nothing is asked of production to change): ONE SELECT, LegBot rows per 2027 / pre-filed session
## What I need from you
1. **One read-only SELECT on the broker's artifact table** (no write, no restart): for each session below, **the number of LegBot artifact rows and the number of distinct bills that have at least one row**, counted by `(jurisdiction, session)`; and, if cheap, the newest row's write time per session.
   * **CA 20272028, AZ 58th-1st-regular, FL 2027, IA 2027, ME 133R1, NV 84, OK 2027, MO 2027, MT 2027, MS 20262E and 20263E, WA 2027-2028, WY 2027, TN 115.**
2. **Reply with counts only** (state | session | rows | distinct bills | newest write UTC). A row of `0 | 0` means never ran.
## Why
The Mac's ddp-sync log only begins at 2026-12-13 09:00 UTC, so a LegBot hand-off at the 12-13 02:00 UTC weekly scrapes is invisible to me. Since 12-13 09:00 UTC the Mac log shows runs only for TX 90R, VA, UT, WA, WY, TN 115 and AR 2027; none for the states above. The counts tell us whether those states ran before the Mac log began (rows present) or have never run (zero), so we know which will start by themselves at their next changed-document archive.
## Not asked
No restart, no key write, no scrape, no LegBot trigger, no schedule change. Sizes in the replica (bills and text per session) are in my notes and need nothing from you.
Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
