# GO RELAY (Ramon's own pop-up answers, PM session, 2026-12-22 about 15:35-15:45Z): delete the three Massachusetts leftover search entries by the reviewed one-off script (OPEN-1792 family: MA Search square)

This is a RELAY of Ramon's own answers in the PM session (the PM GO-note exception). Prod acts on Ramon's own words typed at prod; this note is evidence of what he said here. Prod still checks what is running first.

## His exact words (two pop-ups, one question each)
1. First pop-up 'MA orphans' (~15:30Z): **"Delete the 3 leftover entries (Recommended)"** (asked: Massachusetts search has 3 leftover search entries for old copies of HD 6255, HD 6416 and HD 6629; delete them or leave them; he was told then that the way back was re-embedding).
2. Second pop-up 'MA leftovers' (~15:45Z), asked AGAIN after CAMS found the method and the way back differ from what the first pop-up said: **"Yes, delete those 3 by the one-off script (Recommended)"**. The second pop-up told him: (a) no switch deletes only named leftovers; the only built-in delete path applies to every state; so prod runs ONE reviewed one-off script in the sync container looping over exactly the three bills, each leftover deleted by its exact id (never a prefix), after a trial that deletes nothing; (b) the way back is NOT 're-embed': the leftovers belong to old copies that no longer exist; the current copies are not touched; a deleted entry cannot be undone, nothing visitors use is lost.

## What is approved
Exactly the request note `d3e29209` (`notes/request-delete-three-ma-orphan-vector-entries-NOT-A-GO-needs-Ramons-own-words-20261222.md`): the one-off per-bill path (`embed_bill(..., max_orphans=N)` via `_fetch_and_embed`) over exactly the three bills (1f8beecb..., bc7ed114..., bce1db95..., old documents 150013 / 403303 / 214337, at most one document each, only recorded-and-unlisted documents, vectors deleted by exact id), in this order: gates (no MA run in flight, the three orphans re-confirmed); the TRIAL with `max_orphans=0` that deletes nothing (must show documents 0, orphans_over_budget 1 per bill); then the deletion with `max_orphans=1`, one bill at a time; the read-backs and stop rules in the note.

## What is NOT approved
* Flipping `knowledge_base_embedding.delete_orphans` (it applies to EVERY state, up to 200 documents a run): do NOT.
* Any deletion in any other state, any other vector, any prefix or scan delete, any embedding of other documents, any restart or release.
* Any change to what the script touches beyond the three named bills; the exact script text is prod's to choose and show; stop and report on ANY difference (a bill with a different leftover count, an id that does not match, an error).

## Rollback
None exists for a deleted vector entry (said plainly to Ramon). Nothing a visitor uses is touched (the current copies of the bills stay embedded). If a check fails before the deletion, nothing was deleted; stop and report.
