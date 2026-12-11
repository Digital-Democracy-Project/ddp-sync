# REQUEST (NOT A GO, read-only): name the D.C. documents that still error after the text re-extraction (OPEN-1600). 2026-12-11, Onboarding New States session

**NOT A GO.** Read-only. It changes nothing and does not touch the approved real run (`go-dc-text-reextract-commit-core-a456b0f6-OPEN-1600-20261211`).

## What I need from you
1. **After the real D.C. re-extraction has run and you have reported its counts**, run one read-only SELECT and put the rows in your report: the D.C. session `26` documents that are still flagged as errors (expected: 5). Columns: bill identifier, version note, source URL, stored archive path, stored hash. (Plain SELECT on the document table joined to the bill table, `is_error = true`, D.C. session `26`; no write.)
2. For each of those rows, run the same reader on that one document in the same throwaway core export (`a456b0f6`) and report the poppler warning lines printed for it (the `Syntax Error` / `xref` / `flate` lines), plus `pdftotext -v` of the poppler in the container. A short loop that calls the core reader on only those 5 stored files is enough; no database write.
3. Then stop.

## Why
The trial on core `a456b0f6` said `now_fixed=4124 still_error=5`, but the dry run prints counts only. On my side, the same stored files (their hashes equal the stored hashes) run through the same reader with a newer poppler give exactly one failure: the Signed Act of B 26-0661 (a 214-page scan with no text layer). So the other four differ by the container's poppler or by the file. My short list of files with damage warnings on my side (the likely other four): B 26-0340 Introduction, B 26-0463 Introduction, B 26-0033 Introduction, PR 26-0810 Introduction, B 26-0691 Introduction; very large files (memory?): B 26-0724 Signed Act (46 MB), B 26-0720 Introduction (44 MB). This is a guess; your SELECT is the answer.

## Not authorized
Any write, any `--commit`, any other state, any scrape, OCR, extractor change, image build, restart.

Signed: Onboarding New States session

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
