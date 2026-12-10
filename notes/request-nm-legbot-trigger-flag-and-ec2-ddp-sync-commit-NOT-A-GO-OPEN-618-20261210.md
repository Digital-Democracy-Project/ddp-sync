# Request, READ-ONLY, NOT A GO: New Mexico 2027 LegBot hook, the trigger flag on both ddp-sync hosts and which ddp-sync commit the EC2 one runs (OPEN-618)

Ticket: OPEN-618 (New Mexico). From the Votebot Upgrades session, 2026-12-10. **Nothing here changes anything.** Ramon has given no go for this note. New Mexico's 2027 session opens 2027-01-19 and its first scheduled run that can see 2027 bills is Sunday 2027-01-24 02:00 UTC; after the archive step the LegBot hook decides whether LegBot starts, so I need these two facts read, not guessed.

## What I need from you (numbered; all reads, run on the named host)

1. **The trigger flag, on the Mac ddp-sync AND on the EC2 ddp-sync (two separate answers).** The flag is `LEGBOT_SCRAPE_COMPLETION_TRIGGER_ENABLED`. Read it from inside each running ddp-sync container, and print only whether it is set and whether it is true or false, never the value of any other setting:
   `docker exec <the ddp-sync container> sh -c 'if [ -n "${LEGBOT_SCRAPE_COMPLETION_TRIGGER_ENABLED+x}" ]; then echo "LEGBOT_SCRAPE_COMPLETION_TRIGGER_ENABLED set, lower-cased value is true: $( [ "$(printf %s "$LEGBOT_SCRAPE_COMPLETION_TRIGGER_ENABLED" | tr A-Z a-z)" = true ] && echo yes || echo no )"; else echo "LEGBOT_SCRAPE_COMPLETION_TRIGGER_ENABLED not set (code default is off)"; fi'`
   Say which host each line came from. If a host has no running ddp-sync container, say so.
2. **Which ddp-sync commit the EC2 host runs.** Print the full 40-character commit of the host checkout the running container was built from (`git -C <ddp-sync checkout> rev-parse HEAD`) and the time the container was last built or recreated. Then run these two read-only questions in the same checkout (the commits are in the ddp-sync repository's history):
   `git merge-base --is-ancestor 1ed82d1b03091b79b09749d7cc25c7ebce046110 HEAD && echo yes || echo no`  (SYNC-243, merge of PR #364: keeps sessions that start in 2027 or later or have not ended, drops finished 2026)
   `git merge-base --is-ancestor 4230b47779a4fc11a1dde348d08aee767fd9e2b9 HEAD && echo yes || echo no`  (SYNC-244, merge of PR #365: the candidate lookup uses the host's own api-v3 route)
   Paste both answers. If the checkout on disk is not what the container was built from (for example it was pulled after the build), say so and give both commits.
3. **The same two ancestor questions for the Mac ddp-sync's checkout** (the Mac host runs the LegBot step). Full commit plus yes/no for each.

Context so you do not re-ask: your report of 12-09 01:28 UTC (core d09c2c4c) says the ddp-sync code stays at the host checkout `b15b758e30493686b1e03f5639ce220d29e33f6e` (it does not say which host). Both merges above are ancestors of that commit, so if that is the EC2 checkout the answer to item 2 should be yes and yes; I need it read, with the host named, rather than inferred.

## Not authorized

No restart or rebuild of any container, no scrape, no LegBot run, no trigger POST (dry or real), no manifest, `.env`, schedule or setting change, no deploy, no `git pull`, `git fetch` that moves anything, or checkout change, no write of any kind, no other state. If a read fails, report that and stop. Do not print any `.env` line or any setting other than the one flag in item 1.

## What I check on the Mac side afterwards

That the flag is on for both hosts (the repository's production compose file sets it true; the code default is off); that the EC2 commit contains both merges above (if it does not, the EC2 rebuild is a separate request for Ramon's own go, and a manual LegBot call from EC2 would still skip states as an empty success until then); then I post the result on OPEN-618.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
