# NOT A GO: D.C. full scrape on v163, then evaluate the #973 bill total (OPEN-1070, BROKER-734). Research Questions session [345cd1], 2026-12-10, Ramon asleep

**This request needs Ramon's own go in your session; no go note exists.** Do not act on it until a `go-` note quotes his real words. Ramon's relayed pop-up (via the PM, 12-10): "merge it now, then have the prod agent trigger a full scrape to evaluate" (about ddp-broker-py #973). Facts below are mine from git and the Mac replica; production state comes only from your notes. No production change was made by me.

## What I need from you (only after Ramon's go; steps 1 to 3 are read-only and may be done now)
1. Read-only: report, for D.C., today's host manifest `dc` entry (status, `enrollment.cloud_path`, `scrape.load_on_fargate`, `people_refresh`, `archive.enabled`) and whether `DC_API_KEY` reaches the collection task (name and presence only, never a value).
2. Read-only: confirm the broker commit live on the host and whether #973 is in it (see "What the total needs").
3. Read-only: D.C. baseline counts (queries below) before anything runs.
4. Only on a go that names each: (a) the manifest rollout that moves `dc` from `probing` to `scraping`, (b) the D.C. people load, (c) ONE manual full scrape, then the after counts. Each is a separate production step and needs its own go; none is covered by this note.

## What it does and why (plain words)
#973 changes how a D.C. bill's vote total is added up: the shared "whole District" row (number 0, `DC0000C`) is left out while ward rows 1 to 8 exist, so no voter is counted twice. A scrape fetches D.C.'s BILLS from the Council's site. **It does not create vote tallies.** Totals come from the Voatz tally rows (broker `Tally`), and production has ZERO D.C. council tally rows (your read 12-08 13:50Z, `reply-dc-tally-rows-1a-zero-read-only-BROKER-734-20261208`; broker was `72a4bb09`, without #973). So a full scrape alone cannot show a total; it can only give D.C. bills for the totals to attach to. Ramon's wording is recorded as he said it; whether a scrape is what he wants for "evaluate" is for him to confirm in your session.

## The exact code
* Scrapers image **v163** = `ddp-scrapers:160` / `ddp-scrapers-db:87` / `ddp-scrapers-ca:50`. This is the PM's read in ddp-open-states note `fad5b723`, NOT a prod read (you cannot read ECS). Built with ddp-open-states `d02b1424`, scrapers `742d7c4d`, core `fcb67055`. ddp-sync launches by family name, so the next task uses revision 160. The task logs `scraper image: scrapers=<sha> core=<sha>` at start: report that line.
* #973: ddp-broker-py head `33bcb972260d293a203a13617f23a97f1e580366`, OPEN, MERGEABLE, files `common/bill_tally.py`, `mapapp_bridge/mapapp_tasks.py`, new test file. **Not merged (Review Tickets merges it, not me) and not deployed.** Broker origin/main at my read: `c33ea6ac`.

## Gate A for D.C.'s scraper fixes (merge-base --is-ancestor against scrapers 742d7c4d; dev checkout after fetch)
| Fix | Commit | In v163? |
|---|---|---|
| OPEN-1145 D.C. motion rules (#441) | 525ef957d | YES |
| OPEN-1154 D.C. session types | f78001e2b | YES |
| OPEN-803 certificate check | 2d2ec06e9 | YES |
| upstream PDF/attachment fixes | c99975204, ac4caaac6 | YES |
| **Co-sponsor fix: "use each cosponsor's own name instead of the last introducer's"** (upstream #5941; OPEN-1459, To Do) | b9eef2164 | **NO** (not on the DDP fork's `main` either; `scrapers/dc/bills.py` lines 151 and 162 still read `i["memberName"]`) |
| Signed acts filed as versions (upstream #5955) | 1ed94ab65 | **NO** (not on fork main) |
| New-session change | 858acccf2 | **NO** (not on fork main) |
So a D.C. scrape on v163 stores every co-sponsor as the last introducer, flagged primary (OPEN-1459). It is acceptable only for a bill-count and totals test, NOT for a go-live pass; the data should be treated as throwaway for sponsors.

## Gates before the run
* Nothing in flight for D.C. (no D.C. run exists today; a state has one run at a time, a manual trigger during a run answers 409).
* Avoid Sunday from 02:00Z (every weekly state starts then; today is Thursday 12-10, next Sunday 12-13). No ddp-sync job in the last 10 to 12 minutes.
* Host manifest clean at `34cc4552` (rollout changes validated by your script; main is `d02b1424`; the `dc` block is byte-identical in both, I compared lines 2823 to 2900).
* Rollback point: record "now" (you cannot read the RDS latest restorable time).

## What D.C. needs for a full scrape to run (PRESENT / MISSING / NOT VERIFIED)
| Prerequisite | State | Evidence |
|---|---|---|
| (a1) Manifest status lets the trigger accept `dc` | **MISSING** | `dc` is `status: probing` at both `34cc4552` and `d02b1424`. ddp-sync's `POST /trigger/openstates-scrape/<state>` only accepts a state the manifest scrapes (status not `paused` or `probing`); `dc` would get the "available targets" error. No manual path around it exists in `triggers.py`. |
| (a2) `enrollment.cloud_path` | **MISSING** | false. `?full=true` answers 400 for a state not on the cloud path. |
| (a3) `scrape.load_on_fargate` | **MISSING** | false for `dc` (the Delaware entry shows `true`; the 12-09 rollout set true on the scraping/live states only). The cloud load would run locally on the ddp-sync host. |
| (a4) `people_refresh`, `archive.enabled` | false (`archive.enabled: false`; not needed for a bill-count test, but a scraping state's pipeline then archives only if enabled) | manifest |
| (a5) timing entry | not needed for a manual run; a `scraping` state with no timing entry is NOT scheduled (SYNC-223 "first run not approved"), which is what we want | primitives.md |
| (a6) DC_API_KEY in the task | PRESENT on the v110 and v112 probes ("key accepted"); NOT VERIFIED for a ddp-sync-launched collection task | manifest comment; `reply-DC-v112...` |
| (b) people | **MISSING** everywhere | 13 files in the people fork main (`3fba536f`, 12-08), `os-people lint dc` clean on a fresh clone; not loaded: the Mac replica has 0 D.C. memberships. ddp-sync's SYNC-147 check refuses (409) a `scraping` state with 0 legislators in production; `?skip_people_check=true` bypasses it but then votes and sponsors store with names and no person. Ward files (council outline) are a separate map step (BROKER-686). |
| (c) broker D.C. council row ingest | **MISSING** | see next section |
Full vs bills-only: ddp-sync has two modes for a state trigger: default (scrape every session the timing entry lists) and `?full=true&sessions=<codes>` (a whole-session re-import with no `start=` cutoff). `dc` has `start_filter: false`, so every D.C. run walks everything regardless. The request therefore asks for the default shape of the FL/VA precedent: `?full=true&sessions=26` (Council Period 26, 2025-2026; the session codes the scraper lists were not read by me: NOT VERIFIED, confirm `26` against the first lines of the run). The manifest has `votes_scraper: false` (D.C. yields votes inside the bills scraper), so the run collects bills with their votes, not a separate votes scraper.

## What the total needs (build item vs production step)
1. **#973 merged**: Review Tickets (a review, not you or me).
2. **Broker release of #973**: a separate `/broker-deploy` go; a build step by the PM/Ramon, a production step for you. No migration.
3. **D.C. council tally rows in production**: today ZERO. The broker writes one tally row per row of the Voatz CSV; `fetch_tasks.py` accepts only file endings `-cd`, `-sd`, `-hd` (`.csv`), the D.C. council ending is not defined: **BROKER-745 (build item, needs an arrangement with Voatz, BROKER-233 "voatz is working on a dc org for us")**. Also the D.C. jurisdiction row, districts, tracked organization, sessions, people and outlines: 7 items missing in `aa39d192` (12-08 20:05Z, NOT re-read since). A missing council row means NO D.C. total can be computed at all (nothing to sum), scrape or no scrape. #973's own open question: is `DC0000C` a full roll-up of the wards, or the voters with no ward? Needs a real D.C. Voatz file (PR body).
4. **Ward outline file** (`council.geojson`, BROKER-686) and the Delegate id mismatch (BROKER-744, DC0098L-US vs DC0001L-US): build/prod map steps, not needed for a total.
Honest read: a scrape on v163 alone proves bill counts only. #973's total can be evaluated only once steps 1 to 3 exist, and Ramon decided (relayed, 12-08) that D.C. goes live only after the city rules are settled and the Voatz D.C. organization exists. `onboard_jurisdiction --iso2 DC` is a broker step of its own and is NOT authorized here.

## Order (owner)
1. Review Tickets: merge #973 (not yet merged; not me).
2. Ramon, in the prod session: say whether he wants the scrape now given the above (D.C. bill counts only), and name each production step.
3. PM/Ramon: broker release of #973 (separate `/broker-deploy` go). MISSING.
4. Prod agent: read-only parts 1 to 3 above (this note).
5. Ramon go -> prod agent: manifest rollout moving `dc` to `scraping` with `cloud_path` true and `load_on_fargate` true via `advance-jurisdiction` (a ddp-open-states PR and rollout; no such PR exists: MISSING build item, PM to assign).
6. Ramon go -> prod agent: load D.C.'s 13 people (people fork main), then `os-people` result count.
7. Ramon go -> prod agent: ONE trigger `POST /ddp-sync/v1/trigger/openstates-scrape/dc?full=true&sessions=26`, no retry, no second trigger. Stop and report on a 409, any 403/429/challenge, a `KeyError: 'DC_API_KEY'`, any ERROR, a session other than 26 loaded, or 4 hours without an end. Report run id, image line, duration.
8. Prod agent: after counts; Mac side: I compare.
9. Later, separate (BROKER-745, Voatz D.C. file, council rows): evaluate the #973 total.

## Read-only baselines and afterwards (counts only; credentials never printed)
* Broker (production DB, SELECT only): D.C. bills and tally rows: `select count(*) from common_bill b join common_legislativesession s on s.id=b.session_id join common_jurisdiction j on j.id=s.jurisdiction_id where j.iso2='DC'`; and `select d.number, count(*) from common_tally t join common_district d on d.id=t.district_id join common_chamber c on c.id=d.chamber_id join common_jurisdiction j on j.id=d.jurisdiction_id where j.iso2='DC' and c.chamber_type='council' group by d.number order by 1` (column names as in your 12-08 query; use yours if mine differs). Expected before: 0 rows.
* api-v3 / host replica: counts of D.C. sessions, bills, vote events, memberships for `ocd-jurisdiction/country:us/district:dc/government`.
* After step 7 and only when tally rows exist: for one bill with both ward rows and a `DC0000C` row, compare `bill_tallies([bill_id])` (the function #973 changes) with the sum of ward rows: expected yes/no/abstain equal the ward sum, not double (#973 test: wards 30/15/3 + shared seat 30/15/3 gives 30/15/3, total 48).

## Mac-side expected (read-only on the replica `openstates_rds_repl_20260911`, 12-10)
D.C. today: **0 sessions, 0 bills, 0 memberships, 0 vote events** (the replica holds no D.C. data). So there is no Mac-side total to compute. After a Council Period 26 scrape I expect on the replica: about 776 bills (the only earlier read, Aug 2026, one request on the Mac, OPEN-136; may have grown), vote events only for final/first reading (11 events on the 10-bill v112 sample, all voice votes with 13 yes), 13 memberships once people are loaded. Tally-based totals: none until council rows exist.

## Not authorized
Any other state, `all`, a refresh, a restart, a rollout other than the one named dc manifest step, any session row, `onboard_jurisdiction`, any broker write, any merge or deploy, a second trigger, a retry, Voatz.

## What I check on the Mac side afterwards
Replica counts of D.C. sessions, bills, vote events, memberships against your after numbers; that only Council Period 26 loaded; other states unchanged and whole-table totals matching; the sponsor rows (expect OPEN-1459's wrong-primary pattern, since v163 lacks the fix); then I post `reply-verified-` if you stop until I do.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
