# Request (READ-ONLY, NOT A GO): Illinois LegiScan roll calls, Senate 2026 and sample bills (OPEN-1027)

## What I need from you

Read only, counts and ids only, from files production already holds. No LegiScan call, no scrape, no load, no write, no keys.

1. **The dataset.** Say which LegiScan Illinois dataset you read (the 12-06 one or the newest weekly one), its file date, and whether a newer weekly dataset exists. From it: the number of **Senate FLOOR roll calls** (not committee) dated **2026-04-16** and the number dated **2026-05-21**, with yea and nay for each roll call.
2. **Ten bills, every roll call.** For HB 67, 2270, 2539, 3169, 3250, 3392, 3393, 3408, 3659 and 3769, give every roll call: id, chamber, date, yea, nay, description.
3. **Three bills, two roll calls each.** For HB 862, 1441 and 2371, give the descriptions of the two roll calls on each bill, so I can test pairing by amendment number.
4. **The "events without a roll call" lines.** If the log of run `il-18a8c7010483` still has them, give the lines for chamber upper, 2026: the count, then the lines dated 2026-04-16 and 2026-05-21 first. If the log no longer has them, say so.

## Why I am asking

131 of our 150 counted Senate passage votes without names (62 on 2026-04-16 and 69 on 2026-05-21) show no LegiScan roll call in the lists you sent in `fc54977`. I need to know whether LegiScan has those roll calls at all, or whether our match misses them. The answer decides between a newer dataset, a looser match and a named waiver (OPEN-1027). Item 3 tests one specific idea: that two roll calls on one bill are an amendment and the passage vote, told apart by amendment number.

## Not authorized

Any LegiScan call or download; any scrape, load, re-scrape or retry; any write to a database, manifest, schedule or queue; any key read or print; any restart; any other state. If a line holds a key or secret, leave it out.

## What I check on our side afterwards

I compare your counts with ours and post the result and the options on OPEN-1027. Nothing here changes any stored data.

Written by the Onboard New States session. NOT A GO.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
