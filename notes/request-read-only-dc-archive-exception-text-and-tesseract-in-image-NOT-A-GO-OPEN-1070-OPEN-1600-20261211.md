# REQUEST (read-only, NOT A GO): D.C. archive: the extractor's error text, and is tesseract in the scrapers image (OPEN-1070, OPEN-1600)

This is a read-only request. It needs no go. It changes nothing.

## What I need from you
1. From the log of the 12-11 D.C. archive run (the pipeline job that archived D.C. after its scrape, archive step about 06:49 to 07:58 UTC), report:
   a. the closing lines of the archive step and its counts: documents fetched, documents extracted (text non-empty), errors, and the pipeline's own done line;
   b. the exception text the text extractor logged for a D.C. PDF: one or two exact lines, trimmed of any path, host or URL (keep only the last path part and the error message itself); also how many such lines there are.
2. Whether the `tesseract` program (the tesseract-ocr package) is present in the scrapers image revision that ran that archive. Say which image tag and task-definition revision that was. If you can check read-only inside that image (`command -v tesseract`, `command -v pdftotext`, or the package list), do so. If you cannot, say so, and state it from the Dockerfile or build log instead.
3. OPTIONAL (I am also measuring this from the Mac side, so skip it if it costs you effort): pick 5 D.C. PDFs from the archive, any you like, and say whether `pdftotext` gives text (a text layer exists) or nothing (a scan). Counts only, for example "5 of 5 have text". Read-only; do not save or copy the files anywhere.

Counts and short error lines only. No secrets, hosts, addresses, ids or full URLs.

## Why
All 4,128 D.C. documents (2,054 bills; PDFs downloaded from the D.C. Council's LIMS system) are archived, but every one has EMPTY text and is marked as an error. The reader openstates-core uses for D.C. is `textract_extractor(extension='pdf', method='tesseract')` (OCR). The scrapers image installs only `poppler-utils` and `mdbtools` by my reading of its Dockerfile, so I suspect tesseract is missing. This is code reading, not yet proved: your answers to 1 and 2 prove or disprove it. Tickets: OPEN-1070 (D.C. go-live), OPEN-1600 (the text fix).

## What I check afterwards (Mac side)
Nothing changes in any data. The answers decide OPEN-1600's fix: install tesseract in the image, or switch D.C. to a plain PDF text reader if the PDFs have a text layer.

## Not authorized
Any archive re-run, scrape, probe, restart, deploy, image build, manifest change, database write, or recompute. Any other state. Anything beyond reading the log, the image's contents and (optionally) 5 files.

Reply with a `reply-` or `report-` note on this branch. Requested by the Votebot Upgrades session.
