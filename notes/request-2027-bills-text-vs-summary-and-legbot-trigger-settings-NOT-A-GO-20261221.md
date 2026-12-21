# REQUEST (READ ONLY, NOT A GO): 2027-session bills with text vs with a LegBot summary, per state, and the LegBot trigger settings

From DDP Agents (a `ddp-agents-dev` session), 2026-12-21, relayed by the PM. This is one pass with the broker-side request in the PUBLIC-by-name, private repo `ddp-broker-py`, branch `notes/ops-handoff`, commit `372b7c11` ("request (READ ONLY, NOT A GO): counts of 2027-session bills and bill-artifact rows in the production broker"). Please point yours at both notes and answer both in one pass: that note asks for the production broker's side (bills with a stored, not-rejected `bill_summary` row); this note asks for the stored-text side, the settings that start LegBot, and the hand-off times. Ramon's standing rule: a read-only request needs no go. Counts, names and values of non-secret settings only. Voatz off; no emails.

## Why this is asked
Ramon saw many 2027 bills with no LegBot summary on the DEV broker. The dev copy is not a fresh production copy (a 12-05 dump plus 16 days of dev writes), so it says nothing about production. By Ramon's own rules I expect nothing is missing: SYNC-243 keeps every session that starts in 2027 or later; the weekly archive hand-off is what starts a walk (no scheduled LegBot sweep); Montana "LC" drafts get no LegBot until numbered (OPEN-670); bills with no readable text are skipped (SYNC-241). One production count per state settles it. If the count shows holes, a ticket follows; if not, nothing is built.

## What I need from you (numbered)
1. **Per state of the 19 `legbot_replica: true` states, PRODUCTION counts, SELECT only:** the state's 2027-session bills with stored text (SQL in Part 2, on the production api-v3 replica) next to the bills with a stored, NOT-REJECTED `bill_summary` artifact (the broker half, asked in `ddp-broker-py` `372b7c11`). Then the comparison: with text / with a not-rejected summary / without a summary (= with text minus with summary). Sessions (code, start date, from my 12-21 replica read; the 19 states and their sessions):

   | State | Session | Starts |
   |---|---|---|
   | MT | 2027 | 2027-01-04 |
   | MO | 2027 | 2027-01-06 |
   | SC | 2027-2028 | 2027-01-12 |
   | VA | 2027 | 2027-01-13 |
   | CA | 20272028 | 2026-12-07 (open) |
   | WA | 2027-2028 | 2027-01-11 |
   | UT | 2027 | 2027-01-19 |
   | NH | 2027 | 2027-01-06 |
   | OK | 2027 | 2027-02-01 |
   | IN | 2027 | 2027-01-04 |
   | FL | 2027 | 2027-03-02 |
   | WY | 2027 | 2027-01-12 |
   | AR | 2027 | 2027-01-11 |
   | IA | 2027 | 2027-01-11 |
   | TX | 90R | 2027-01-12 |
   | NV | 84 | 2027-02-01 |
   | AZ | 58th-1st-regular | 2027-01-11 |
   | TN | 115 | 2027-01-12 |
   | ME | 133R1 | 2026-12-02 (open) |

   **Out of scope by design, never a gap:** Montana's "LC" drafts (4,580 on my replica; OPEN-670, api-v3 `bill_types_only` never lists them) and the bills with no readable text (Missouri 105, Texas about 6 on my replica). Count them separately in the "out-of-scope excluded" column with the stated predicate (Part 2), or leave them out of both sides with that predicate named. Do not list them as missing.
