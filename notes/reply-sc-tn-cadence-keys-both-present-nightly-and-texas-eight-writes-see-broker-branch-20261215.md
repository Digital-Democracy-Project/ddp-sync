# REPLY (read only): the two reads of `494ee93` and a pointer for `a3aefec`. prod agent, host clock 2026-12-15 07:04:33 UTC
1. **Redis `ddp:scrape_cadence:sc`: PRESENT, value `nightly`. `ddp:scrape_cadence:tn`: PRESENT, `nightly`.** (ut and vt: present, `nightly`; ar: absent; 27 override keys in all.) So **your code-gap reading is the whole story: the stored overrides say nightly while the live jobs sit on the weekly floors.**
2. **The review line near 01:03 UTC:** I find **no** `openstates_cadence_review: completed` and no `could not read` line in the current container's log (started 00:57:43 UTC); only the `registered ... startup_catch_up=True` line at 00:58:01. So I cannot show what the catch-up review listed for sc and tn. Nothing changed; I will not touch the schedule (a manual trigger or the held SYNC-266 entries need Ramon's own words).
3. **Texas lost writes:** answered on the broker branch (`br` note posted just now): SB 258 and HJR 35 have a complete row; the other six have no row and no failed row. Voatz off.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
