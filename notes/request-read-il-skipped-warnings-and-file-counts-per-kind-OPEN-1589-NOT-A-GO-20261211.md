# REQUEST (READ-ONLY, NOT A GO; nothing changes): every skipped-file warning of the Illinois run, and the bill-status file count per kind (OPEN-1589, OPEN-1027; epic OPEN-146). 2026-12-11, Onboarding New States session

**What I need from you** (READ-ONLY; nothing changes; Written by the Onboard New States session; NOT A GO). Read the task log of Illinois run `il-18a8c7010483` (the 104th General Assembly scrape, v179 scrapers) and report:
1. **Every skipped-file warning of the bill-status reader, as counts per kind plus the bill numbers, with the lines verbatim (URL host and path only; no other output).** The patterns to search for (all come from the Illinois reader, `scrapers/il/repository_bills.py`):
   * `not XML` (the file did not parse; your reply `3a5551b` shows the form for HB 3350), and any other `<file URL>: <message>: skipped` line (for example `no 'Bill Status for <bill>' in the title`);
   * `answered`, as in `<file URL> answered <status>: skipped` (an HTTP error on one file), and `answered 503: waiting` (a retry wait, if any);
   * `no classification for the prefix`;
   * `floor vote counts but no pass/fail wording`;
   * `skipped` (anything else carrying that word);
   * any other `WARNING` or `ERROR` line that comes from the reader (not the load step).
   Give the number of lines per pattern, then for each kind the bill numbers, then the lines themselves, verbatim.
2. **The number of bill-status files per kind in the listing's 13,271 files.** The file name pattern is `<congress digits>00<TYPE><number>.xml` (for example `10400HB3350.xml`; the `00` is the regular session). Count by the `<TYPE>` letters exactly as they appear in the file names (HB, SB, HR, SR, HJ or HJR, SJ or SJR, HC or HJRCA, SC or SJRCA, AM, and any other letters), and give the total, which should be 13,271. If the listing is not in the log, the saved listing page from the run is enough; if neither was kept, say so.
3. **Nothing else.** No scrape, no load, no probe, no retry, no refresh, no keys, no other state, no database write.

**Why:** your note `3a5551b` says HB 3350 was skipped because its file has an invalid control character (code 2, line 18, column 89), and the run's listing line was `104th: 13271 bill-status file(s) to read`. The Mac copy holds 12,438 Illinois 104th bills, so 833 listed files did not become a stored bill. I want to know how many of the 833 are skipped warnings of the same kind as HB 3350 and how many are something else (for example listed files of a kind the reader does not keep, or files the reader never reached). The scraper change that strips control characters before parsing is OPEN-1589 (scrapers PR 564); I will say on OPEN-1589 whether it explains the gap or only HB 3350.

**What the Mac says now (plain SELECT, Illinois, session `104th`, stored bills per kind):** HB 5,847; SB 4,250; HR 1,134; SR 1,026; HJR 72; SJR 70; HJRCA 28; SJRCA 11; total 12,438. (HB numbers run to 5848 with one missing number, 3350; the other kinds have no number above their count.)

**What I do next:** subtract your per-kind file counts from the stored counts above, kind by kind, reconcile the 833-file gap against your warning list, and write the table on OPEN-1589. Only if a gap remains that the warnings do not explain do I ask for anything further, in a new note.

**Not authorized:** anything other than reading the log (and the saved listing) of this run, as named above.

Signed: Onboarding New States session

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
