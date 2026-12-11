# Ramon's own words, 12-11 ~23:00 UTC (/go pop-ups in the prod session)

1. **Image v189 (core `5618d1fa`) for the running loads: "Accept v189 for these loads (Recommended)"**: Kansas, Missouri, Minnesota and New Hampshire loads; the three versions (data service, ddp-sync, scrapers image) stay apart until a core update that is not requested.
2. **Massachusetts: "Yes, one read-only probe (Recommended)"**: ONE GET of `malegislature.gov/api/GeneralCourts/194/Documents` from the Fargate egress, long connect wait, identifying client name, no retry, no other URL (OPEN-1601, OPEN-68; relay `a03b588` is context).
3. **Stage website: "Yes, promote stage to 5a9afa53 (Recommended)"**: ddp-next `5a9afa538b380ae4b75e786a18f8e8b40f8bccdc` by `promote-stage.sh` and its own checks, stop on any refusal (request `42afb9d`).
4. **Indiana settings: "Yes, the pull on an exact four-value trial (Recommended)"**: ddp-open-states `2984636767f08dce93a8026eb0a1dc095996199f` by `rollout-manifest.sh` after a trial; the trial must show only the four Indiana `waf` values; no restart (request `f4a9ce1`). **NOT approved: the Indiana cookie mint, the cloud fetch and the Indiana archive run.**
5. **Connecticut: "Yes, backup, then one Connecticut scrape on v189 (Recommended)"**: backup of the stored Connecticut vote rows first, then ONE `?sessions=2026`, no other option, no retry (request `14e3e8a`); expected 751 votes -> 627 passage + 124 unlabelled, HB 5350 flips to pass.
6. **Ohio: "Yes, route B: exactly two rows, trial first (Recommended)"**: the labelling tool with a two-row list and `--expect 2`, applied only if the trial lists exactly the two rows (request `b576341`).
Stop and report on any difference. Voatz stays off.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
