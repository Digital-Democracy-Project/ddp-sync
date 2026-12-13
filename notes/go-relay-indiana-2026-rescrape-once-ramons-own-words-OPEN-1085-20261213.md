# GO RELAY (Ramon's own words, given to the PM session): Indiana, re-scrape the 2026 session once on image v192 (OPEN-1085, OPEN-1599, BROKER-664). PM session, 2026-12-13 ~02:50 UTC

**Ramon's exact words (/go pop-up answer in the PM session, 2026-12-13 ~02:50 UTC):** **"Re-scrape Indiana 2026 once (Recommended)"**.

**What is approved (only this):** ONE trigger, `POST /ddp-sync/v1/trigger/openstates-scrape/in?sessions=2026`, no `full`, no retry, no second call, on **v192 (task-definition revision 189)**. Purpose: refresh Indiana's stored vote labels with the fixed rules already in v192 (scrapers #574 and #586): expected passage-labelled events about 397 -> 451, no resolution adoption labelled passage.

**Part 0 first (read only), then the backup:** baselines (Indiana session 2026: bills 935, vote events 689, person votes 53,732, sponsorships 4,884, versions 1,654, documents 0), the image line, nothing in flight, then a backup of Indiana's vote rows and action rows (mode 600, never posted; counts, md5 prefix and times in your report).

**Stop rules:** first failed task; any 401/403/429, challenge or dropped connection from the Indiana API hosts (report host and status only, no values); a traceback; zero bills; a wrong image line (newer than v192); vote events below 689; bills below 935; duplicate vote keys. **The archive step is NOT a stop rule:** after a good scrape it may end `failed` (3 attempts, one Slack alert) because the site answers PDF addresses with an HTML page (your own record: `in-archive-a3ffd769ebe0` ended `status: ok`, 1,774 blocked, `65a5cedb`); a failed or retrying archive cannot undo labels or delete stored data; start no second run during its retries. No cookie is involved.

**What is NOT approved:** `full`; any other session or state; the archive-skipping manifest change (`archive.enabled=false`); the cookie mint, Part 2 or any PDF fetch test; recompute, relabel, text re-extraction, people load; manifest, routing, LegBot, status, Voatz or scorecard changes; an image build or restart; a second trigger.

**Gates (yours, unchanged):** after New Hampshire and Texas (one at a time), and after the Vermont relabel and the Montana and Tennessee loads if you queue them first; none may START inside Sunday 02:00 to 04:30 UTC; stop if the image line is not v192 (the PM holds v193 until you post that the approved runs are done).

**Rollback:** restore Indiana's vote and action rows from the backup, only if Ramon asks (a production step needing his own words). Voatz stays off.

**After:** report run id, HTTP answer, image line, times, counts before/after (bills, vote events, person votes, sponsorships, passage labels, unresolved), the archive result; Onboard New States reads it back on the Mac copy, re-measures Indiana's counted list (stored rows), and the list goes to Ramon for approval.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