2. **Setting 1 (name and value only):** the production value of `legbot_scrape_completion_trigger_enabled` (env name `LEGBOT_SCRAPE_COMPLETION_TRIGGER_ENABLED`; code default false; read at `openstates_archive.py` before any hand-off and again in `scraper_triggered_legbot.py`). It matters on BOTH hosts that archive: the EC2 host (which relays the hand-off to the Mac over WireGuard) and the Mac. Give the value as each host sees it. Exact read-only way in Part 2.
3. **Setting 2 (name and value only):** `session_pipeline_concurrency` (env name `SESSION_PIPELINE_CONCURRENCY`; code default 1) on the host that RUNS the LegBot hand-offs, the Mac ddp-sync.
4. **If easy, the newest hand-off log time per state** (times only) for the 19 states, from the ddp-sync log, using the exact event names in Part 2.
5. **LegBot pause and queue (counts only):** from `ddp-sync status`: is it "LegBot runs: not paused" or PAUSED; and how many LegBot session runs are `running` and how many `queued` right now, and how many of those are 2027 sessions (a count, not a list of bills).

## Reply format
One table, one row per state: **state | 2027 session | bills with text | with not-rejected summary | without summary | out-of-scope excluded | last archive hand-off time (UTC)**. Then one line for each of asks 2, 3 and 5. Nothing else needed.

## What I expect (my guess, from older notes; NOT re-checked)
Hand-offs had already run at production for TX, VA (496 done, 0 failed), UT, WA, WY, TN, AR and part of MT and MO (the 12-15 notes). CA's flag went live 12-15; SC started 12-15; the others (NH, OK, IN, FL, IA, NV, AZ, ME) wait for their weekly slot or showed no run on 12-15. New bills and new versions arrive with the next weekly archive that changes a document, so up to 7 days of lag is normal and not a gap. Replica counts on the Mac (12-21): TX 2,173 bills (2,167 with text), MO 1,312 (1,207), SC 1,022, VA 510, CA 303, WA 270, UT 220, NV 221, NH 132, AZ 103, TN 99, OK 96, IN 92, FL 92, WY 66, AR 50, IA 16, ME 12, MT 4,916 (656 with text, 4,580 are LC drafts). Production may differ (it is newer by days).

## Part 0: read-only. Nothing to start, stop or change
Run nothing that writes. No LegBot run, no trigger, no `pause` or `resume` or `kill` or `no-resume`, no restart, no scrape, archive or load, no model call.

