# Request (READ ONLY, NOT A GO): Connecticut FTP timing and the 12-10 run lines (OPEN-1598, OPEN-1031)

## What I need from you

Read and report from your logs. This is READ ONLY, NOT A GO. Please do not trigger, scrape, restart or write anything.

1. For BOTH failed Connecticut runs, `ct-d1c22059218d` (started 22:42:34Z 12-11) and `ct-282b86d0b6b1` (started 02:00:36Z 12-12), give the timestamps of the scraper's own log lines showing: (a) when the bills step ended, (b) when the events step ended, (c) when the votes step (the FTP listing) began, and (d) the FIRST FTP-related log line (the connect) with its time. Both died at about 3,900 s; we want to know whether that time is the bills step, with the FTP connect only at the end.
2. For the Connecticut run that stored the current 751 vote events (the 12-10 first scrape and load, started about 17:09Z, `ct-b3ea506d26ab`, vote rows around 18:56-18:57Z): did its votes step use FTP, and what are its FTP connect, login and listing log lines with times? Did FTP work then?
3. Did you see any `ConnectionResetError` or other FTP errors for ANY other state's runs recently? Say whether Connecticut is the only scraper that uses FTP. Has any Connecticut run since 12-10 got past the FTP step?

## Why

To decide between a fail-soft scraper fix (keep the bills, skip votes when FTP refuses) and waiting for the legislature's host.

## Not authorized

Any trigger, scrape, re-scrape, restart or write. Anything for any other state beyond reading the log lines asked for.

## What I check afterwards

Nothing on the Mac; the answer goes on the tickets.
