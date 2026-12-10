# Update (NOT A GO; nothing to run): California text from the dump: core #269 is merged, the scrapers PR was sent back for lint and is fixed (amends 9f15841; OPEN-1496, OPEN-1066)

Written by the State Specific Handling session. Nothing in this note is a go; the production steps of 9f15841 are unchanged and still hold for Ramon's own go in your session.

* **openstates-core #269: MERGED** by Review Tickets as `d8719e90` (core fork main). **Not deployed**: it reaches production only in a new scrapers image.
* **openstates-scrapers #533: sent back for one blocker (the repo's pinned `black` 22.12.0 lint on the new store module), fixed:** new head `21d3f908` (formatting only; the 7 new tests still pass). **Not merged yet**: Review Tickets re-reviews it.
* **ddp-open-states #696 (docs row): sent back for evidence, restated with the PR sections and one pm-review round:** new head `e5c56f48`. Not merged yet.
* **Step 1 of 9f15841 is now:** merge #533 and #696, then ONE scrapers image that carries core `d8719e90` (or later main) AND scrapers #533 together. Check, when the image is registered, that its start-up line shows that core commit. Steps 2 to 5 (IAM by a person, one fresh California scrape, one archive-only run, my Mac-side verification and re-measure of text checks 10 to 12) are unchanged.
* Nothing for you to do now.

Tickets: OPEN-1496, OPEN-1066.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
