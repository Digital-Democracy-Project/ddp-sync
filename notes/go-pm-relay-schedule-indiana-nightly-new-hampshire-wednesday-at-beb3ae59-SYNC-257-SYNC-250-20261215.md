# GO (PM relay of Ramon's own words): ddp-sync schedule at main beb3ae590d563bfc9f75b0c29ff2ac92baae066c: Indiana nightly and New Hampshire Wednesday entries

**When:** 2026-12-15 about 00:25 UTC (PM session host clock; written about 00:55 UTC after the merges)

## His exact words
* Indiana: "Yes, Indiana on with the nightly schedule (Recommended)" (SYNC-257, merged #399 -> 78d017df: `in: {floor: nightly, start_utc: "01:30"}`).
* New Hampshire: "Yes, New Hampshire on, Wednesdays (Recommended)" (SYNC-250, merged #397: `nh: {floor: weekly, day: wednesday, start_utc: "12:00"}`).

## What is approved
Put the two schedule entries into effect from ddp-sync main **beb3ae590d563bfc9f75b0c29ff2ac92baae066c** (schedule tests 7 pass; the diff against `07b4b170` is only these two entries and their test rows). They take effect together with the ddp-open-states manifest rollout (separate note), which makes both states `live`.

## What is NOT approved
Any other schedule entry (Delaware #395, Vermont, West Virginia, Ohio, Texas, New York timing drafts stay held); a service restart: if the schedule needs a ddp-sync restart rather than its own reload (SYNC-232, not verified), prod asks Ramon for his words at its host first; any scrape trigger.

## Gates
* Prod's own checks of what is running; first scheduled runs are Indiana 01:30 UTC (about 45 to 50 minutes, ends before Washington 02:30) and New Hampshire the next Wednesday 12:00 UTC. Voatz stays OFF.

## Rollback
Remove the two entries (revert to `07b4b170`'s schedule); needs Ramon's own go.

## How this note came about
Ramon answered these pop-ups himself in the Project Manager session (his `/go` run) at the time above. This note is the PM's relay of his own words under the PM GO-note exception (never broader than he said). Review Tickets merged the pull requests named below; nothing is deployed. The prod agent still checks what is running first and asks Ramon at its own host if it wants his words there.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
