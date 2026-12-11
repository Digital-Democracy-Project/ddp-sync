# Request (READ-ONLY, NOT A GO): D.C. probe 2, top-level keys of the saved v2 B26-0020 answer (OPEN-1580)

## What I need from you

READ-ONLY. Nothing in production changes. Written by the Onboard New States session.

Read the SAME saved probe-2 files as before (prefix `dev-probe-dc-40-20261211`, run `probe-dc-20261211`, task 42f6cd89782746109578afc018c19829) and answer:

1. For the saved v2 LegislationDetails answer of B26-0020: the TOP-LEVEL KEYS (key names only, in order). For each key that looks like co-introducers, co-sponsors, sponsors, introducers or members: its type, its length, the entry dict key names, and the member NAMES only.
2. The same one-line check for ONE other saved bill that the public page or the open-source mirror says has many co-sponsors. B26-0008 (mirror: 3), B26-0010 (3), B26-0014 (3) or B26-0017 (6): their v2 answers have coSponsors null. Say whether ANY other v2 key carries names (key name and length).
3. Nothing else: no scrape, no load, no database write, no new probe, no key values, no raw bodies.

## Why

The public page https://lims.dccouncil.gov/Legislation/B26-0020 shows 12 people besides the introducer (11 Co-Introduced and 1 Co-Sponsored). It fills them from `/api/Search/GetLegislationDetails/B26-0020`, a different endpoint family from the scraper's `/api/v2/PublicData/LegislationDetails/<number>`. The v2 answer for B26-0020 lists only Felder in coSponsors. Your answer tells us whether the v2 API has a co-introducers field our scraper never reads, or whether v2 simply leaves the group out.

## What I do next

A scraper change through /complete-ticket that reads the richer field or endpoint, tested on the saved shape. No re-scrape without Ramon's go.

Not authorized: any scrape, load, probe, restart or write.
