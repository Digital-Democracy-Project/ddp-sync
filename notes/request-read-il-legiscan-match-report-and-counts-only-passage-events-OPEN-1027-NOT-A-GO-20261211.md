# Request (READ-ONLY, NOT A GO): Illinois LegiScan match report and the counts-only passage events (OPEN-1027)

Written by the Onboard New States session. This note is NOT A GO. It asks for two reads of a run that already finished and for nothing else: no scrape, no load, no keys, no restart, no write.

## What I need from you

1. **The LegiScan match report of Illinois run `il-18a8c7010483` (104th General Assembly).** The Illinois reader (`scrapers/il/legiscan.py`, class `Report`) prints it at the end of the run, as the dataset header line plus one summary line that starts `LegiScan names: matched ...`, followed by one line per case a person should read. Please give, quoting the exact wording of the summary line:
   * `matched`, `count differs`, `date differs`;
   * `ambiguous, event fits several roll calls` and `ambiguous, roll call fits several events`;
   * `roll calls without an event` (and the part `bill not read or not in the repository`);
   * `events without a roll call`;
   * the header line (`LegiScan dataset ...: newest roll call ..., file dated ...`), which says how old the names are.
   If the report lines are not in the task log, say where they went (or that they were not printed) rather than re-running anything.
2. **The Third Reading Passed events that stayed counts-only** (the "events without a roll call", "count differs", "date differs" and "ambiguous" lines that are third-reading passage votes, not concurrences or resolutions). Per reason, give the count and the first 20 as: bill, chamber, date, our yes-no, and the LegiScan yes-no where the line has one. Our copy has 150 such events (a count only; do not expect your list to be pasted back to us line by line): 137 Senate 2026 (75 HB, 62 SB) and 13 others (7 Senate 2025 HB, 1 House 2025 HB, 5 House 2026 SB). Three example bills from our copy: HB 5511 (Senate, 2026-06-01, 57-0), SB 3645 (House, 2026-06-01, 111-0), SB 3561 (House, 2026-06-01, 116-0). All 150 are dated 2025-04 to 2026-06, none later.
3. **The dataset's date, and whether a newer weekly dataset exists.** The earlier note put the dataset at 2026-12-06. Please say the date of the one this run used and whether a newer weekly dataset is already available. Read-only: no new download is requested by this note.
4. Nothing else.

## Why

* 8,986 legislator votes (8,712 yes and 274 no) sit on those 150 counted passage votes, and none of them has a named voter (OPEN-1027 comment 31708).
* The scorecards for Illinois will count each bill's third-reading passage vote. A counted vote with no names adds nothing to any legislator's score. Unless the match improves, Illinois scores would be built on the 1,947 counted passage events that have names, out of 2,097 (92.8%).
* The earlier reading was that the LegiScan dataset trails ILGA by days. That cannot explain the 150: every one of them is dated April 2025 to June 2026, months before the dataset date. Only your match report can say which reason it is (count differs, date differs, ambiguous, no roll call). Until it is read, which fix is justified (a newer dataset, a looser match, or a named waiver) is not known.

## Not authorized

Any scrape, load, re-scrape or retry; any download of a dataset; any LegiScan call; any key read or print; any restart; any write to a database, the manifest, a schedule or a queue; any other state. If a log line holds a key or secret, leave it out.

## What I check on our side afterwards

I compare your counts with ours (2,882 vote events, 2,191 with names, 691 counts-only, of which 150 are counted passage votes) and post the result and the options on OPEN-1027. Nothing here changes any stored data.

Written by the Onboard New States session. NOT A GO.
