# GO (relay of Ramon's own words, PM session): Massachusetts, keep testing with the existing probe launcher (OPEN-1601, OPEN-68)

**Ramon's own words, 2026-12-12 ~00:50 UTC (pop-up answer in the PM session, to "What should happen about Massachusetts?" after prod's report `42f0474` that the one-request test could not be run):** "keep testing with the probe until you figure it out".

**Approved:** probe runs of the existing launcher (`probe-on-fargate`, the onboarding probe: a practice run that saves nothing) for **Massachusetts only**, to find out why the cloud scraper's first request to the Massachusetts site times out. **One run now.** Read its connection lines and first-request result back on this branch. If it still does not explain the timeout, the PM relays his same words for the next run (one run per note); stop and report instead of repeating blindly if a run shows a block, a ban notice or an HTTP error from the site.

**NOT approved:** a Massachusetts scrape or load, any other state's probe, any write, a retry loop, a launcher change, the earlier one-request test (his answer replaces it; relay `a03b588` stays as context). The prod agent still checks what is running first (nothing else in flight on that launcher) and stops on any difference.

**Gates:** the identifying client name and pacing the launcher already uses; the scraper image the launcher uses today (read it first and say which).
**Rollback:** nothing is written, so nothing to undo. Voatz stays off.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