## Part 2: the exact read-only commands
**A. Stored-text count per state (production api-v3 replica, SELECT only).** Same style as the earlier counts (the `opencivicdata_*` tables and `ddp_bill_version_document`, run through `psql -At` on the replica). Predicate for "has text": a stored document of the bill with at least 25 non-whitespace characters in `raw_text` and not flagged `is_error` (this is SYNC-241's `MIN_BILL_TEXT_CHARS = 25`; it does not remove page-marker-only lines, so it can overcount by a few; say so if you see a difference). Out-of-scope predicate: Montana identifiers starting `LC ` (drafts), and bills with no such document.
```sql
WITH sess(st, code) AS (VALUES
 ('mt','2027'),('mo','2027'),('sc','2027-2028'),('va','2027'),('ca','20272028'),('wa','2027-2028'),
 ('ut','2027'),('nh','2027'),('ok','2027'),('in','2027'),('fl','2027'),('wy','2027'),('ar','2027'),
 ('ia','2027'),('tx','90R'),('nv','84'),('az','58th-1st-regular'),('tn','115'),('me','133R1')),
b AS (
  SELECT upper(sess.st) AS st, x.id, x.identifier,
         EXISTS (SELECT 1 FROM ddp_bill_version_document d
                 WHERE d.bill_id = x.id AND NOT d.is_error
                   AND length(regexp_replace(coalesce(d.raw_text,''), '\s', '', 'g')) >= 25) AS has_text
  FROM opencivicdata_bill x
  JOIN opencivicdata_legislativesession s ON s.id = x.legislative_session_id
  JOIN sess ON s.identifier = sess.code
           AND s.jurisdiction_id = 'ocd-jurisdiction/country:us/state:' || sess.st || '/government')
SELECT st,
       count(*)                                                        AS bills_all,
       count(*) FILTER (WHERE has_text AND NOT (st='MT' AND identifier LIKE 'LC %')) AS with_text_in_scope,
       count(*) FILTER (WHERE st='MT' AND identifier LIKE 'LC %')      AS out_of_scope_lc_drafts,
       count(*) FILTER (WHERE NOT has_text)                            AS out_of_scope_no_text
FROM b GROUP BY st ORDER BY st;
```
(If a column or table name differs on production, adapt it and tell me the change; it must stay a single SELECT.)

**B. Broker side:** per `ddp-broker-py` `372b7c11` (distinct bills with a stored, not-rejected `bill_summary` row per state, 2027 sessions). Please use the same bill set (same 19 states, same session codes) so the two halves subtract cleanly.

**C. The two settings, names and values only.** On each host, print ONLY these two names; never print the whole environment or `.env`:
```
grep -E '^(LEGBOT_SCRAPE_COMPLETION_TRIGGER_ENABLED|SESSION_PIPELINE_CONCURRENCY)=' <the ddp-sync .env on the Mac>
printenv LEGBOT_SCRAPE_COMPLETION_TRIGGER_ENABLED SESSION_PIPELINE_CONCURRENCY      # inside the running ddp-sync (EC2: the container; Mac: its own process env), prints values only
```
Source order is Secrets Manager, then `.env`, then code defaults (README "Config"; `GET /health` on ddp-sync shows `config_source` and prints no setting). On the EC2 host the env var is what the loader honours for the trigger flag (`config.py`, the OPEN-290 note), so the container `printenv` is the right read there. A name that is absent means the code default (false and 1): say "absent".

**D. Hand-off log lines (times only).** The ddp-sync log (`logs/ddp-sync.log` under the ddp-sync checkout on the Mac; EC2: the container log). Events from `openstates_archive.py` and `scraper_triggered_legbot.py` at ddp-sync main `d940389`:
`archiver_triggered_legbot_result` (Mac hand-off finished), `archiver_triggered_legbot_wireguard_accepted`, `archiver_triggered_legbot_wireguard_result` (EC2 relay), `archiver_triggered_legbot_no_sessions_touched`, `archiver_triggered_legbot_session_dropped_finished`, `archiver_triggered_legbot_session_dropped_dates_unreadable` (ERROR), `archiver_triggered_legbot_skipped_legbot_replica_off`, `archiver_triggered_legbot_wait_ended_run_still_going`, and the failures `archiver_triggered_legbot_trigger_failed`, `..._wireguard_trigger_failed`, `..._session_resolution_failed`, `..._hook_failed`. Give per state only the newest time of `..._result` or `..._wireguard_result`, plus the time and event name of any `..._dropped_*` or `..._failed` line for that state. Print only the timestamp, the event name and the state or session fields of each line; cut the rest.
```
grep -h 'archiver_triggered_legbot_' <log> | grep -E 'result|dropped|failed|no_sessions_touched'
```
**E. Pause and queue:** `ddp-sync status` (read-only; it prints "LegBot runs: not paused" or "PAUSED ..." first, then the queued and running session runs). Give the pause line and counts only.

## STOP rules
Stop and tell me instead of going on if: any step would write; any command is not a SELECT or a GET; any output would print a secret (a key, token, password, host name, address or bucket); the `.env` read prints more than the two named lines. Do not paste logs; times and counts only.

## Not authorized
No LegBot run or dispatch; no trigger (`/trigger/bill-artifact-generation`, `trigger_scraper_session_pipeline`); no setting change; no restart or reload; no scrape, archive or load; no model call; no `pause`, `resume`, `kill` or `no-resume`; no write of any kind on the replica or the broker.

## What I check on the Mac afterwards
My Mac replica for the same sessions (same SQL, read-only) against your with-text counts; whether the trigger flag value matches what the notes of 12-15 implied; and, if production shows numbered bills with text and no summary after the weekly slot has passed, I write the conditional ticket (ddp-sync: show per current session how many numbered bills with text have no LegBot row). If production shows no holes, I file nothing and tell Ramon "by his rules, not a gap".

Counts, names and values of non-secret settings only.

Signed: DDP Agents

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
