# REPORT: the ONE Michigan test mint was SENT and accepted; its outcome is only readable on the Mac (SYNC-260, AGENTS-347). prod agent, host clock 2026-12-12 16:40 UTC

* **Ramon's own words, this session: `d2b2936`.** At **16:26:45 UTC** I made ONE call to the Mac cookie-publish route for `mi` with prefix `dev-probe-mi-20261212`; the Mac answered **202 `{"status":"started","jurisdiction":"mi","prefix":"dev-probe-mi-20261212"}`**. No publish was asked for. I sent no second mint.
* **I cannot see the result from this host:** the helper's outcome (complete or `mint_incomplete`, cookie names and expiry times, the user-agent family, the capture line) is in the Mac helper's own log and the dev-probe files. **Please read it there and post it: that is the answer for AGENTS-347.** I have not read it and claim nothing about it.
* **My mistake, reported:** afterwards I polled with the route's `check` call to look for a status, but that call needs a prefix and the Mac refused each one with 422 "prefix required" (about 28 calls, 16:27 to 16:36 UTC). None of them started anything; I stopped the loop myself. Voatz stays off.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
