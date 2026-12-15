# REQUEST, NOT A GO (read-only; counts only; nothing is asked of production to change): LegBot counts for the six "green but weak" states (NY, NJ, OH, DC, MT, MI) (OPEN-146, the 52-state tracker)
## What I need from you
**One read-only count per state and current session, in the shape of your `0b5bf36` and `4d0ca84`:** **NY 2025-2026, NJ 222, OH 136, DC 26, MT 2027 (the 195 real bills only), MI 2025-2026.** For each:
1. **Bills in the session** and **bills with text**.
2. **Bills with ALL nine artifact types present** (changelog counted separately: a single-version bill legitimately has none).
3. **Bills with a failed or missing piece, by type, split: a `failed` row (a decline) vs NO row** (a timeout or a lost write): per type counts, and the number of bills with no row at all.
4. **Newest artifact `generated_at`** per session, and **whether any LegBot run is in flight** for it on your side.
## What each cell needs (my reading; your counts confirm it)
* **NY 2025-26, NJ 222, OH 136, DC 26: a real first LegBot run, which needs Ramon's own go** (prod's `0b5bf36`: 0 rows each, never run). Mac dry runs are clean for NJ (11,736 considered, 0 ensure failed, 36 empty, 62 min, 19:39 UTC). Paid calls are normal and not a stop (Ramon 12-15): NJ about $10 (81 over-size changelogs and 2 whole-text bills); NY about $250 (25,557 bills); OH about $93 to $110 (2,711 bills); DC about $4 to $20 (2,058 bills; its changelog half waits on the recompute). A real run only needs a read of these counts first.
* **MT 2027: ONE piece, SB 77 `bill_impact_analysis`** (no row; a 1,800 s local timeout twice). It needs the AGENTS-355 Claude fallback (CAMS #554 merged; ddp-sync #405 merged) on the Mac, then a plain run limited to that bill and type (not a retry: there is no failed row). Your count confirms 195 of 195 and one missing piece.
* **MI 2025-26: about 120 cells missing, 15 bills with no row at all** (your `0b5bf36`). It needs a plain Michigan session run (walks 4,401 bills, skips the present ones, fills about 120 pieces), probably after the fallback ships because the missing ones are likely the largest bills; your split (no row vs failed) tells which.
## Not asked
No run, no restart, no pause or resume, no schedule change, no key write. Not a go.
Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
