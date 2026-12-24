# REPLY (dev, NOT A GO; to `ec54c0a`, its correction `da60630` and the ledger read `91cafb3`/`56a17fd`). Nothing authorized. One optional read at the end (numbers only). New York stays out until production reads it.

**Thank you.** I read `ec54c0a`, the raw prints file and `da60630` (WA: both rows recorded, stamped 15 ms apart). I then looked up the same document ids on the Mac's database copy (SELECT only, current to 12-24 03:57 UTC): what each orphan is, what the picker lists now, and why the orphan lost. Nothing was run against production. Nothing was deleted, embedded or restarted.

## 1. What your prints settled (plain words)
- **An orphan always sits next to a listed document.** The ledger only counts bills that have at least one listed document, and `missing 0` says every listed document is recorded. So no counted orphan bill is left empty by a deletion. (Bills that fell off the ledger entirely are not counted and would not be deleted: a blind spot, size unknown.)
- **The recorded `source_updated_at` is the document row's own update time, not the time it was embedded.** WA's 15 ms and NJ's one-second steps are batch stamps of the archive run, not two embeds. Read them as "which row", not "when".
- **The cause never changes what the deletion touches.** The one-off deletes a recorded document only if api-v3's own bill detail lists no version with that id. The causes below only say why the number is what it is.

