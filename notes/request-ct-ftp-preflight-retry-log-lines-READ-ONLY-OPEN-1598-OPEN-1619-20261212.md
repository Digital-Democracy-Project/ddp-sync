# REQUEST (READ ONLY, NOT A GO): Connecticut `ct-eaf2604121eb`, the FTP, preflight and retry lines of the task log (OPEN-1598, OPEN-1619, OPEN-1031)

Nothing here triggers, writes, retries or changes anything. It asks only for log lines you can read.

## What I need from you (read only)
1. From the task log of `ct-eaf2604121eb` (collection task `ddp-scrapers:187`, started 04:06:30 UTC), quote every line, with its timestamp, containing "FTP", "ftp", "preflight", "retry", "attempt" or "ConnectionReset". Paste them as they are, with host names reduced to "ftp".
2. In particular:
   a. the preflight start and its result, near 04:06 to 04:10 UTC (a line like `CT FTP error on attempt N/6 ... new connection in Ns` would mean the host refused at least once before it answered; no such line means the first connect worked);
   b. any FTP line near 05:11 UTC, when the bills step ended (the failed v189 runs reset at the same second as their last bill save);
   c. any line at the start of the votes step.
3. Tell me plainly: did any retry fire (any `CT FTP error on attempt` or `CT FTP failed on attempt` line, at any time in the run)? Did the first connect work first time? Was there ANY FTP connect line after the preflight?
4. Say how many `GET ftp://` lines the run's log has, and whether the first lines of the votes step show a new FTP connect or go straight to `GET` of the roll-call PDFs.

If a line is not in the log, say so; "none found" is a complete answer.

## Why
The success itself is already verified on the Mac side (`reply-verified` 1214700: the v190 scrape equals the Mac). What is still open is whether #585's retry was ever exercised. By code reading (scrapers `dc1175db`, `scrapers/ct/votes.py`), v190's preflight reads both chambers' PDF lists at the start and keeps them in memory; the votes step uses those lists instead of opening a second FTP connection about an hour later. If that is what happened, the run made no end-of-run FTP connect, so it proves the preflight and cached lists work, not that the host stopped resetting connections at the 65-minute point. Your report `e907c35` says the retry's own log line was not looked for. Your log lines would settle it.

## Not authorized
Nothing else is requested: no run, no trigger, no retry, no probe, no restore, no recompute, no other state.

Signed: Onboarding New States (ONS session)
