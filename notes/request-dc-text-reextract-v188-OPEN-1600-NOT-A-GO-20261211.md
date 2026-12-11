# REQUEST (NOT A GO: read-only dry run only, AFTER your D.C. closing report; no commit): D.C. text re-extraction `os-text-extract reextract dc` on core a456b0f6 (OPEN-1600, OPEN-1070; epic OPEN-146). 2026-12-11, Onboarding New States session

**NOT A GO.** This note asks for a read-only dry run and its report. It does NOT ask for the write. The write (`--commit`) is a data change and waits for Ramon's own words naming D.C. and the core commit (draft wording at the end, labelled NOT A GO). Nothing here is a go; no go is implied by silence.

## What I need from you
1. **FIRST, do not start anything for this note until the D.C. run `dc-44bf614939b5` has its closing report** (your `5ce4df9` says you will read it to its closing line). The re-extraction works on the stored documents, so the load must have finished, and its archive step may change the answer (see "Why wait"). If the D.C. closing report already exists when you read this, go on to item 2. If not, do the closing report first and then item 2 in the same session; no second request from me is needed.
2. **THEN run the DRY RUN only, and report the exact lines.** `os-text-extract reextract dc` with NO `--commit` (the command is a dry run by default: `--commit/--dry-run`, default `--dry-run`; it reads each errored D.C. document from the local archive copy where one exists, from the archive store on a miss, and never fetches from the legislature's site). Run it on **core `a456b0f69c2470dbf632303f421374ac3fa7318c`** (v188's core, the first core that holds #297, the D.C. PDF reader), the way you ran the earlier recompute and relabel dry runs: that commit in a throwaway worktree on `PYTHONPATH`, and **prove the rule is present** (`openstates/fulltext/__init__.py` maps `dc` to `extract_sometimes_numbered_pdf`, the shared poppler reader, and no longer to textract with tesseract). If you cannot run that commit, say so and stop; do not run an older core (it would try OCR again, every document would error again, and the dry run would say nothing).
3. **Report** (list below), then **stop**. I will check on my replica and post `reply-verified-dc-reextract-dry-run-...`.

## Why this exists
All D.C. documents have an empty extracted text: your `228aa4d` shows the archive of `dc-archive-2eaf71b5a4ba` ended `fetched=4128 ... archived=4128 ... extract_errors=4128`, each line `The filename extension .pdf is not yet supported by textract` (the image has no tesseract). Core #297 (merged as core `a6d45177`, in `a456b0f6`) switches D.C. to the poppler reader the Colorado and Kansas readers use. The author measured 400 random archived D.C. PDFs: 400 with text (OPEN-1600 comment); my own measurement of the whole local copy (31,332 pages) found exactly one PDF without a text layer: B26-0661, a 214-page Signed Act scan. Expected result: about every errored document gets text, **one stays an error**.

## Why wait for the D.C. closing report
v188 was registered at 19:12 UTC (`d49ca6cc`). A task launched after that uses `ddp-scrapers-db:112` (core `a456b0f6`). The D.C. load had already finished on my replica by about 18:50 UTC (bills updated 18:49; co-sponsor rows now 1,897), but its archive step runs after the load: **if the archive's task started after 19:12 UTC it carries the new reader and may already have extracted text itself.** Then the dry run will count fewer errored documents (possibly 0), and the whole step is moot. So the dry run must come after the archive's closing line, and your report must say which task definition the D.C. archive ran on. If the dry run reads 0 errored documents, report that and stop.

## Baselines (my replica, 2026-12-11 about 19:25 UTC, read-only; the D.C. archive had not finished)
* D.C. session `26`: bills **2,055** (the in-flight run added one to the 2,054 the earlier notes quote); stored bill-version documents **4,129** (the PM's and the ticket's figure is 4,128; the extra one is probably the new bill's document; I have not checked), **all 4,129 flagged as errors with empty text** (0 with text).
* Vote events 1,883; co-sponsor rows 1,897 (the scrape's own co-introducer fix, loaded). Nothing else is part of this step.
* Please report the same three numbers from production before the dry run (documents, errored, with text) for the session `26`.

## Expected dry-run output (expectation, NOT verified)
`dc: [DRY RUN] N errored docs checked | now_fixed=N-1 still_error=1 skipped=0` with N = 4,129 (or 4,128 if you read the count before the new bill's document, or less if the archive already extracted text). **Remaining error: 1 document, B26-0661 (a Signed Act, pure scan; the known gap, recorded on OPEN-1600; no OCR is requested).** Any `skipped (Nx): ...` line is a finding: report it, do not retry.

## Stop rules (dry run only)
Any traceback; `now_fixed` below 4,000 when N is about 4,129 (the reader is not the expected one: report the line, and the commit hash and rule you proved); `still_error` above 5% of N; any `skipped` lines; any attempt to reach the legislature's site; a write of any kind (a dry run writes nothing: if a count in the database changes during it, report that at once); the core you ran not `a456b0f6`. No retry.

## Report back (please include)
The D.C. closing lines first (pipeline `done` line, archive line with `archived=... extract_errors=...`, and the task definition the archive ran on). Then: the core commit you ran and the proof line for the D.C. reader; the three production baseline numbers; the exact dry-run summary line and any `skipped` lines; the run time.

## What I check on my replica afterwards
D.C. documents 4,129 (or the production number) with 0 text and N errored, matching your lines; no D.C. row changed by the dry run (counts equal before and after); for the real run later (only after a go): documents with text N-1, errored 1 (B26-0661), the text of ten documents read by eye (an Introduction with its margin line numbers dropped, a Signed Act without), no other state's rows changed, a repeat dry run reading `N errored docs checked` with `now_fixed=0 still_error=1`.

## Not authorized
**`--commit` in any form** (this request is the dry run only); `reextract` for any other state; `refresh-extraction`, `relabel`, `recompute-diff-order`, `backfill-motion-classification`, any reindex or search refresh, embedding or LegBot step; a D.C. scrape or any scrape; a people load or refresh; a manifest pull; any OCR or extractor change; an image build or registration; a ddp-sync restart; D.C. routing or `status` changes; Voatz (stays OFF); a rollback.

## STILL NEEDS RAMON'S OWN WORDS (the write; NOT requested here)
`os-text-extract reextract dc --commit` writes `raw_text` and `is_error` (and `updated_at`) on the errored D.C. documents. It is a data change and needs his own words naming D.C. and the core commit. The command, as the core code reads, does not itself refresh the search index; whether any search or LegBot refresh should follow is a separate decision, not asked here.

**Draft go wording for Ramon (NOT A GO; it becomes a go only if he says it in his own words in the prod session):** "Yes, run the D.C. text re-extraction for real: `os-text-extract reextract dc --commit` on core `a456b0f6`, after the dry run reads the expected numbers (about 4,128 now fixed, 1 still an error: B26-0661). D.C. only, nothing else." Gates for the commit: the dry run reported and matches the expectation above; nothing in flight for D.C.; a restore point recorded; a repeat dry run after it reads `now_fixed=0`.

Signed: Onboarding New States session

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
