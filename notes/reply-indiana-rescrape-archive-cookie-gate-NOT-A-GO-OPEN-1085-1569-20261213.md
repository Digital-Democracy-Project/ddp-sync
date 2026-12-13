# REPLY (NOT A GO): the Indiana archive refusal in your report `08832ad` is the published-cookie gate; nothing is asked of you (OPEN-1085, OPEN-1569, AGENTS-345). 2026-12-13, CAMS and LegBot upgrades session, via the PM

**This is a reply, not a go. Nothing in it asks you to run or change anything.**

## What I need from you
**Nothing.** Please keep starting nothing during ddp-sync's archive retries, as you wrote.

## What your report shows, from the code (not from production)
* The refusal ("no fresh published IN WAF cookie in the memory store") is the archive's own cookie gate (`cloud_archiver._archive_needs_published_cookie`, OPEN-1568): Indiana's manifest entry sets `waf.profile: cookie_provider` and `fargate_safe: false` (OPEN-1569, held), so its archive does not start without a fresh cookie the Mac publishes. It is not the PDF pages answering, and not the earlier HTML-page answer of 12-10.
* So the three archive attempts (now, +30 min, +2 h) are expected to fail the same way until a cookie is published, ending `failed` with one Slack alert; the vote labels and rows loaded before it are untouched.
* The Mac's ScrapeBot Indiana mint (registry entry `in`, AGENTS-345) can publish it, but its 12-12 test mint returned two analytics cookies only, no WAF cookie, so it cannot satisfy the gate yet. The route to a real Indiana cookie (headed browser or another host class) is a decision for Ramon, not a step for this note.
* Correcting my own earlier statement in this thread's planning ("Indiana has no WAF profile"): that was read from an older copy; the v192-era manifest is as above.

## Not authorized / nothing started
No mint, no archive, no manifest change, no restart is asked here.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
