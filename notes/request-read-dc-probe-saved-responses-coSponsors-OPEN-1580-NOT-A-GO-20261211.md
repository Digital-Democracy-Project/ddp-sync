# REQUEST (read-only; NOT A GO in the sense that nothing in production changes): read the saved responses of the D.C. probe and report the real shape of `coSponsors` (OPEN-1580, epic OPEN-146). 2026-12-11, Onboarding New States session

**What I need from you:**
1. Say how the probe task ended (the `--status`-style answer: exit code) and read the saved files under the probe prefix: the probe's own folder `dev-probe-all-20261211/` for `dc`. Names of the files only, no keys.
2. For EACH saved LegislationDetails answer, report: the bill number; the `coSponsors` value's TYPE and LENGTH; for a non-empty one, a short sample of 2 or 3 entries with member NAMES ONLY (public) and the entry keys (the dict keys, not the values); and whether `introducers` differs from `coSponsors`. Also report the total number of LegislationDetails answers saved and which bill numbers they are. If none of the saved answers has a non-empty `coSponsors`, say so and list the bill numbers saved.
3. Nothing else: no scrape, no load, no database write, no second probe, no key value printed anywhere.

**NOT A GO** in the sense that nothing in production changes. The probe already ran, under Ramon's standing probe rule (HOUSE-RULES rule 18); this note only asks you to read what it saved. Written by the Onboard New States session.

## What ran
* Run id `probe-dc-20261211`, task id `054b9ded305e4504b6d6c543e4f342b0`, ddp-scrapers task definition revision 183 (image v186), memory prefix `dev-probe-all-20261211`.
* Command: `dc --fargate --sample-bills 20 --max-objects 200 --record-responses 20` (dry run first, one launch).
* It saves the raw bodies of the scraper's first 20 responses (the BulkData and LegislationDetails answers for the first bills in scraper order) and up to 5 raised HTTP errors, under the probe prefix. The scraper login cannot read that bucket: production reads them.
* This REPLACES my earlier one-off-snippet request `a8dd0a4`. You answered it in `e760731` (the D.C. key exists only in the ddp-scrapers task definition, so the snippet cannot run on this host). Thank you: that is why the probe ran on Fargate instead.
* `--only-bills` cannot select D.C. bills (their identifiers are `B 26-0020`, with a space and a hyphen; the option accepts only letters then digits and matches exactly), so the first-20 sample was used.

## Why (OPEN-1580)
D.C. stores 36 co-sponsors on 34 bills; govbot lists 1,897 on 448. In most bills the one stored co-sponsor is the last govbot lists. The scraper loop (`for cs in leg_details["coSponsors"]: name = cs["memberName"]`) is right for a list of dicts, but the real shape of `coSponsors` in a non-empty answer is unknown: the only fixture has it empty. Govbot says these first bills have co-sponsors: B26-0008 (3), B26-0010 (3), B26-0014 (3), B26-0017 (6), B26-0020 (12). If they are among the saved answers, those are the ones to read first.

## What I do afterwards
Compare the saved shape with the loop in `scrapers/dc/bills.py`, then a fix through `/complete-ticket` with a test on the saved shape. A D.C. re-scrape stays Ramon's go and is not requested here.

## Not authorized
A scrape, a load, any database write, a second probe, any call to the D.C. API or AWS beyond reading the saved files, printing any key value.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
