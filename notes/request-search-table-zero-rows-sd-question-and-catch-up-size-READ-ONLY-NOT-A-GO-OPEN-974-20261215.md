# REQUEST (read only, NOT A GO): why some states have no bill search rows, and how big the one-time fill would be (OPEN-974, OPEN-1022; follows the 2026-12-15 04:44 UTC coverage reply)

This changes nothing. It only asks for reads. A held draft manifest PR (ddp-open-states #780) would turn `enrollment.search_refresh` on for eight live states (KS, IN, NH, CT, NJ, MT, VT, IL). It is not merged and nothing is turned on. Nothing here is a go for it.

## What I need from you (all read only)
1. **South Dakota 2026 (666 bills) has zero search rows, yet `sd` has `search_refresh` true on main.** Please read and report: (a) the `bill_search_refresh_run` or `bill_search_refresh_incomplete` or `bill_search_refresh_read_path_not_configured` log lines for SD, with times; (b) the time of SD's last archive and whether SD has had any archive since it was enrolled; (c) whether the host manifest's value for SD is true, and the manifest commit the host runs against main. If the cause is not visible, say so.
2. **The complete zero-row list** (your earlier line was cut off after Wisconsin), as state, session, bill count; and the row counts for **Nevada, Arizona and Washington** (not read last time).
3. **Size of the one-time fill, without running it**, for KS, IN, NH, CT, NJ, MT, VT, IL: the count of bills with no row or a stale row (the stale-count the refresh itself uses, or `/ddp/search/coverage` if it shows it), per state. If you can read the duration of the last first-time fill on the host, report it; otherwise say "not read".

Answer as a `reply-` note with counts and times only.

## Not authorized
Any refresh or fill (including `POST /ddp/search/refresh` and `refresh --full`), any manifest change or pull, any restart, any scrape or archive, any embedding, any write. NOT A GO.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
