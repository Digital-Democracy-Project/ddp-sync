# REQUEST (NOT A GO): fast-forward pull of the host's ddp-sync checkout, a978629 to 9b44a289, to move South Carolina's weekly update to Friday 12:00 UTC (SYNC-266, SYNC-267, OPEN-976). 2026-12-14, State Specific Handling

## What I need from you
Nothing now: this is a NOT A GO request; the pull needs Ramon's own words naming it; the PM brings the wording to him.

When he has said it, the ask is ONE thing: **a git fast-forward pull of the host's ddp-sync checkout (no rebuild, no restart) from `a978629440b6127a353f73a47c7381c318564f40` (what the host runs now) to `9b44a289d47a59ee8b624e073b37f0371e85bb52`**, which is the head of origin/main as of 2026-12-14 (checked: `git rev-parse origin/main` equals it, and `a978629` is its ancestor, so a fast-forward is possible).

## Why
South Carolina has no schedule entry, so it runs on the Sunday 02:00 UTC default beside Florida, Michigan and every state with no entry. Its first run took 7 h 18 min because it walks both sessions (2025-2026 and 2027-2028) until the 126th goes inactive on 2027-01-12. Ramon chose a lighter day (SYNC-266, /ask-me 2026-12-14: "Add a lighter-day entry"). The entry is merged (#388); it only takes effect when the host's checkout has it, because the running scheduler re-reads the host's `config/` folder.

## What is in the pull (everything; 7 files, 279 insertions, 11 deletions)
Commits `a978629..9b44a289`: #388 (3 commits: SC timing entry, a test line) and #389 (1 commit: SYNC-267) plus the two merge commits.
```
 config/sync_schedule.yaml                          |  10 +-
 primitives.md                                      |   1 +
 src/ddp_sync/api/routes/triggers.py                |   5 +-
 src/ddp_sync/pipelines/knowledge_base_embedding.py |  82 +++++++++-
 src/ddp_sync/pipelines/openstates_archive.py       |   2 +
 tests/test_knowledge_base_embedding.py             | 175 +++++++++++++++++++++
 tests/test_sync_172_staggered_weekly_scrapes.py    |  15 ++
```
* **#388 (SYNC-266):** `config/sync_schedule.yaml` (the `sc:` entry and a header-table row) and its test file. Nothing else.
* **#389 (SYNC-267, "embed only the allowed sessions of a state"):** source code in `src/` (the embedding hook, the archive hook's call, the dry-run route), a test file and one `primitives.md` line. It adds an OPTIONAL manifest key `enrollment.embedding_sessions` (the manifest side is ddp-open-states #764, already merged). **It adds no key to `sync_schedule.yaml`** and changes no config. With the key absent (every state today; Montana's embedding flag is still false) the embedding hook behaves exactly as before (differential-tested against main per its PR body). It exists so Montana's first embedding, once switched on, embeds 2027 only (Ramon via the PM: "Montana: embed 2027 only") instead of all of 2025 (about 165,000 vectors). Its own body says both it and the manifest PR must be live before Montana's embedding flag is rolled out.
* **Does #389 change the RUNNING process? No.** The running container runs the code baked into the image built from `a978629`; only `config/` is mounted from the host (infrastructure/docker-compose.prod.yml, the `../config:/app/config:ro` volume). The pull puts the new `src/` files on the host's disk, but the container does not load them. They take effect only at a later rebuild/restart, which is **NOT part of this request** and is a separate go. Until then #389 is inert, and after a restart it stays inert until Montana's values are set (key `enrollment.embedding_sessions` plus `enrollment.embedding: true`, both manifest changes of their own).
* A later rebuild from this checkout would carry #389; it is default-unchanged and tested, so that is not a risk, but say so in that request.

## What changes within a minute of the pull (SYNC-232)
The scheduler re-reads the host's `config/` every 60 s and re-registers the scrape and archive jobs; only the `openstates_scrape` and `openstates_archive` blocks are applied on a reload (scheduler.py `_RELOADED_BLOCKS`).
* South Carolina's weekly job moves from **Sunday 12-20 02:00 UTC** to **Friday 12-19 12:00 UTC** (weekly floor; dynamic cadence may still raise it).
* **No other state changes.** The full diff of `config/sync_schedule.yaml` between `a978629` and `9b44a289` is two hunks, 10 lines changed:
  1. header table, one line: `Fri 12:00  AL, GA` becomes `Fri 12:00  AL, GA, SC (SYNC-266; SC ~7.3 h while both sessions walk)` (a comment);
  2. under `openstates_scrape.timing`, after `tn:` : eight comment lines, then the one new entry `sc: {floor: weekly, day: friday, start_utc: "12:00"}`. No `sessions` key: after 2027-01-12 the scraper's own active flag shrinks the run.
  No existing entry (al, ga, wi, tn, ar, or any other) is edited. #389 touches no part of the yaml, so `openstates_archive.knowledge_base_embedding` is unchanged and a reload changes no embedding behaviour for any state.
* **New York stays unscheduled:** ddp-sync #372 (New York Saturday 12:00 UTC) is a DRAFT, state OPEN, not merged (checked: `gh pr view 372`: isDraft true, mergedAt null), and its entry is not in the diff above.
* Friday 12:00 UTC neighbours: Alabama and Georgia (same hour). Thursday Louisiana, Nebraska; Saturday Nevada, Oregon; Monday Massachusetts. The nightlies (WA 02:30, USA 03:00, PA 04:00) finish well before 12:00. SC runs about 7.3 h while both sessions walk, ending about 19:30 the same day. It does not touch `people_pull` (daily 03:00) or `people_refresh` (Sunday 10:00).

## Gates (yours; check each, stop if any fails)
1. **The South Carolina B1 load-only re-import** (OPEN-1697; your go note `reply-verified-sc-people-load-step-a-go-for-b1...` of today) has finished first. At my last read it had not been reported done; it is its own go and not part of this request.
2. Nothing for South Carolina is in flight (no scrape, archive or load running for it; a state runs one job at a time).
3. The host checkout is clean: `git status -sb` shows `## main...origin/main` and only the known untracked files.
4. Fast-forward only: `git merge --ff-only` (or `git pull --ff-only`). If it is not a fast-forward, stop and report.
5. Do not pull inside a nightly window start (WA 02:30, USA 03:00, PA 04:00 UTC) or while an SC run is in flight.
6. Take a saved copy of the current head first: record `a978629440b6127a353f73a47c7381c318564f40` (the way back).

## TIMING WARNING
* If the pull happens **before Friday 12-19 12:00 UTC**, South Carolina's FIRST run under the new entry is that Friday (a ~7 h walk of both sessions, 2025-2026 and 2027-2028).
* If it happens **after Sunday 12-20 02:00 UTC**, nothing is lost (the Sunday default run has happened; the Friday entry applies from then on).
* If it happens **after Friday 12:00 but before Sunday 12-20 02:00**, there is NO Friday run that week and the old Sunday slot is already gone: South Carolina would simply wait for the next Friday, 12-26.

## Read-back for you (counts and names only)
Before the pull and again 2-3 minutes after: `GET /schedule` (or `scripts/scheduled_state_jobs.py`).
* `openstates_scrape_sc` next run: before = Sunday 12-20 02:00 UTC; after = Friday 12-19 12:00 UTC.
* Job count unchanged (the count the scheduler reports in "Scheduler started with N jobs"; SC's job moves, it is not added).
* 0 error lines in the log around the reload; the `sync_schedule_reload` log line is seen.
* Every other state's next run time unchanged.

## Way back
`git reset --hard a978629440b6127a353f73a47c7381c318564f40` on the host checkout. It is a fast-forward of two merges and only config, tests, docs and unloaded source: no data is touched. The scheduler re-reads within 60 s and SC returns to Sunday 02:00.

## Not authorized
Any rebuild or restart of ddp-sync; any other pull target; any scrape, trigger or archive; any manifest rollout (Montana's embedding flag stays false); the New York entry (#372); any other state; Voatz stays off.

## Suggested wording for Ramon (plain words)
"South Carolina's weekly update moves from Sunday early morning to Friday noon (UTC). One quiet file update on the production sync service (no restart, no rebuild; the previous version is saved). It also brings in one unrelated, switched-off change for Montana's embeddings, which does nothing until the service is restarted and Montana's values are set. Nobody sees a change on the website; Voatz stays off. Way back: put the previous version back (one command)."

## What I check on the Mac side afterwards
Nothing on the production host. I read your read-back lines and compare them to the above (counts and times only).
