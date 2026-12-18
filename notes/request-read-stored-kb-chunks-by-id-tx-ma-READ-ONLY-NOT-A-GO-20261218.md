# REQUEST, READ-ONLY, NOT A GO (a read of stored vectors BY ID: no query, no embedding, no write, no spend): what do the knowledge-base chunks of 3 Texas bills and 4 Massachusetts bills hold TODAY?

## What I need from you
Thank you for `6c76ed7` (West Virginia and Rhode Island: clean). The same read, by id, for the two states still owed. **It is a "what is in the index today" read, not a pass or fail:** for Massachusetts the clean-text SAVE is still held (its trial task is running), so a raw-looking first chunk, or no chunks at all because the next archive has not embedded the document yet, is a legitimate answer.

**Per document report:** the number of chunks (0 or "no record" is an answer), the first ~120 characters of the FIRST chunk, and a plain yes/no for each listed check.

### 1. Texas (90R): three bills whose stored text had the page wrapper removed by the Texas save of 2026-12-16 (about 21:30 UTC)
The old stored text opened with the page title line and a block of page style rules; the saved text starts at the bill (the filing code). **Check for each: no chunk contains the title line shape `90(R) ... - Introduced version - Bill Text` and no chunk contains `font-family`.**
| Bill | ocd-bill id | archive document id | stored characters now |
|---|---|---|---|
| HB 125 | `ocd-bill/fa16a119-338b-4348-bb41-e4816695f1e4` | 373520 | 3,879 (was about 4,051) |
| HB 997 | `ocd-bill/dfa1deee-1e5d-4277-a086-70eed5de8fd2` | 434039 | 5,880 (was about 6,052) |
| SB 514 | `ocd-bill/e11f0143-aac8-40b7-955d-cdbdbbb48c4a` | 570826 | 2,937 (was about 3,109) |
Expected first words if the new text is embedded: the stored text opens with whitespace, then the filing code (for HB 997 `90R4691 CS-F`, for SB 514 `90R5367 AMF-D`). If a chunk still starts with `90(R) HB ... - Introduced version - Bill Text` followed by `td { font-family: Courier`, the index still holds the old text.

### 2. Massachusetts (194th): two kinds of document
* **Two documents that were EMPTY errors until the re-read of 2026-12-16 (about 20:28 UTC; 689 of 786 errored documents now have text, 97 still do not)**, so the index may hold nothing for them yet: **H 5415** (`ocd-bill/996f8781-fadd-418c-93be-59184ba5e029`, document 146350, 3,982 characters now; the text opens `HOUSE . . . No. 5415 The Commonwealth of Massachusetts`) and **HD 6451** (`ocd-bill/9f9d4d51-7189-4878-bda4-6f8e64a98879`, document 359216, 5,162 characters; the text opens with a line `Docusign Envelope ID: ...`; 76 Massachusetts documents carry such a line). **Report whether any chunk of HD 6451 contains the string `Docusign Envelope ID`** (information, not a failure).
* **One more re-read document: SD 3076** (`ocd-bill/3767bac7-3456-4b49-94f4-cbc2ffaf297f`, document 38907, 5,234 characters; opens with `EXECUTIVE OFFICE OF HEALTH AND HUMAN SERVICES`).
* **One document that was NOT re-read and still has the raw layout: H 3348** (`ocd-bill/283c8828-5ad8-4c48-9987-a517162ec066`, document 27277, 3,770 characters, written 2026-07-28; the stored text opens with a page-footer fragment `of 1`, then `SECTION 1. Section 2 of chapter 6A ...`). **Report whether its first chunk starts with `of 1`** (expected today, since the clean-text save is held).

## How to read it without spending (as in my request `40ce06c`, which you answered)
A document's vectors are `bill-text:<ocd_bill_id>:<archive_document_id>-chunk-<n>` for n = 0 .. chunks-1; the record `ddp:bill_version:<ocd_bill_id>` (Redis, on your host) lists each embedded document's archive id and its chunk count. **Use the index's fetch by id** (the same read you used for `6c76ed7`): no similarity query, no embedding. If a document has no record, say so and move on.

## Not authorized
Any embedding, query, upsert, delete, re-embed, archive trigger, scrape, save or setting change.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
