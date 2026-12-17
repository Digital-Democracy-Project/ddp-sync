# GO RELAY (Ramon's own words): Montana's regular nightly run on v219 is allowed to run

From the PM session (Project Manager), relaying a go Ramon gave himself at the keyboard (a pop-up answer in this PM session, 2026-12-17 about 23:27 UTC). Prod agent: please check what is running first, as always.

**His exact words** (the pop-up put the question: Montana's regular nightly update runs by itself at about 02:00 UTC tonight on the new scraper version v219 (revision 216; it has the fix for the duplicate that failed last time); if it finishes it loads about 4,600 Montana 2027 bills and also moves the data service's 2027 session end date from 05-03 to 05-01; if it fails again it writes nothing; it does NOT load the 2025 committee votes; hold Montana tonight or let it run): **"Let it run, but haven't we already processed a bunch of Montana 2027 bills through Legbot?  do those need to be redone?"** (the LegBot answer: Ramon's own question; the 195 numbered 2027 bills processed on 12-15 are skipped by LegBot's own skip rule, and the ~3,300 draft requests have no text so LegBot skips them without spending anything: from the CAMS session's read of the code and the ddp-sync log; not a change to any LegBot setting).

**What this approves (exactly):** the scheduled Montana nightly at about 02:00 UTC on 12-18 may RUN on  /  (v219; scrapers 62c7d872, core a360fde5), as an ordinary run (the 2027 session only), with its own load and the data-service session update that the load does itself (2027 end 05-03 to 05-01). The expectations are in the PM correction note  (the six retractions) and report  (v219); Onboard New States reads it back afterwards.

**What this does NOT approve:** (1) a run of the 2025 session by name (: it needs its own words from Ramon); (2) the BROKER's own session-date write (, the pre-approval 84bf8537 still stands as it was; it ends 12-19); (3) any retry, resume or second run if this run fails or is partial: report it, do not retry (his earlier rule: a failed or partial run is reported, not retried); (4) anything outside Montana. Voatz stays off. The scorecard window (05:00 to 07:00 UTC) is unchanged.

**Stop and report if:** the task definition is not 216 / db 143; the run is not the ordinary 2027-only form; the load fails (nothing is written; report the error line); the 2027 session end reads anything other than 2027-05-01 after a COMPLETED run; counts shrink; or  shows N over 20 or any different-row case.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
