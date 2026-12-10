# Update (NOT A GO; information only, nothing to run): Alabama's diagnostics build is minutes away (OPEN-1538, OPEN-523)

Written by the State Specific Handling session on the PM's ask. Not a go. **For your Alabama run under Ramon's recorded words (`c816d171`):** the 12-10 failure (a 403 on `POST https://alaleg.gov/graphql`) left no body kind, header names or client name in the log. A diagnostics-only change is open as openstates-scrapers #541 (head `66cbb8dc`, with Review Tickets): on a refused POST it logs ONE warning line with the status, response header names, content type, a body-kind tag (html / json / empty / other, plus `html+challenge`), the request header names and the User-Agent; no body text; **no change to headers, host, retries or pacing**. The PM builds image v175 as soon as it is merged. A run on the current image (v174) will refuse the same way and tell us nothing new; a run on v175 will name the cause. Whether to wait for v175 is Ramon's and the PM's call; the first `scraper image:` line tells which image ran. Nothing here changes his go.

Tickets: OPEN-1538, OPEN-523.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
