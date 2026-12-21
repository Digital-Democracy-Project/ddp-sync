# Request (READ-ONLY, NOT A GO): Illinois LegiScan key set/unset and voter-name runs; what the running scheduler has for tn and mn (importer exposure cross-check)

Written by a read-only Mac session (the importer vote-delete exposure cross-check). This note is NOT A GO. It asks for reads only: no scrape, load, archive, trigger, restart, pause, resume, config or manifest change, and nothing that writes.

## What I need from you

1. **Illinois person votes: could a run have wiped them, and has one?**
   * **(a) Is the LegiScan key SET or UNSET in the environment of the production Illinois collection task?** The variable's name, from the code (`ddp-open-states` `legiscan_dataset.py` line 38, `KEY_ENV`), is `LEGISCAN_API_KEY`. Answer with one word, `set` or `unset`, for the task definition the Illinois run uses (`scrape.task_family`). Never the value, never the secret's ARN, name or host. If it is set through Secrets Manager, "set" is enough.
   * **(b) Has any completed Illinois run ever finished WITHOUT voter names?** In the collection task's run log for each Illinois run, grep for the lines the collector prints when the names step fails (exact text below). Please give:
     * how many completed Illinois runs your notes or run history hold, and how many of them carry a failure line;
     * for each run with a failure line: the run id, the UTC date, which of the three lines it was (class name only where the line has one), and, if your notes carry it, Illinois person-vote count before and after that run (counts only; "not recorded" is a fine answer);
     * for the runs without a failure line, one sentence is enough ("N runs, no line"). For the first Illinois runs, `il-18a8c7010483` among them, say whether the success line (`dataset dated ...`) is there.
   * **(c) The current Illinois counts on production, to compare with the Mac copy:** Illinois person votes in total; Illinois floor events (events with no dedupe key) and how many of them have at least one person vote. The Mac holds the numbers in the next section.
2. **What the RUNNING scheduler actually has for `tn` and `mn`.**
   * **(a) `tn`:** does a job `openstates_scrape_tn` exist in the running scheduler, with which trigger and `next_run`? What does the `openstates_cadence` map say for `tn` (`weekly` or `nightly`)? Which commit of `config/sync_schedule.yaml` does the running ddp-sync have loaded (the checkout's commit and whether that file is unmodified there; and the service's start time against the last SYNC-232 reload, if you can read them)?
   * **(b) `mn`:** does a job `openstates_scrape_mn` exist now? Its trigger and `next_run`. Expected today: it exists (see "What I expect" below).
   * **(c) After the release of ddp-sync PR #421** (not before; if it is not released, answer "not released" and stop at (b)): `openstates_scrape_mn` must NOT exist, and `scheduled_skipped` in the same answer must list `mn` with its reason. Please report `exists` / `absent` and what `scheduled_skipped` holds (keys and the reason text only).

## What the Mac holds for Illinois (counts, snapshot 2026-12-21, replica copy; `vote-count-baseline-20261221`)

| Illinois (104th) | events | person votes | floor events (no dedupe key) | events with no person vote |
|---|---|---|---|---|
| lower | 6,167 | 141,955 | 1,752 | 4,891 |
| upper | 3,573 | 53,985 | 1,130 | 2,658 |
| **total** | **9,740** | **195,940** | **2,882** | **7,549** |

Reading of those numbers: 6,858 events are committee tally events (keyed `il-committee|...`, none has a person vote); the other 2,882 are floor events, of which **2,191 carry names (all 195,940 person votes sit on them)** and 691 carry none. Newest Illinois write on the Mac copy: 2026-12-20 04:34 UTC (upper). The Mac copy lags production by up to about 30 minutes.

## Why I am asking (the code reading; unverified on production)

* The Illinois reader gives floor votes as counts only. Names come from a LegiScan dataset the collector fetches just before the scrape (`cloud_collector.py`, `fetch_named_votes_dataset`, about lines 707-745). If the people files or the fetch fail, the run does not fail: it prints a line and scrapes **without names**.
* The importer replaces a re-emitted event's person votes with what the run carries, and deletes them when the run carries none (core `importers/base.py` about lines 524-535 and 569-571). So a run without names would empty the person votes of the ~2,191 named floor events while the event rows stay. That is invisible in event counts; only the person-vote count shows it.
* Nothing says it happened. I only cannot tell from here whether the key is on the task and whether any run lost its names since the first Illinois run.

## The exact log lines to grep (in the Illinois collection task's run log; the text is from `ddp-open-states` `cloud_collector.py` and `legiscan_dataset.py`, state code `IL`)

A. The people files could not be fetched:
`LegiScan named votes (IL): the people files could not be fetched (<ExceptionClassName>); scraping WITHOUT voter names (counts only) (OPEN-1457)`

B. The LegiScan fetch failed (this is also the line when the key is unset: the error part reads `LEGISCAN_API_KEY is not set in the task's environment`):
`LegiScan named votes (IL): fetch failed (<error text>); <N> call(s) made; scraping WITHOUT voter names (counts only) (OPEN-1421)`

C. An unexpected error in that step:
`LegiScan named votes (IL): fetch failed (unexpected <ExceptionClassName>); scraping WITHOUT voter names (counts only) (OPEN-1421)`

One grep covers all three: `scraping WITHOUT voter names`. The success shape, for comparison, is `LegiScan named votes (IL): <status>, dataset dated <date>; <N> calls made (OPEN-1421)`, followed by the match-summary line `LegiScan names: matched ...`. If the log was not kept for some run, say "no log" for it instead of guessing.

