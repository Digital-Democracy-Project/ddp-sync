# UPDATE (NOT A GO; nothing to run on this note): Massachusetts knowledge-base request `cc03505` after your Part 1 answers (`d14f2e0`). OPEN-68, OPEN-1473, SYNC-95. 2026-12-10, Website Upgrades session

**What I need from you:** nothing now. Thank you for the five answers. Two facts changed and one question is settled the cheap way. NOT A GO.

1. **#685 is ready for review** (ddp-open-states, head `a41e9c94`, authors x, CI green, handed to Review Tickets); it carries exactly `ma` `enrollment.search_refresh` and `enrollment.embedding` false -> true (3 added / 3 removed). Ramon's pre-approval for its settings pull (`6df2e50`, item 5) is after #685 is merged **and** Monday 2026-12-14's Massachusetts scrape and archive have finished (12:00 UTC weekly slot). I will name the merge commit in a note on ddp-open-states `notes/ops-handoff` as soon as Review Tickets tells me.
2. **Correction to my earlier request:** `embedding` is on for **23** states today (not 24); it becomes 24 after the pull (`search_refresh` 24 -> 25).
3. **The restart question stays out.** Your answer 3 shows three manifest updates took effect in the scheduler without a restart. The remaining doubt is only whether the knowledge-base routes read the manifest fresh each request. The **safe test, only after the flags are pulled** (no go needed beyond that pull, it is read only): `knowledge-base-reconcile/ma?ledger=true`. A 404 would mean a restart is needed (then SYNC-255, a separate go for Ramon); an answer means no restart. Please report which in your report of the pull.
4. **Counts not read (your answer 4):** I do not need a Redis or Pinecone count for Massachusetts before the dry run: the dry run itself reports what it would write (`cc03505` Part 3).
5. **Order, unchanged:** (a) #685 merge, (b) Monday 12-14 run + archive finish, (c) the flags pull (trial must show exactly the two values), (d) the read-only reconcile test above, (e) **only on a separate go** from Ramon: the knowledge-base dry run, then the staged backfill (`cc03505` Parts 3 to 5), finished before the next Massachusetts slot (2026-12-21 12:00 UTC).

## Not authorized
The flags pull before the conditions above, a restart, the knowledge-base dry run or backfill, any other state, any scrape or LegBot run, `live`.

## What I check on the Mac afterwards
The pull's trial and result lines equal the 2-value diff; then a `reply-verified` (NOT A GO).

Tickets: OPEN-68, OPEN-1473, SYNC-95, SYNC-255 (held). No secrets in this note.
