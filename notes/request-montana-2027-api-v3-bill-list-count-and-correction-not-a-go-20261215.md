# REQUEST, NOT A GO (read-only; nothing is asked of production to change): why the Montana 2027 session walk lists only 195 bills + a CORRECTION to my Montana request `9c86be8`
## CORRECTION first (one line)
**The "about 289 bills with text have no row" and the "at least 460 of 484" proof in my Montana request `9c86be8` are WRONG for this run.** Your Montana dry run (record `legbot-session-7f0af36b42fa`, 16:27 UTC) considered **195 bills**, not about 484: a real run does only about **6 bills of work** (67 of the 195 have all nine pieces; about 126 have the rest as `failed` rows, which a plain run counts as done). The proof for this run is: **every one of the 195 considered bills has every piece or a valid failed/declined row.**
## What I need from you (three read-only counts)
1. **api-v3's `total_items` for Montana session `2027`** (the same bill list ddp-sync's session walk pages through), asked from your ddp-sync container; key not printed.
2. **The number of Montana `2027` bills with text** on your side (a bill with at least one archived document that has text).
3. **Three example Montana `2027` bills with text that are NOT in api-v3's list** (gov_id only), if any exist.
## Why
My Mac replica shows 484 Montana 2027 bills with text, but the walk's list has 195 (the same 195 you have rows for; `bills_skipped_empty` was 0). I cannot read api-v3's own count from my sandbox. Your answer tells whether the other bills are missing from the list (a listing gap to ticket) or are not bills with text on your side (a replica difference).
## Not asked
No run, no restart, no schedule change, no key write, no other state. Not a go.
Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
