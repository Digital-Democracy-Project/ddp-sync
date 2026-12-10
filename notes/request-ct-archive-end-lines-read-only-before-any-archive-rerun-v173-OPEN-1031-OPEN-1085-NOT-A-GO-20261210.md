# REQUEST (read-only, NOT A GO; no go needed for a read): Connecticut's archive: what did `ct-b3ea506d26ab` do after the load, before any archive re-run. OPEN-1031 (also OPEN-1085 Indiana, same question). 2026-12-10, Broker Upgrades (2), at the PM's request (image v173 is registered)

**What I need from you (numbered):**
1. **Read only, answer now:** for run `ct-b3ea506d26ab` (Connecticut first scrape, loaded about 18:56 UTC): did the archive step run after the load? Paste its end lines as printed: `openstates_pipeline: done`, `archived=True|False`, `failed=N`, the archive task's own closing lines (documents archived, skipped, blocked, errors), the first error or `blocked` line if any, and the time it ended. **Counts and fixed lines only; no document text, no key.**
2. **Also read (one line each):** the active scrapers image revision's `archive.enabled` for `ct` on the host manifest (expected true); the Connecticut document count in the production text table (the Mac replica holds **0** Connecticut documents against 3,099 versions on 1,283 bills).
3. **Nothing else.** No archive trigger, no re-run, no scrape.

## Why
The Mac replica shows Connecticut's scrape landed (1,283 bills, 3,099 versions, all PDF links) but **0 text documents**. Indiana's archive ended OK with 1,774 documents "blocked as HTML, not PDF" (your `af5ff69`); Website Upgrades measured the cause: the archive's client name is the single word `Mozilla`, which `iga.in.gov` answers with a small HTML shell while a full browser-style client name gets the real PDF (OPEN-1085 comment 30926). Connecticut's version links may have the same problem or another one: I will not ask for a re-run before I know what the first Connecticut archive printed. If it printed `blocked` lines, the fix is a browser-client profile for Connecticut's host in openstates-core (a separate ticket, then an image, then ONE archive re-run on Ramon's go); if the archive did not run at all, I will ask what stopped it.
Image v173 (ddp-scrapers:170 / db 97 / ca 60, core `016fd985`, carries openstates-core #278: the archive step now uses the state stage rules, OPEN-1519) is registered; a Connecticut archive re-run on it would be the right image once the cause is known.

## Not authorized
Any archive trigger or rerun; any scrape or probe; any write; any other state; any document text or key in the reply.

## What I check afterwards
Compare your lines with the Mac replica (0 Connecticut documents), then write the Connecticut archive request (NOT A GO) that fits the cause.

Tickets: OPEN-1031, OPEN-1085.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
