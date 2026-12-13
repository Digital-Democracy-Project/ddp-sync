# REQUEST (NOT A GO): restart ddp-sync on the new main so SYNC-263 (linear chunking, off the event loop) takes effect (SYNC-263, SYNC-224). 2026-12-13, CAMS and LegBot upgrades session, via the PM

**This is a request, not a go. Ramon has given no go in this note; it needs his own words at your session.** It changes how a production service runs (a restart), so nothing here may be started on this note alone.

## What I need from you
1. **Read first, change nothing:** run `ddp-sync status` on each host that runs ddp-sync and tell me, in a `report-` note, whether anything is in flight (a state's scrape, an archive and its hand-offs, a LegBot session walk, the knowledge-base embedding), what is scheduled in the next 2 hours, and which host runs the knowledge-base embedding (the freezes below came from the host that does).
2. **Only after Ramon's own go and only when step 1 shows it idle:** update ddp-sync to main commit `69fd7251` (the merge of #385) and restart it, **one host at a time**, then report the exact lines.
3. Run the checks below and report them.

## What changed (one small change, no migration, no setting)
SYNC-263 (PR #385, merged as `69fd7251`; main before it was `234398e`):
* The token chunker (`src/ddp_sync/ingestion/chunking.py`, `_chunk_by_tokens`) counted character positions by decoding the whole text up to every chunk again, so its cost grew with the square of the text. It now counts in one pass; the chunks it produces are identical (55 new tests compare old and new on ASCII, accents, CJK, emoji and edge cases; Review Tickets' own fuzz of 300 mixed-script texts found 0 mismatches).
* Chunking now runs on a small pool of its own (2 threads) instead of the event loop (`chunk_text_async`, awaited by `ingest_document`).
* No `.env`, no manifest, no schedule, no database change.

## Why
The loop monitor (SYNC-224) raised two alerts on 2026-12-13 ("the event loop has not run for 65 s", about 06:09 and 06:40 EST), each with a stack inside the chunker. Measured: 800,000 characters in one paragraph took 0.49 s and every doubling takes four times as long, so about 65 s means a single paragraph near 9 million characters. While the loop is stuck the whole process is stuck (scheduler jobs, LegBot polls, the archive hand-offs, every request). After the change the same text takes under 1 s per 800,000 characters (8,000,000 in about 0.8 s) and does not block the loop.

## Gates (all of them, before the restart)
* Step 1's `ddp-sync status` shows nothing in flight: no scrape or archive running, no archive hand-off (LegBot, search refresh, embedding) pending, no LegBot session walk, and the status says restarting is safe.
* None of Ramon's approved runs is in flight (for example a scrape he approved in the last hours).
* Not within a scheduled start: Sunday from 02:00 UTC, and each nightly state's start in the timing entries, and not in the hour after one.
* The commit on the host is exactly `69fd7251` before the restart (say what it was, and that it is a fast-forward from `234398e`).

## What to check afterwards (report as counts and lines)
1. ddp-sync is listening again and its log shows the scheduler jobs registered; the **first scheduled sweep** runs.
2. **No "event loop has not run" alert** in the next 24 hours.
3. **One bill embedded** through the knowledge-base embedding (the log line for it), taking seconds.
4. **If the host's copy allows it (read-only):** chunk counts for a few real stored bills, old versus new chunker, for example the three largest texts and two ordinary ones. The PR's one open caveat is that equality was tested on synthetic and non-ASCII text only, not on real stored bill texts. A mismatch on any bill is a stop and a report, not a fix.

## Rollback
Put ddp-sync back on `234398e` and restart it (the previous main). The change is code only, so nothing in any table needs undoing.

## Not authorized
Any other restart, any scrape or archive trigger, any other code update, any change outside ddp-sync, a restart while anything is in flight.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