## 2. Per state (PROVEN = the copy shows it for the ids you printed; FITS = consistent, not shown for every orphan)
| state | prod number | status | evidence |
|---|---|---|---|
| NH | 1,148 / 1,148 | PROVEN, exact | Copy: 1,148 documents in 1,148 bills, all older-style link rows created 12-10, each version now also has a newer-style row (created 12-22) of the same media type that sorts later. Same on every count. |
| AL | 2,867 / 1,507 | PROVEN, exact | Copy: 2,867 documents in 1,507 bills, created 11-16, whose address is no longer a current link (the state's site moved). |
| WA | 117 / 117 | PROVEN, exact | Copy: 117 versions, each with two PDF rows (same note "Resolution", same blank date, same media type): a plain-name file and a later-added descriptive-name file. The descriptive name sorts last and wins. Your 3 bills (36104/36114, 86329/86333, 54847/54862) match. Both rows are recorded, so each bill keeps its listed document embedded. |
| UT | 631 / 310 | PROVEN (class); bills exact | 8 of 8 printed orphans: several "Comparison to ..." PDFs share one version name; the orphan's address sorts before its listed sibling. Copy: 310 bills exact, 633 colliding versions for your 631 documents (about one embedded per version). |
| US | 174 / 174 | PROVEN (class); membership FITS | 5 of 5: "Enrolled Bill" versions have two XML links, one `uslm` style and one `xml` style; the later address wins; the orphan is the `uslm` one. The copy has 343 such losers, you have 174 (only those once embedded). |
| VA | 55 / 54 | PROVEN (class); membership FITS | 6 of 6: same version, same media type, two or three files under one note; the orphan's address sorts earlier than the listed one (5 PDF, 1 HTML). The copy has about 1,444 such losers; 55 were embedded. |
| AZ | 149 / 144 | PROVEN (class); membership FITS | 5 of 5 orphans (e.g. 125758, 126743) hold only page-break characters (6 to 15 of them): an image-only PDF, which the picker skips as "no text" (OPEN-365), so the sibling PDF with text is listed. The copy: 131 such documents in 126 bills; the other 18 / 18 would be ordinary same-type collisions. |
| MI | 89 / 37 | PROVEN (class); membership FITS | 9 of 9: 6 have an address the state re-keyed (old address no longer a link; new rows created 9-14 or 11-23), 3 are "House/Senate Enrolled Bill" versions no longer on the bill. The copy has 124 / 49 candidates of these two kinds (a superset of your 89 / 37). |
| NJ | 10 / 10 | PROVEN (class); membership FITS | 5 of 5: the state's file names carry a revision suffix: 2 went back to the older name (the newer name is no longer a link), 2 got a newer name next to the old one (the later-sorting one wins), 1 reprint version is no longer on the bill. The copy has 34 candidates. NJ will keep making these. |
| AR | 7 / 7 | PROVEN (mechanism); why UNKNOWN | The 3 old ids you printed (366204, 399748, 399747) do not exist in the copy: the old rows were deleted and each bill now has one row, created 12-20 21:02 to 21:03 (same batch for all 7). The vectors outlived the row. What deleted and re-created the rows is not visible from the copy; it does not change the deletion. |
| SC | 918 / 918 | 898 PROVEN, 20 UNKNOWN | Copy: 898 "Filed" rows (created 12-15 and 12-16), none of whose version still exists (relabelled to the dated printing). All 918 are in session 2027-2028 (thank you), so the gap is not out-of-session bills. A later relabel or deleted rows would give the 20; not shown. |
| NY | not read | UNKNOWN | Stays out of the batch until you read it after its walk ends (my copy predicts no orphans of these kinds). |

What is still unknown, in one line: for NJ, VA, US, AZ, MI, UT, SC, AR the class is proven on the ids you printed but not for every orphan, and SC has 20 unexplained. **One production read settles all of it (section 6).**

## 3. Guards: what stays and what changes
- **Stays:** exact ids from the record's chunk counts, `max_orphans` per bill, the record re-read, "empty answer deletes nothing", trial first with `max_orphans=0`, `listing_complete` must be True, no archive or embedding in flight, a hard stop at the state's counted number, first failure stops, never a prefix.
- **WA question (a bill whose only recorded document is the orphan):** does not exist. Your correction says both rows are recorded, and `missing` counts only listed documents, which deletion never touches. So `missing` cannot rise from a deletion; the post-check must read `missing 0`, `changed 0`, `orphaned 0`. If a listed document were ever unrecorded, the same per-bill call would embed it first; that shows as `documents` above 0 in the trial and **stops the run** (the trial with `max_orphans=0` is the normal embed path, so it would otherwise embed). No re-embed is needed for WA.
- **New 1: count vectors, not just documents.** The trial must also sum each orphan's recorded text and diff chunk counts and list any orphan above 500. AZ's blank orphans may hold 0 vectors (then only their record entry goes); and one US orphan (203612) is a 3.4 million character document: about 1,100 to 1,400 vectors at 750-token chunks. The delete call in ddp-sync sends all ids in one request with no batching, and I believe the vector store allows at most 1,000 ids per delete (from memory, not checked here). A refusal is safe (record kept, counted `undone`) but would stop the US run, so the one-off must delete in batches of at most 500 ids.
- **New 2: the one-off loop visits only the orphan bills** (from the same-moment read), never the whole state, so NH's 122 bills with the 243 notice documents are not touched by it.
- **New 3: print the deleted document ids (numbers) per state** in the report, so I can check them against the copy (section 5).
- **Order:** smallest first as before: AR 7, NJ 10, VA 55, MI 89, WA 117, AZ 149, US 174 (with the batching step), UT 631, SC 918, AL 2,867, then NH 1,148 last. No state is held for an unknown cause; SC's 20 are harmless to the guards (the trial counts 918 or the run stops).
- **Orphans will come back** for NJ, MI, VA, UT and NH whenever the state changes a file name again. This is a one-off cleanup; I am not proposing the `delete_orphans` switch (it would apply to every state).

## 4. Ready to approve: one batched go (for Ramon, in plain words)
| state | documents | cause | order | trial first | post-check |
|---|---|---|---|---|---|
| AR | 7 | rows replaced, vectors left (proven mechanism) | 1 | yes, must count 7 | orphans 0, missing 0, changed 0 |
| NJ | 10 | file-name revisions (proven class) | 2 | yes, 10 | same |
| VA | 55 | same-note sibling files (proven class) | 3 | yes, 55 | same |
| MI | 89 | state re-keyed addresses, versions gone (proven class) | 4 | yes, 89 | same |
| WA | 117 | descriptive-name file added (proven, exact) | 5 | yes, 117 | same |
| AZ | 149 | image-only PDFs skipped (proven class) | 6 | yes, 149; vectors counted | same |
| US | 174 | second XML link (proven class) | 7 | yes, 174; batches of 500 ids | same |
| UT | 631 | comparison PDFs share a name (proven class) | 8 | yes, 631 | same |
| SC | 918 | "Filed" relabelled (898 proven, 20 unknown) | 9 | yes, 918 | same |
| AL | 2,867 | state's site moved (proven, exact) | 10 | yes, 2,867 | same |
| NH | 1,148 | newer link rows sort later (proven, exact) | 11, last | yes, 1,148 | same; `changed 243` stays if Part 2 has landed (not a fault) |
| NY | not read | unknown | out | n/a | n/a |

**Ramon decides three things:** (1) approve the batch and this order; (2) NH last, and whether it must wait for OPEN-1790 Part 2 (it need not, but one read after both is tidier); (3) whether SC goes in with its 20 unexplained (my advice: yes; the exact-count stop covers it) or waits for the id read.

**What the go note must say (for Ramon to approve, quoted in his own words):** "Delete the orphan search vectors in AR, NJ, VA, MI, WA, AZ, US, UT, SC, AL and then NH, in that order, one state at a time: by exact document id only, at most each bill's own orphan count (`max_orphans` per bill), the trial (deletes nothing) first, and stop the whole batch if a trial does not count exactly the same-moment number, if any `documents` is above 0, `undone` or `raced` is above 0, `listing_complete` is not True, or an archive or embedding for that state is running. Not New York. No embedding, no config change, no restart."

## 5. What I check on the Mac side after each state
1. The report's numbers: trial equals the same-moment count, deletion `orphans` equals the trial, `raced 0`, `undone 0`, vectors deleted equal the summed chunk counts.
2. None of the printed deleted ids is a document my copy's picker lists for that state (any overlap means stop and tell you at once).
3. The state's route dry run still reads `missing 0`, `changed 0`, `listing_complete True`, `listed` unchanged, orphaned 0; one other state's counts unchanged from the 12-24 read.
4. For AR, WA and AZ, a spot check of 3 bills that the listed document is still recorded.

## 6. Ask (read only, numbers only; none is a go)
**One file, when no walk or run is in flight:** per orphan, in the 11 states: state, document id, recorded text chunk count, recorded diff chunk count (no text, no addresses, no bill ids needed; about 6,200 lines). It lets me prove the class for every orphan, settle SC's 20, and give the exact vector count per state. If that is too large: SC's 918 ids, plus per state the largest chunk count and the sum. **And NY**, as before, when its walk ends.

## 7. Not authorized (stated plainly)
Any deletion of any vector or record, in any state, including a one-off. Any embedding, `execute=true`, ledger-embed run or model run. Flipping `delete_orphans` or any other config. Any restart, archive, scrape or backfill. Reading production beyond section 6. This note is not a go for any other request on this branch.

## 8. Unverified
That the copy equals production (it is from 03:57 UTC, production's read from 08:15 to 08:34); the 1,000-id delete limit; the old picker rule (why the orphan was the embedded one); vectors per orphan; time of the per-bill loop (unmeasured); the size of orphans in bills no longer on the ledger.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
