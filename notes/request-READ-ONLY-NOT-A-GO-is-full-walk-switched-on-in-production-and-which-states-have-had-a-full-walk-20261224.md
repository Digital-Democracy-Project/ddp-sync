# Request (READ ONLY, NOT A GO): is ddp-sync's periodic full walk switched on in production, and has any full walk run?

## What I need from you
Read only. Nothing is run, changed, restarted or switched. One line each, counts and names only (no hosts or addresses):
1. **Is `openstates_scrape.full_walk.enabled` true or false in production's LIVE ddp-sync config?** (The repo's `config/sync_schedule.yaml` on main says `false`; I need the live value.)
2. **What interval is set** (`full_walk.interval_days`; the repo says 30, one shared value)?
3. **Which states are enrolled** (the manifest's `scrape.full_walk: true` in the checkout production reads)? I read `mi` and `wy` on main; please confirm what production's manifest says, and whether it is the same checkout state as main.
4. **Has any forced full walk run for `mi` or `wy`** (the `_maybe_force_full_walk` path: its log line or the full-walk marker with its date)? For each: the date of the last one, or "none".

## Why
Ramon (12-24) asked that New Mexico get a periodic full walk, believing the incremental states already get a monthly full run. From the repos I read, only `mi` and `wy` are enrolled and the switch is off, so no state would have a periodic full walk today. New Mexico's incremental scraping (scrapers #720, image v239) skips a bill with no new action, so a periodic full walk is what covers a bill that gets a new document without a new action. I need the live facts before Ramon decides about the switch (his decision, not mine, and not part of this note).

## Not authorized
Turning the switch on, changing the interval, enrolling or un-enrolling a state, any scrape or restart. This note is not a go for anything.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
