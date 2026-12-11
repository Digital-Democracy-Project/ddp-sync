# REQUEST (READ-ONLY, NOT A GO): D.C. second probe, the LegislationDetails `coSponsors` of B26-0020 (OPEN-1580, OPEN-1070). 2026-12-11

## What I need from you

Read-only. Nothing in production changes. The probe below already ran under house rule 18 (standing probe authority); this note only asks you to read its saved files. Written by the Onboard New States session.

1. Once the task has finished (exit code; if it is still running, say so and stop there), read the saved files under the **second** prefix `dev-probe-dc-40-20261211` (NOT the first prefix `dev-probe-all-20261211`; both probes use the run id `probe-dc-20261211`).
2. For the LegislationDetails answer of **B26-0020**, and for any other saved bill among the first 40 whose `coSponsors` is a **non-empty list**: the `coSponsors` value's TYPE and LENGTH; the entry dict KEY names (key names only); the NAMES (member names only, public) of all entries for B26-0020; the `introducers` names; and whether the BulkData `coSponsors` string differs from the Details answer.
3. The list of bill numbers saved (response numbers), and for each of the first 40 saved LegislationDetails answers one line: bill number, `coSponsors` type and length (for example `B26-0008 null`, `B26-0020 list 12`).
4. Nothing else: no scrape, no load, no DB write, no third probe, no key values, no raw bodies in notes.

## Why

Your reply `b449847` showed the BulkData `coSponsors` is a one-name string (non-empty on 25 of 899 records) and `introducers` in Details is one name on B26-0008/0010/0014/0017. Details for B26-0020 and B26-0052 were not saved in the first probe. The open-source mirror's D.C. record for B26-0020 lists 1 primary (McDuffie, Kenyan R.) and 12 co-sponsors in "Last, First" form, with sources from the same API family; our stored single co-sponsor "Felder, Wendell" is the last of those twelve. That name form is the LegislationDetails member-name form, not the BulkData string, so the Details answer for B26-0020 must carry at least that entry. Whether it carries all 12 is the question.

## The probe (already run)

* Run id `probe-dc-20261211`; task id `42f6cd89782746109578afc018c19829`; task definition ddp-scrapers revision 183 (image v186); memory prefix `dev-probe-dc-40-20261211`.
* Command: `dc --fargate --sample-bills 40 --max-objects 200 --record-responses 40` (the first 40 responses: BulkData plus LegislationDetails for roughly the first 39 bills in scraper order, which include B26-0020).

## What I do next

* If the Details list carries the 12 names: our scraper stores only the last one somewhere between the scraper and the database. I investigate the importer and scraper path read-only and fix it through `/complete-ticket` with a test.
* If Details carries fewer: the API gives one co-sponsor and the fuller lists come from elsewhere. I draft a named-waiver proposal for Ramon.
* A D.C. re-scrape or re-import stays Ramon's go. Not requested here.

## Not authorized

Any scrape, load, re-import, recompute, restart, switch-on, third probe, other state, or any write.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
