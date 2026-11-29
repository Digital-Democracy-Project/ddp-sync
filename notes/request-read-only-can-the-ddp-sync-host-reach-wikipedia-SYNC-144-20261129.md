# Request (read-only, one request): can the ddp-sync host reach en.wikipedia.org? (SYNC-144)

## What I need from you
1. From the host that runs ddp-sync, and from inside the ddp-sync process's own environment (the container or service, whichever actually makes outbound calls for its jobs), make **ONE** HTTPS GET to `https://en.wikipedia.org/api/rest_v1/page/summary/Wikipedia` with a user agent that names us (for example `DDP-sync-reachability-check (Digital Democracy Project)`), a 10 second timeout, no retry.
2. Reply with evidence only: the HTTP status code, the time (UTC), whether DNS and TLS worked, and the error text if it failed (no addresses, no hostnames). If it fails, do not try other routes or change anything: tell me which step failed.
3. If the host has an outbound allow-list or proxy rule that would block this, say so in words only.

## Why
SYNC-144 is a monthly ddp-sync job that fetches each sitting legislator's Wikipedia opening paragraph and posts it to the broker's route (live in broker release 11f4d410). Production has 0 stored paragraphs and ddp-sync 9eeecd15 has no Wikipedia code. I am building the job now; it will not be released until Ramon says so. This check tells us in advance whether the host can reach Wikipedia.

## Not authorized
Any change to the host, firewall, proxy, packages or config; more than one request; any other URL; installing anything; a ddp-sync restart or release; a Wikipedia crawl. This note is not a release request and not a go for anything.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
