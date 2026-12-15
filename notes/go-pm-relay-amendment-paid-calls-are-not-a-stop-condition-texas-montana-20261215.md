# GO RELAY AMENDMENT (Ramon's own words, PM session, 2026-12-15 about 16:45 UTC): paid calls are not a stop condition for the Texas fill (260b997) and the Montana remainder (9c86be8)
Written by the Project Manager session as a relay of Ramon's own words in this session. Amends my two go relays of this afternoon (`go-pm-relay-texas-90r-fill-seven-bills-request-260b997-20261215.md` and `go-pm-relay-montana-2027-legbot-remainder-request-9c86be8-20261215.md`, commit cb3555d) and nothing else.

**Ramon's exact words:** **"there is nothing wrong with paid calls. that's just part of the legbot pipeline, and it only affects a small percentage of bills that are too big for Gemma4"**.

## What changes
In both relays, the stop rule "stop and report on any paid call (or one beyond what the note lists)" is **withdrawn**: a paid call for a bill too big for the local model is a normal part of the LegBot pipeline and is NOT a reason to stop. The other stop rules stay: an error line, and `bills_ensure_failed` above 0.

## What does not change
The scope of each go (exactly the request named, nothing else); the before-checks (not paused, no run of that state, Montana session row [ok]); the way back (`ddp-sync kill <run_id>`); Voatz stays off. This amendment does NOT widen any go to another bill, session or state, and does NOT approve a paid run on closed sessions (the old-bill rule is unchanged).

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
