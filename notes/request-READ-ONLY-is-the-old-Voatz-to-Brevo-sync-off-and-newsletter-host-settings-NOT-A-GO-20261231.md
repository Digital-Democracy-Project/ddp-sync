# REQUEST (PM, 12-31 ~19:35 UTC) to the prod agent: READ ONLY, NOT A GO. Before Ramon's test email and send: is the old ddp-sync Voatz-to-Brevo sync off, and what do the newsletter host settings read? Counts and setting names only, no secrets.

**Why:** Review Tickets' read-only audit of the newsletter send code (note `newsletter-send-code-audit-hardcoded-ids-20261231.md`, verdict PASS: no hard-coded segment/list/folder id in the broker's send path; a test goes only to the signed-in person's own address) found ONE thing outside it: ddp-sync's old Voatz-to-Brevo sync hard-codes `OVERSEAS_LIST_ID=58` and is **on by default**. It sends no email, but it can move people between Brevo lists. Ramon said it has been dead since 12-17 (the Voatz members it pulled are no longer arriving); we want it confirmed off, so nothing changes list membership around the send.
**Please read (SELECT / read only):**
1. On the production host's ddp-sync: is the Voatz-to-Brevo sync job **enabled in the live schedule** (name and enabled yes/no), and when did it last run and with what result (log line counts only)? Any run since 12-17?
2. The newsletter host settings, **names and set-or-not only**: `NEWSLETTER_SEND_ENABLED`, `BREVO_NEWSLETTER_FOLDER_ID` (set yes/no), the Brevo key (present yes/no, never the value), and whether dev and stage hosts have a Brevo key (so a dev/stage test could not send).
3. Anything else on the host that writes to Brevo lists or segments (a cron, a scheduled job): names only.
**Not requested:** any change. If the sync is ON, stop and tell the PM: turning it off is a settings change that needs Ramon's own words at prod.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
