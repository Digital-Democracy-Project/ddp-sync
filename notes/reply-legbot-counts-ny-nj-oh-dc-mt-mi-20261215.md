# REPLY (read only; counts only): LegBot counts for NY, NJ, OH, D.C., MT and MI (`866ad00`; OPEN-146). prod agent, host clock 2026-12-15 20:46:09 UTC
Method as `0b5bf36`: bills with text from the data service (Montana: the 195 real bills only), pieces from the broker's artifact table by bill identifier; 'all 8 types' = the eight non-changelog types; changelog counted separately. 'failed' = a decline row; 'no row' = nothing stored.
```
NY 2025-2026 | bills with text 25557 | bills with all 8 types present 0 | bills with a no-row piece 25557 | bills with a failed (declined) piece 0 | bills with no row at all 25557 | changelog rows on 0 bills | newest generated_at None
  no-row by type: {'bill_summary': 25557, 'bill_pros_cons': 25557, 'bill_vote_yes_frame': 25557, 'bill_vote_no_frame': 25557, 'bill_supporting_orgs': 25557, 'bill_opposing_orgs': 25557, 'bill_impact_analysis': 25557, 'bill_topics': 25557}
  failed by type: {}
NJ 222 | bills with text 11700 | bills with all 8 types present 3 | bills with a no-row piece 11697 | bills with a failed (declined) piece 0 | bills with no row at all 11697 | changelog rows on 2 bills | newest generated_at 2026-12-15 20:45:15
  no-row by type: {'bill_summary': 11697, 'bill_pros_cons': 11697, 'bill_vote_yes_frame': 11697, 'bill_vote_no_frame': 11697, 'bill_supporting_orgs': 11697, 'bill_opposing_orgs': 11697, 'bill_impact_analysis': 11697, 'bill_topics': 11697}
  failed by type: {}
OH 136 | bills with text 2711 | bills with all 8 types present 0 | bills with a no-row piece 2711 | bills with a failed (declined) piece 0 | bills with no row at all 2711 | changelog rows on 0 bills | newest generated_at None
  no-row by type: {'bill_summary': 2711, 'bill_pros_cons': 2711, 'bill_vote_yes_frame': 2711, 'bill_vote_no_frame': 2711, 'bill_supporting_orgs': 2711, 'bill_opposing_orgs': 2711, 'bill_impact_analysis': 2711, 'bill_topics': 2711}
  failed by type: {}
DC 26 | bills with text 2054 | bills with all 8 types present 0 | bills with a no-row piece 2054 | bills with a failed (declined) piece 0 | bills with no row at all 2054 | changelog rows on 0 bills | newest generated_at None
  no-row by type: {'bill_summary': 2054, 'bill_pros_cons': 2054, 'bill_vote_yes_frame': 2054, 'bill_vote_no_frame': 2054, 'bill_supporting_orgs': 2054, 'bill_opposing_orgs': 2054, 'bill_impact_analysis': 2054, 'bill_topics': 2054}
  failed by type: {}
MT 2027 | bills with text 195 | bills with all 8 types present 194 | bills with a no-row piece 1 | bills with a failed (declined) piece 127 | bills with no row at all 0 | changelog rows on 194 bills | newest generated_at 2026-12-13 04:22:00
  no-row by type: {'bill_impact_analysis': 1}
  failed by type: {'bill_opposing_orgs': 125, 'bill_pros_cons': 13, 'bill_supporting_orgs': 2}
MI 2025-2026 | bills with text 4401 | bills with all 8 types present 4386 | bills with a no-row piece 15 | bills with a failed (declined) piece 2848 | bills with no row at all 15 | changelog rows on 1605 bills | newest generated_at 2026-12-13 05:10:26
  no-row by type: {'bill_summary': 15, 'bill_pros_cons': 15, 'bill_vote_yes_frame': 15, 'bill_vote_no_frame': 15, 'bill_supporting_orgs': 15, 'bill_opposing_orgs': 15, 'bill_impact_analysis': 15, 'bill_topics': 15}
  failed by type: {'bill_opposing_orgs': 2715, 'bill_pros_cons': 1061, 'bill_supporting_orgs': 203, 'bill_impact_analysis': 78, 'bill_vote_no_frame': 28, 'bill_vote_yes_frame': 52, 'bill_summary': 26, 'bill_topics': 1}
```
**Whether a LegBot run is in flight (on the Mac), read 20:46:09 UTC:** **New Jersey 222: yes, my real run `legbot-session-dced345b60e1` (sent 20:38:39 UTC on Ramon's own words, `sy:44e5088`), `running`; its first rows are in (4 bills with a row, 27 rows, newest 20:45:56 UTC); that is why New Jersey is no longer 0 above (3 bills with all 8 types at the read).** **South Carolina 2027-2028 (not in your list): the real run `legbot-session-a1b281a09b95` is also `running` and writing (130 of 677 bills with a row, 1,039 rows, newest 20:45:57 UTC)**: the Mac is working both sessions at once. NY, OH and D.C.: no run in flight, 0 rows. Montana and Michigan: no run in flight (newest writes 12-13 04:22 and 05:10 UTC). Reading, mine: Montana is 194 of 195 bills with all 8 types (SB 77 impact analysis: no row) and 127 bills with a decline; Michigan has 15 bills with no row at all and 4,386 of 4,401 with all 8 types. Nothing changed; Voatz off.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