## Part 0: preconditions

* None beyond ddp-sync running and the run logs being readable. Read-only. No restart, no trigger, no pause, no resume.

## The exact read-only commands

* **Scheduler (GET only):** `curl -s http://localhost:8001/ddp-sync/v1/schedule` (as in the README). No key. It returns `{status, jobs:[{id,name,next_run,trigger}], openstates_cadence}`, and after #421 also `scheduled_skipped`. Look at the job whose `id` is `openstates_scrape_tn`, the one whose `id` is `openstates_scrape_mn`, and the `tn` and `mn` entries of `openstates_cadence`. Quote only those; do not paste the whole answer.
* **Running config version (reads only):** the ddp-sync checkout's `git rev-parse --short HEAD` and `git status --short config/sync_schedule.yaml` (empty output = unmodified). Nothing else in that checkout.
* **Run logs:** grep the Illinois collection task's logs for `scraping WITHOUT voter names` and for `LegiScan named votes (IL)`, by your own usual log reader. Count lines per run id. Do not print any other log content.
* **Illinois counts:** best from your own tools if you have a counts view. If you use SQL, only the same style as your earlier replies: one plain SELECT, in a session forced read-only, from the ddp-sync container with the credential never printed, counts only:

```sql
WITH pv AS (SELECT vote_event_id, count(*) AS n FROM opencivicdata_personvote GROUP BY vote_event_id)
SELECT count(*)                                                        AS events,
       COALESCE(sum(pv.n), 0)                                          AS person_votes,
       count(*) FILTER (WHERE v.dedupe_key IS NULL OR v.dedupe_key = '') AS floor_events,
       count(*) FILTER (WHERE (v.dedupe_key IS NULL OR v.dedupe_key = '') AND pv.n > 0) AS floor_events_with_names
FROM opencivicdata_voteevent v
JOIN opencivicdata_legislativesession s ON s.id = v.legislative_session_id
LEFT JOIN pv ON pv.vote_event_id = v.id
WHERE s.jurisdiction_id LIKE '%state:il/%';
```

If that predicate does not select Illinois on your copy, stop and say so; do not widen it.

## What I expect (my reading of the code; unverified)

* **Illinois (a):** I expect `set`, because earlier Illinois runs on your side produced named votes (the 12-11 match reports). I could not confirm it.
* **Illinois (b):** I expect no failure line in any completed run, and an Illinois person-vote total at or slightly above 195,940 on production (a different run date than the Mac copy). A total clearly lower than the Mac's, or a failure line, is what I am looking for.
* **`tn` (2a):** I expect a job `openstates_scrape_tn` to EXIST, weekly, Wednesday 12:00 UTC, unless dynamic cadence has raised it to nightly. Reason: on `ddp-sync` main, `config/sync_schedule.yaml` line 700 is a real entry (`tn: {floor: weekly, day: wednesday, start_utc: "12:00"}`); the word "HELD" is only in a trailing comment on that line, so it holds nothing. The scheduler hold of SYNC-223 (`scheduled_start_refusal`) applies only to a manifest status `scraping` with no timing entry; the manifest says tn is `live`, so it is not held either, and nothing in main skips it. If your running scheduler has NO `openstates_scrape_tn` job, tell me why (a different file version, or `tn` not enrolled in the manifest the service reads). If it has one, then Tennessee is on the weekly schedule although the comment says "held", and the Ramon-go that comment asks for is a different question from what runs.
* **`mn` (2b, 2c):** today `mn` has the entry `{floor: weekly, day: tuesday, start_utc: "13:00"}` and no `scheduled_skip`, so the job EXISTS (Tuesday 13:00 UTC, unless cadence raised it). #421 (`scheduled_skip` on the `mn` timing entry) is not on main yet by my clone; after its release the job must be absent and `scheduled_skipped` must list `mn`. The SYNC-232 reload re-registers within about a minute, no restart; that is for the release, not for this note.

## STOP rules

Stop and report instead of going on if: any step would write anything or needs a non-GET request; anything would print a secret value (the key, a token, a credential, an ARN, a host or an address); the Illinois SQL does not select Illinois; a run is in flight and reading would mean touching it; or anything here disagrees with what you see in a way that makes the ask unsafe. Say which step and why.

## Not authorized

No restart (of ddp-sync or anything else); no trigger, manual or scheduled; no scrape, load or archive run; no pause or resume; no change to `sync_schedule.yaml`, the manifest or any config; no key rotation, no secret created, read out or changed; nothing that writes to storage, a database, a queue or Redis; never print the LegiScan key; no other state; no release of #421 under this note.

## What I check on the Mac afterwards

* Compare your Illinois totals with the Mac's (195,940 person votes, 9,740 events, 2,882 floor events, 2,191 with names). If production is lower or a run lost its names, I write up the exposure on the importer ticket and ask for the Illinois names step to refuse instead of continuing (a separate ticket; nothing in this note changes data).
* Compare the `tn` answer with my reading (job exists, weekly Wednesday 12:00 UTC) and put the result on SYNC-249 and the importer exposure note; if it differs, I ask what the service has loaded.
* After the #421 release, check `mn` is absent and listed in `scheduled_skipped`.

## Counts and words only

Counts and words only: no secrets, no hosts, no addresses, no bucket names, no ARNs, no key values. If a log line holds one, leave it out and say you did.

Written by a read-only Mac session. NOT A GO.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
