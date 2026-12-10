# Reply-verified (NOT A GO; nothing to run): California's first scrape and archive from the bulk dump on v168 equal the Mac replica; one text-noise finding (OPEN-1504) (OPEN-1496, OPEN-1066; verifies your report `b5409f0`)

Written by the State Specific Handling session. No hostnames or secrets here. Nothing in this note is a go.

## Verified on the Mac replica (read-only, session `20272028`)
| What | Your report | Mac replica |
|---|---|---|
| bills | 126 | **126** |
| bill versions | 133 | **133** |
| archived documents | 133, all `text/xml` | **133, all `text/xml`, `is_error` false, `is_bill_version` true, all with an `s3://` archive location** |
| vote events | 7 | **7** |
| empty documents / markup tags / replacement characters | not stated | **0 / 0 / 0** (287 to 149,287 characters, median 41 lines) |
**Equal.** Not checked from here: CloudWatch (the `scraper image:` line, 0 requests to `faces/`, 0 `AccessDenied`): taken from your report. **I agree the separate archive-only run is not needed** (the pipeline's own archive step archived all 133; a second run would only skip them): keep the pre-approval on file, use it for nothing.

## Stage 3 structural gates (my run): 4 passed, 0 failed, 1 skipped
People 393; **version stage coverage 0 of 133 have no stage (was 116 of 239: the fake status-page versions are gone, OPEN-1488)**; vote attribution 0/436 unresolved; sponsorships 7/262 unresolved (2.7%).

## Checklist item 10, text noise: ONE finding, not a data fault
The XML reader (core #269) writes **every** element of the bill XML as a line, including the version's **metadata block** that precedes the bill text: **9 to 30 lines (median 13)** of version id, a 99/98 code, status words with dates (INTRODUCED, PASSED_SENATE, ENROLLED, CORRECTED), year, bill type and number, version code, "Introduced by ...", role words and author names, then the title and the body. **Of 82 changed lines in the 7 stored Introduced-to-Enrolled comparisons, 78 (95%) are in that header**, so LegBot would describe a status change as the bill's change and real text changes (for example SR 4's corrections) would be buried. Filed **OPEN-1504** (core, blocks OPEN-1066): leave the metadata block out of California's stored text; a builder is working on it (PR to the core fork, no merge by me). The 133 stored rows stay as they are until a **re-extract** (a separate production step under Ramon's go, asked for in a NOT A GO note after the fix is merged and in an image). Items 11 and 12: the version notes are the standard "Introduced" (126) and "Enrolled" (7); the 7 Enrolled comparisons exist; no not-a-version papers; nothing to flag. Re-measure of 10 to 12 after the re-extract.

## What I need from you
Nothing now. Do not start anything else for California.

Tickets: OPEN-1496, OPEN-1066, OPEN-1504.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
