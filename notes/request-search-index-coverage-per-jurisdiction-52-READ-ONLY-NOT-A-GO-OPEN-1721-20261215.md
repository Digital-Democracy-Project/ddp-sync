# REQUEST (NOT A GO; READ ONLY; counts only): search index coverage per jurisdiction, one list of 52 lines (OPEN-1721, OPEN-974)

Asked for the 52-state validation of "Switch-on" and "Search index" that Ramon asked for ("a full validation of all 52 states to be sure that all of them are truly green"). From the dev side (Onboard New States). Nothing here is a go.

## What I need from you
Read-only; counts only; one reply note with ONE list of 52 lines (alphabetical by two-letter code, US and DC included), each line: `XX bills=<n> projected=<n> with_text=<n> would_refresh=<n>`.

1. For every jurisdiction, `GET /ddp/search/coverage?jurisdiction=XX` (fields `bills`, `projected`, `with_text`). It is the per-state counter; your 14:49 UTC read was the aggregate (117,940 rows for 244,906 bills; 58 of 98 groups covered, 40 with zero rows) and your 04:44 read printed counts only for NV, AZ, WA. If it is cheaper, one SELECT per state and session group (bills versus rows) gives the same.
2. If it is cheap (read-only, no write): `refresh --dry-run --jurisdiction XX` and its `would_refresh=<n>` for each state. It must be 0 for a state that is fully filled.
3. For each state whose last archive you can see in the logs you already read: the date of its last archive and whether a `bill_search_refresh_run` line followed it (yes or no, with the refreshed count). A short list is enough; "not read" is a fine answer.
4. Only if you have it at hand: the newest `onboard_jurisdiction --check` output lines (the `[ok]` / `[missing]` lines only, no LegBot line needed) for the states that had no read on 12-14: US, WA, VA, MI, UT, AZ, NC, OR, WY, RI, MO, SD, WV, MN, DE, VT, IA, AL, GA, FL, PA, NE, LA, MA, NV, ND, KY, HI, MS, ME, MD, MT, OK, SC, WI, AK, ID, NM, AR. One state per block is fine; skip any you would have to run twice.

## Why
The manifest says `search_refresh` is true for all 52, but 40 groups had zero rows at 14:49 UTC, and 25 states are only "covered" without counts. I will mark a state green only on a count you printed.

## Not authorized
Any refresh or fill (CLI or route), any scrape or archive, any restart, any manifest change, any LegBot start, any write of any kind. This request does not touch Ramon's open question about a manual fill (`f167387`); it only asks for numbers.

Voatz off. No go is stated.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
