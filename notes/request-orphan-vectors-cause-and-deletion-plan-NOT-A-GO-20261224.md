# REQUEST (NOT A GO; read-only asks; nothing to delete or run now): why 11 states have orphan search entries, and a deletion plan that holds until Ramon's own words

Written 2026-12-24 by the CAMS and LegBot upgrades session. Read-only work: code reading and counts on the Mac's database copy. Nothing was deleted, embedded, restarted or run against production. **What I need from you: only the numbered read-only asks near the end; the deletion parts HOLD until a go note names each state with Ramon's own words.**

## 0. What I read

- Production's ledger reads: ddp-sync `notes/ops-handoff` `91cafb3` (the 12-24 all-states read) and its correction `56a17fd`; the MA one-off: my request `d3e2920` and production's report `5c11a4a`; the cost and time numbers in `fe746f2` and `9ad2f16`.
- The code, on ddp-sync `main` (`0ebe779`): `_ledger_work`, `ledger_findings`, `embed_bill(max_orphans=)`, `_delete_document_vectors`, `run_ledger_embed`, the draft clean-up (SYNC-191); and, in the read-only api-v3 source, the ledger route and the one rule that picks a version's document (`document_choice.py`, `_archived_row_for`).
- The Mac's database copy (current to 12-24 03:57 UTC), SELECT only. I re-ran the ledger's own document pick for each state, with the same session limit the manifest gives that state (NH `2026`, SC `2027-2028`, NJ `222`), and the bill counts came out equal to production's "listed" for all 11 (AL 1,531; NH 1,386; SC 1,022; UT 1,249; US 40,094 not re-run; AZ 2,306; WA 3,730; MI 4,525; VA 4,484; NJ 11,760; AR 54).

## 1. Plain answer first

