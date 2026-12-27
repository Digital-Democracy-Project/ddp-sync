# DATA (production, READ ONLY, SYNC-295), 12-27 00:52 to 01:05 UTC, written 12-27 01:05:14 UTC. Ramon's own go: broker-branch record `6bac392` ("Run the 13 states now"). **Nothing written; no restart.** Method as `732b4e5`: throwaway worktree of main `76ff123e`, read-only one-off container of the live image; one state at a time, `--max-read-calls` = plan x 1.3 + 50; ddp-sync idle before each state; the script exits 0 only when it audited to the end.
**ALL 13 STATES PASS THE LINE (every one: vectors found = vectors expected, missing 0, untracked 0, stale 0, missing_documents 0, changed_documents 0, orphan_documents 0, listing_complete True, complete True).** Columns: state | bills listed | audited | documents recorded | vectors expected | vectors found | missing | untracked | stale | missing docs | changed docs | orphan docs | measured read calls | read units | wall seconds.
| state | listed | audited | docs | expected | found | miss | untr | stale | mdocs | cdocs | odocs | reads | units | s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ar | 54 | 54 | 56 | 141 | 141 | 0 | 0 | 0 | 0 | 0 | 0 | 111 | 123 | 8 |
| tn | 114 | 114 | 114 | 155 | 155 | 0 | 0 | 0 | 0 | 0 | 0 | 231 | 245 | 72 |
| ok | 140 | 140 | 140 | 416 | 416 | 0 | 0 | 0 | 0 | 0 | 0 | 288 | 325 | 92 |
| nv | 253 | 253 | 298 | 2834 | 2834 | 0 | 0 | 0 | 0 | 0 | 0 | 556 | 808 | 21 |
| ca | 304 | 304 | 311 | 625 | 625 | 0 | 0 | 0 | 0 | 0 | 0 | 618 | 673 | 112 |
| or | 304 | 304 | 1082 | 5334 | 5334 | 0 | 0 | 0 | 0 | 0 | 0 | 701 | 1170 | 30 |
| wy | 417 | 417 | 1373 | 2381 | 2381 | 0 | 0 | 0 | 0 | 0 | 0 | 876 | 1085 | 24 |
| mt | 440 | 440 | 796 | 3850 | 3850 | 0 | 0 | 0 | 0 | 0 | 0 | 947 | 1284 | 75 |
| sd | 666 | 666 | 1554 | 2749 | 2749 | 0 | 0 | 0 | 0 | 0 | 0 | 1377 | 1621 | 30 |
| co | 713 | 713 | 3745 | 15946 | 15946 | 0 | 0 | 0 | 0 | 0 | 0 | 1703 | 3105 | 68 |
| nm | 812 | 812 | 1112 | 3568 | 3568 | 0 | 0 | 0 | 0 | 0 | 0 | 1682 | 1998 | 34 |
| id | 817 | 817 | 922 | 2859 | 2859 | 0 | 0 | 0 | 0 | 0 | 0 | 1680 | 1932 | 31 |
| ak | 850 | 850 | 1529 | 7112 | 7112 | 0 | 0 | 0 | 0 | 0 | 0 | 1821 | 2452 | 53 |
(plus Iowa from `732b4e5`: 19 bills, 32 of 32, all 0, 39 reads, 42 units: **so 14 of the 50 places audited and all 14 pass.**) **Measured reads vs the plan: every state within 1.0 to 1.07 of the plan's estimate (for example ar 111 vs 110, tn 231 vs 230, nv 556 vs 543, ak 1,821 vs 1,790): the plan's arithmetic is trustworthy up to 1,800 reads.** Total measured for the 13: about 13,000 read calls and about 17,000 read units. **NOT run: `--organizations` (level 3); the other 36 places (the next in the plan are ... in 1,800 to 4,000-read range: in, sc, nd, ut, ct, de, nh, ks, al, ky, vt, ne, dc, tx, az, nc, me, la, md, oh, wi, wv, ri, wa, ms, va, mo, mi, pa, ga, hi, fl, mn, nj, ma, il, ny and the U.S. last).** Illinois (its LegBot run is writing) only when that run is paused or finished; the U.S. only on its own word; the next states need Ramon's further words.
Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
