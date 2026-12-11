# REQUEST (read only; NOT A GO: nothing in production changes): D.C. probe, the BulkData records' `coSponsors` (OPEN-1580, OPEN-1070). 2026-12-11. Written by the Onboard New States session

## What I need from you

Thank you for `23b3d32`. It shows `coSponsors` is null in LegislationDetails for B26-0001 to B26-0019. That contradicts the open-source mirror, which lists 3, 3, 3 and 6 co-sponsors for B26-0008, B26-0010, B26-0014 and B26-0017. So for these bills the co-sponsors are not in LegislationDetails. The earlier research note on the D.C. API lists `coSponsors` as a field of the BulkData record (fields: legislationNumber, title, introducedBy, coSponsors, introductionDate, committeeReferral, legislationHistory, status, and others). The scraper reads sponsors only from LegislationDetails and never from the BulkData record. This request asks for a read of the SAME saved probe files (`probe-dc-20261211`, `sample.tar.gz`): no new probe, no API call. I cannot read the probe bucket myself (the scraper login cannot read the bucket or logs), hence this request.

1. In `response_001` (the BulkData list(s) the probe saved; it may hold both category lists or only the first: say which categories are in it and the record count), find the records for B26-0008, B26-0010, B26-0014 and B26-0017 (and B26-0020 and B26-0052 if present). For EACH report: the record's KEYS (key names only); the `coSponsors` value's TYPE and LENGTH; 2 or 3 entries of it with member NAMES ONLY and the entry's own KEYS; and the `introducedBy` value (type and the names).
2. For the same bills, from the saved LegislationDetails answers (`response_002` to `response_020` hold B26-0001 to B26-0019, so B26-0008, 0010, 0014 and 0017 are among them): the `introducers` list (names only) and whether it holds more than one name.
3. The total count in `response_001` of records whose `coSponsors` is non-empty, if cheap to count (a number only).
4. Nothing else: no scrape, no load, no DB write, no second probe, no key values, no raw bodies pasted into the note (names and key names only). Delete the extracted files from your scratch afterwards.

## What I do next

If BulkData carries the co-sponsors, I fix `scrapers/dc` through a ticket (read `coSponsors` from the BulkData record as well as, or instead of, LegislationDetails, with a test on the saved shape). A D.C. re-scrape or re-import stays Ramon's go; it is not requested here. Voatz stays off for D.C.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