- An orphan is a stored search vector whose document is in this path's own version record but is no longer on api-v3's ledger list for that bill. It is not a vector that "does not exist in the database": the document row can still be in the table; the picker just no longer chooses it.
- **Four of the 11 states have a cause I can prove from the copy to the exact count; two more fit on the bill count but not on every document; five I cannot establish and I name the one production read that would settle each.**
  - **NH 1,148 / 1,148: proven.** The lead from State Specific Handling is right, with one correction: both documents are PDFs by their media type, not "pdf vs html". Before 12-22 each of these 1,148 versions had one document, the `pdf.aspx?...q=billVersion` row (created 12-10). The 12-22 widen-links save gave each version a second link, a `billText.aspx?...txtFormat=pdf` row (created 12-22 13:55). Same media type, so the rule is "last link address in sort order wins", and `billText` sorts after `pdf.aspx` for all 1,148. So the ledger now lists the `billText` document and the old `pdf.aspx` document's vectors are orphans. Replica: 1,148 documents in 1,148 bills, every one of them a `pdf.aspx` row created 12-10 whose version now also has a later `billText` row. The same number production printed.
  - **AL 2,867 / 1,507: proven.** The state's website moved to a new address. On 12-11 the scraper re-saved every version with the new address, so each version has an old row (created 11-16, old address) and a new row (12-11, new address); the version's link is now the new address, so the old row matches no version. Replica: exactly 2,867 documents created 11-16 whose address no longer matches a link, in 1,507 bills. (A further 56 old-address documents, created 11-15 and 8-15, are not in production's count: presumably never embedded.)
  - **SC 918 / 918: nearly proven (898 on the copy; 20 unexplained).** The bill versions were relabelled from "Filed" to the dated printing ("12/10/2026"), so the old "Filed" row (created 12-15/12-16) matches no version. Replica: 898 documents in 898 bills, all `Filed` rows whose version name is gone. The 20-document gap is not explained (the copy may differ from production by a few hours; or 20 more bills had a second relabel).
  - **WA 117 / 117: the pattern fits exactly, the "why" is unproven.** 117 versions (resolutions and memorials) each have two PDF rows with different addresses, both created in the same July archive run; the last address wins now. Exactly 117 documents in 117 bills lose. Why the other row was the one embedded is not visible in the copy.
  - **UT 631 / 310: bills fit exactly, documents fit approximately.** The 310 bills are the ones whose several "Comparison to Sub #n" PDFs share one version name and date; the picker keeps the last address. 633 versions have such a collision (production's 631 orphan documents, about one per collision); 1,124 losing rows exist in all, so only some were ever embedded. Mechanism for which row was embedded: unproven.
  - **AR 7 / 7: cause fits "document replaced under a new id", not provable from a copy.** Every one of the 7 bills has exactly one document and it is listed. All seven rows were created 12-20 21:02 to 21:03 (the only 7 documents created in that ten minutes in any state); the neighbouring AR batches (12-04, 12-08) have missing ids where these bills' earlier rows would have been. So the earlier row was deleted and a new row created, and the record still holds the old id.
  - **NJ 10 / 10, MI 89 / 37, VA 55 / 54, AZ 149 / 144, US 174 / 174: unknown.** The copy has candidates of the right kind (NJ: 9 changed addresses and 6 relabelled versions; MI: 82 changed addresses in 28 bills and 42 unmatched in 21; VA: 79 error rows; AZ: 1) but none matches production's numbers, and AZ and US show nothing of the right size at all. For these the ids recorded in the version record are needed (part 5, ask 2).
- **Nothing in these causes means data was lost or search is wrong.** An orphan only adds one stale chunk of an older copy of the same bill text to search. Ledger `missing 0, changed 0` says every current document is embedded.
- **One thing I ruled out by reading the code:** a document flagged "not a bill version" after embedding (`is_bill_version = false`) does NOT become an orphan: the ledger's pick does not read that flag. The "recompute after embedding" cause is not in play.
- **Known blind spots of the ledger count (not new):** a bill whose every document is gone from the list is not on the ledger and is not counted; bills outside a state's embedding session limit are not read (NH, SC, NJ, NY have such limits), so their orphans are neither counted nor deleted by this plan.

## 2. Counts per state (production's number; the copy's matching count; cause)

| state | orphan docs / bills (prod) | copy: matching documents / bills | cause | status |
|---|---|---|---|---|
| AL | 2,867 / 1,507 | 2,867 (created 11-16) / 1,507 | website address change, re-save under new addresses | proven |
| NH | 1,148 / 1,148 | 1,148 / 1,148 | 12-22 widen-links added a later-sorting PDF row | proven |
| SC | 918 / 918 | 898 / 898 | "Filed" relabelled to a dated printing | 20 unexplained |
| UT | 631 / 310 | 1,124 losing rows / 310 (633 colliding versions) | several comparison PDFs share one version | bills exact, mechanism unproven |
| US | 174 / 174 | none of the right size | unknown | prod read |
| AZ | 149 / 144 | none of the right size | unknown | prod read |
| WA | 117 / 117 | 117 / 117 | two PDF rows per version, last address wins | pattern exact, "why" unproven |
| MI | 89 / 37 | 124 / 49 (changed address or relabel) | unknown | prod read |
| VA | 55 / 54 | none of the right size | unknown | prod read |
| NJ | 10 / 10 | 15 (relabel or changed address) | unknown, likely relabel | prod read |
| AR | 7 / 7 | 0 (all 7 documents listed) | document replaced under a new id | prod read to confirm |
| NY | not read | 0 candidates of the kinds above | skipped by prod | ask 1 |

Totals production printed: 6,165 documents in 4,426 bills.

## 3. What the one-off does, and its safety (code read, not run)

- **How the ledger lists documents.** api-v3's ledger route lists, per bill, one document per bill version: of that version's rows that have non-blank text and are not error rows and whose address is one of the version's current links, the media type wins in this order: XML, OpenDocument, PDF, anything else; within a type, the last address in sort order. Two versions that resolve to one row list it once. Each document carries its row's `updated_at`. The ledger leaves out introduced drafts (Montana) and bills with no document.
- **What an orphan is in code.** `ledger_findings`: for each listed bill, a document id in this path's version record (`ddp:bill_version:<bill>`) that is not in the ledger's list for that bill. It reads only the record and the ledger; it never reads the search index.
- **Vector ids.** Text: `text:<bill id>:<document id>-chunk-<n>`; diff: `diff:<bill id>:<document id>-chunk-<n>`, for `n` below the chunk count the record holds.
- **What deletion can do.** The one deletion path is `embed_bill(..., max_orphans=N)`, called per bill: it deletes, by exact id from the record's chunk counts (never a prefix or a metadata scan), at most `N` recorded documents whose id api-v3's own bill detail does not return for ANY version of that bill; with no archived ids in the answer it deletes nothing; it re-reads the record first and skips a document another writer changed. It cannot delete a vector of a document that IS listed: the ids carry the document id, a listed document's id is by definition in the answer, and a listed document is never in the orphan list. It is stricter than the count (detail list, not ledger list), so it can delete fewer than the count, never more.
- **What turns it on.** Nothing a route can reach. The ledger-embed route hard-wires `delete_orphans=False`. The post-archive hook has a config switch `delete_orphans` (off) that would apply to EVERY state, up to 200 documents a run: not to be flipped. So the deletion is a reviewed one-off script in the ddp-sync container, exactly as for MA: `_fetch_and_embed(..., max_orphans=N)` per bill, with `N` set to that bill's orphan count taken from the same-moment read.
- **Guards that exist:** per-run cap 200 (hook only; the one-off needs its own cap per state equal to the dry run's count), the record re-read, the "empty answer deletes nothing" rule. **Guards that do NOT exist in the per-bill path and the one-off must add:** `listing_complete` must be True (the per-bill path never looks at it), no archive or embedding run in flight for the state, the trial must count exactly production's number, and any bill where the trial shows documents to embed above 0 stops the run (the same path would otherwise also embed a missing or changed document).
- **Dry run / trial.** The route's dry run (`max_usd=100`, no execute) does not see orphans (always 0). The trial is the MA way: the same loop with `max_orphans=0`: it deletes nothing and reports, per bill, `orphans_over_budget` = how many it sees. Counts must equal production's.
- **Cost and time.** Deleting costs nothing (no embedding). Time: production's all-51 read took about 44 minutes for the route dry runs (07:31 to 08:15 UTC) and 19 minutes for the orphan count (08:15 to 08:34 UTC). No measured rate exists for the per-bill read (each bill's detail is 150 to 380 KB); it is not known. Plan for AL (1,531 bills) as the longest and have the script print progress every 100 bills.
- **The MA precedent (`d3e2920`, `5c11a4a`):** three bills, one stale document each (duplicate rows); trial with `max_orphans=0` showed `orphans_over_budget 1` each; deletion with `max_orphans=1` one bill at a time: `orphans 1, raced 0, undone 0`; read-back `orphaned 0`, `listing_complete True`, listed unchanged. It deleted exactly three documents by exact id.

## 4. The deletion plan (parts HOLD until a go note names the state)

Nothing below starts without Ramon's own words at production, quoted in a go note that names the state.

Order, smallest first, each state its own go: **Part 1 AR (7), Part 2 NJ (10), Part 3 VA (55), Part 4 MI (89), Part 5 WA (117), Part 6 AZ (149), Part 7 US (174), Part 8 UT (631), Part 9 SC (918), Part 10 AL (2,867), Part 11 NH (1,148, last).**

Per state, the same steps:
1. **Gates (reads):** `ddp-sync status`: no scrape, archive, embedding or LegBot session walk for that state in flight and none due within 30 minutes; the code commit named; a fresh orphan count is exactly the number in section 2 and `listing_complete True` (else STOP).
2. **Trial that deletes nothing:** the loop with `max_orphans=0`; per bill `documents 0`, and the sum of `orphans_over_budget` equal to the section 2 number for documents and bills. Any other number, any `documents` above 0, or anything `undone`: STOP.
3. **Deletion:** the same loop with `max_orphans` = that bill's count, one bill at a time, a hard stop if the running total passes the state's number. First failure: stop, report, no retry.
4. **Post-check read:** orphan count 0 for the state; the route dry run still `missing 0, changed 0, listing_complete True`, listed unchanged; one other state's dry run untouched; nothing else changed (no config change, no restart).
5. **Rollback:** a deleted orphan vector cannot be restored from the index. It does not need to be: an orphan's document is not on the ledger, so it is not what search is meant to show. If a current document were deleted by mistake (the code cannot do this), the way back is the ledger-embed route for that state, which re-embeds a missing document. Cost: DE 1,594 documents cost $0.56 in 56 minutes (about $0.0004 and 2 seconds a document); HI 1 document $0.0009; MA 3 documents $0.005; the route's estimates for large re-embeds were $1.29 for CT's 2,667 documents and $16.64 for MN's 8,948 (production noted it did not reconcile that estimate with the old route's $2.16). No per-state cost for the 11 exists; for AL's roughly 2,900 documents the DE rate gives about $1, the MN rate about $5. Ramon's standing rule 12-21 (no cost caps on embeds) applies to such a re-embed; deletion itself costs nothing.
6. **NH specifically:** the 243 NH amendment documents that OPEN-1790 Part 2 will change are in bills that do not overlap the 1,148 orphan bills (checked on the copy: 0 of 243 in those bills), so the NH deletion does not depend on Part 2. Hold NH until last anyway so one read follows both: run Part 2's text save and its re-embed first, take a fresh read (it may show new orphans if the save replaces rows under new ids), then delete once. If Part 2 is not coming soon, NH can go on its own turn; its post-check must then read `missing 0` and `changed 243` unchanged (the 243 are not touched).
7. **Safety gate in plain words:** never delete when `listing_complete` is False; never in a window where an archive or an embedding for that state is running; never above the state's counted number; never a prefix; never a state not named in the go.

Expected size: 6,165 documents in 4,426 bills across 11 states; deleting about the same number of recorded chunk groups (vectors per document not known; production's record holds the chunk counts and can sum them in the trial). Time: unmeasured, see section 3; an AL run is the long one.

## 5. Asks of production (all READ ONLY, counts and ids only; none is a go)

1. **Add NEW YORK to the next orphan read** (it was skipped on 12-24 because its LegBot walk was in flight). Same two parts as `fe746f2` (route dry run `max_usd=100`, no execute; `_ledger_work(..., delete_orphans=True, persist_expiring=False)` count only), when no NY run or walk is in flight; print listed, missing, changed, orphaned bills/documents and `listing_complete`. My copy predicts 0 orphans for NY of the kinds found elsewhere.
2. **For the five unknown states (NJ, VA, AZ, US, MI), one state at a time, at most 5 bill ids each:** from that state's orphan bills print, per bill, the bill id, the document id(s) recorded in the version record that the ledger does not list, the recorded document ids the ledger does list, and the recorded `source_updated_at` of each (ids and timestamps only; no text, no addresses). Start with NJ (10 orphans). I match those document ids against the database copy to say whether each was deleted, relabelled, replaced or never matched.
3. **For AR (ids already printed in `91cafb3`):** the same print for the first 3 of the 7 bills: it confirms or refutes "replaced under a new id" (the recorded id should be one of the missing ids near the 12-04 and 12-08 AR batches).
4. **For WA and UT:** the same print for 3 bills each; it tells which of the two PDF rows was embedded (the one now losing) and fixes the "why".
5. **For SC:** the number of orphan documents whose bill's session is not `2027-2028` (my 20-document gap may be bills outside the embedding session limit that the count still saw, or the copy's timing).

## 6. Not authorized (stated plainly)

- Any deletion of any vector, orphan or record, in any state, including the three-document MA kind of one-off.
- Any embedding or re-embed, `execute=true`, any ledger-embed run, any model run.
- Flipping `knowledge_base_embedding.delete_orphans` or any other config.
- Any restart, `cams reload`, archive, scrape, backfill, LegBot or Voatz trigger, any email.
- Reading production data beyond the asks in section 5.

## 7. What is unverified

- That the copy equals production on 12-24 08:15 UTC (it is current to 03:57 UTC; SC differs by 20).
- The mechanism of WA and UT, and every cause for NJ, VA, AZ, US, MI and AR (need the recorded ids).
- NH's picker order if Part 2 replaces rows under new ids.
- Time of the per-bill deletion loop; vectors per state.
- The code was read at ddp-sync `main` `0ebe779`; production's running commit was not checked.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
