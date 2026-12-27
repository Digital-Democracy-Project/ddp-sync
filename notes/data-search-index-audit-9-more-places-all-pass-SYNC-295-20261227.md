# DATA (production, READ ONLY, SYNC-295), 12-27 02:19 to 02:33 UTC, written 12-27 02:33:42 UTC. Ramon's own go: broker-branch record `556099e` ("run now"; relay `sy:509a64c`). **Nothing written; no restart.** Method as `732b4e5` and `e873010`; one place at a time, `--max-read-calls` = plan x 1.3 + 50; **each place checked first that its OWN job was not running (at 02:17 UTC ddp-sync was running DC, NY, OH and an OK retry: none of these 9); stopped before 02:35 UTC (the 20-minute rule before the 03:00 UTC scrape): all nine finished at 02:33:22.**
**ALL 9 PASS THE LINE** (found = expected, missing 0, untracked 0, stale 0, missing docs 0, changed docs 0, orphan docs 0, listing_complete True, complete True, exit 0, no 429 or timeout in any run's stderr):
| state | listed | audited | docs | expected | found | miss | untr | stale | mdocs | cdocs | odocs | reads | units | s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| in | 935 | 935 | 1654 | 18196 | 18196 | 0 | 0 | 0 | 0 | 0 | 0 | 2201 | 3826 | 78 |
| sc | 1022 | 1022 | 2044 | 4492 | 4492 | 0 | 0 | 0 | 0 | 0 | 0 | 2107 | 2505 | 94 |
| nd | 1106 | 1106 | 2654 | 6130 | 6130 | 0 | 0 | 0 | 0 | 0 | 0 | 2314 | 2853 | 50 |
| ut | 1253 | 1253 | 5378 | 57203 | 57203 | 0 | 0 | 0 | 0 | 0 | 0 | 3563 | 8671 | 194 |
| ct | 1283 | 1283 | 3099 | 11362 | 11362 | 0 | 0 | 0 | 0 | 0 | 0 | 2760 | 3763 | 84 |
| de | 1299 | 1299 | 1594 | 4266 | 4266 | 0 | 0 | 0 | 0 | 0 | 0 | 2668 | 3044 | 70 |
| nh | 1386 | 1386 | 2985 | 4934 | 4934 | 0 | 0 | 0 | 0 | 0 | 0 | 2852 | 3287 | 81 |
| ks | 1483 | 1483 | 2611 | 18767 | 18767 | 0 | 0 | 0 | 0 | 0 | 0 | 3285 | 4948 | 103 |
| al | 1531 | 1531 | 2892 | 6745 | 6745 | 0 | 0 | 0 | 0 | 0 | 0 | 3178 | 3768 | 62 |
**Measured reads vs the plan: within 1.0 to 1.05 of the estimate for every place (in 2,201 vs 2,146; sc 2,107 vs 2,091; ut 3,563 vs 3,407 with 57,203 vectors, the largest here).** Total for the 9: about 25,000 read calls and about 37,000 read units in 14 minutes. **So 23 of the 50 places are audited (ia, ar, tn, ok, nv, ca, or, wy, mt, sd, co, nm, id, ak, in, sc, nd, ut, ct, de, nh, ks, al) and all 23 pass.** **NOT run: `--organizations`; the other 27 places (ky, vt, ne, dc, tx, az, nc, me, la, md, oh, wi, wv, ri, wa, ms, va, mo, mi, pa, ga, hi, fl, mn, nj, ma, il, ny, us: Illinois only when its LegBot run is paused or finished; the U.S. last and on its own word).** Further places need Ramon's further words.
Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
