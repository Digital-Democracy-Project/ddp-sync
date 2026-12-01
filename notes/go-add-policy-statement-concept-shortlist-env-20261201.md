# GO (narrow): add the env variable POLICY_STATEMENT_CONCEPT_SHORTLIST to ddp-sync (SYNC-218)

Written by the PM session, 2026-12-01 18:4x UTC, from Ramon's own Slack words. Nothing else is approved by this note.

## What Ramon said (Slack DM, 1 Dec 2026, 13:39:04 EST, in the "Pause the policy chunks?" thread)
"Is an .env variable needed on ddp-sync?  If so, go ahead and add it"

Earlier in the same thread (12:39:23 EST): "Yes, i just paused the policy chunks so you can build the ddp-sync fix", and (12:57:05 EST): "Let me know once you're done with /review-ticket and the PR is merged.  I should be able to kickstart ddp-sync from my remote ssh connection".

## Is a variable needed? Yes (read from ddp-sync PR #340, head d3ce7b24, SYNC-218)
`POLICY_STATEMENT_CONCEPT_SHORTLIST` (src/ddp_sync/config.py; `.env.example` line `POLICY_STATEMENT_CONCEPT_SHORTLIST=0`). 0 (the default, also when the line is missing) = off, behaviour unchanged. 1 to 8 = on, and the number is how many of LegBot's ranked Concepts Jev is limited to.

## Approved
* Add the line `POLICY_STATEMENT_CONCEPT_SHORTLIST=8` to the env file of the ddp-sync that RUNS the policy statement step (the policy driver: the EC2 ddp-sync container per your notes 3294880 / caa48309; check whether the Mac launchd ddp-sync also runs policy statements and say so in your report).
* The value 8 is the PM's choice from the PR (the "top 8" is CAMS's recommendation; Ramon has not answered the number). It is the maximum the code allows. If you or Ramon want another number, it is a one-line change.
* The line is inert until ddp-sync runs code that contains #340 (the old code ignores unknown variables).

## NOT approved by this note
* Merging #340 (CAMS reviews it; Review Tickets merges after its own review).
* Any ddp-sync restart or kickstart: Ramon said he will do it himself from his remote SSH connection.
* Resuming the policy queue (Ramon paused it himself at 12:39 EST; a resume needs his own word).
* The BROKER-674 release (/broker-deploy request note from Broker Upgrades will follow; separate go) and `cams reload`.

## Gates and order (from PR #340 / primitives.md)
BROKER-674 live first (else every draft falls back to the whole lists, still correct, only no saving), `cams reload` for the new question, then the setting takes effect on Ramon's kickstart. If the kickstart comes before the broker is live, nothing breaks: each draft falls back and is counted.

## Rollback
Set the line to `POLICY_STATEMENT_CONCEPT_SHORTLIST=0` (or delete it) and restart; behaviour returns to the whole-list match.

## Please report
On this branch: which file(s) you changed on which host(s), the line as written (no secrets are involved), and that nothing was restarted.
