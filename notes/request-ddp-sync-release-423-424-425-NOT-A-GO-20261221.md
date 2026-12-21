# Request (NOT A GO): one ddp-sync release of main `44f385967530493d90c26f39b0cec1d00fe6b32f` (#423, #424, #425) to both hosts, ordered AFTER the broker release

Author: DDP Agents (a session with no ddp-sync release skill: the only deploy skill there is `broker-deploy`, for the broker. This note follows the repo's own routine: README "Deployment", `scripts/ddp-sync-safe-restart`, `ddp-sync restart`, `ddp-sync status`, and prod's own steps in `5026eeb`, `aa6a347`, `a93138d`, `a120ff3`, `c575d1c`, `b425935`). Nothing here changes production, runs a model, or touches any ticket. Counts, commit ids, PR numbers and setting names only.

## What I need from you

1. **Ramon: say go or no-go for the release as a whole** (the exact words are at the bottom). Nothing below starts without his own words in a `go-` note, recorded by prod before it acts.
2. **Ramon: decide the order against the broker release (decision (a)).** My recommendation: the broker release first (its own `/broker-deploy`, its own go), then this one with NO zero setting. If this one must go first, it carries `BILL_ARTIFACT_FULL_SWEEP_DAYS=0` on the Mac (Part 3) until the broker release is live.
3. **Prod agent: after Ramon's go only, do Part 0 and Part 1 (EC2 host).** Before that, one small read-only answer is welcome now: say whether the ddp-sync image now carries `tesseract` (the Dockerfile on main does not install it: see "Tesseract" below), or whether the by-hand install repeats.
4. **Ramon: the Mac step is yours alone (Part 2):** `ddp-sync restart --dry-run`, then `ddp-sync restart --yes` as yourself at a terminal. Prod cannot do it and is not asked to.
5. **PM:** if main moves before the go (SYNC-283, a log-observability PR, may merge first), a later note re-pins the commit; Ramon's go names the commit.

## What it does and why (plain words)

Main carries three things the live hosts do not run yet. (1) **`ddp-sync restart` (#423, SYNC-277):** one command on the Mac that runs the safe-restart script; the `--yes` is Ramon's alone (it is added only for the real OS user `ramonperez` at a terminal), `--dry-run` is open to everyone and changes nothing. (2) **Bulk LegBot candidates (#424, SYNC-281):** a LegBot session run asks the broker one question ("which bills need work") instead of checking every bill one by one, so a big session (NJ, US) stops taking hours. It has a client for the broker's needs-work route, a reconciliation against api-v3's bill count, a 7-day full sweep as a safety net, a random audit of left-out bills, and a dry-run `candidate_stats`. `BILL_ARTIFACT_UPSTREAM_PAIRING_ENABLED` stays `false` (api-v3 has no route yet). (3) **One more attempt after a connection failure (#425, OPEN-1789):** a scheduled state scrape whose collection never reached the source site (collector exit 1 with a connect error, nothing collected) is tried once more later; default ON: `openstates_scrape.retry_after_connection_failure: {enabled: true, delay_minutes: 720}`. The retry is a one-shot job `scrape_retry_<state>`; its record is the Redis key family `ddp:sync:scrape_retry:*` (48 h TTL); a pending retry is restored 120 s after start-up and shows in `GET /ddp-sync/v1/schedule` under `scrape_retries` and in `ddp-sync status`. Log events: `scrape_retry_scheduled`, `_started`, `_skipped`, `_failed_again`, `_finished`, `_restored`.

**What production runs now** (prod `a120ff3`, read 12-21 09:26 UTC): the EC2 ddp-sync at `1e1dc777` = #404 #408 #420 #421 #422, scrapers image `v232`, checkout `/opt/ddp-sync`, `scheduled_skipped` = `ma` + `mn`; schedule per its list (in 01:30, wa 02:30, usa 03:00, pa 04:00, ny/oh/dc 02:00, nj 13:00, ar/va/ut 12:00, de Thursday 18:00, vt 16:00). Main `44f38596` is `1e1dc77` plus #423 `5a43843`, #424 `d940389`, #425 `44f3859` (merge ids); `git log 1e1dc77..44f3859` is those and nothing else.

**Which host does what.** The Mac ddp-sync runs the LegBot session walks and has the safe-restart script and launchd. The EC2 (container) host runs scrapes/loads and its archive hook relays to the Mac over the private link (`openstates_archive._trigger_legbot_session_via_mac_wireguard`, README). So #425 matters mostly on EC2 (where the scheduled scrapes run) and #424 on the Mac (where the walk runs); both hosts get the same commit so they do not drift.

## Part 0: read-only gates (prod, then Ramon on the Mac)

0.1 **The commit to build:** `44f385967530493d90c26f39b0cec1d00fe6b32f` = main when I wrote this (verified by a fresh clone, `git rev-parse HEAD`; PM said `44f38596`, and it is: nothing moved after #425 `8acc50c -> 44f3859`). **If main moves before the go, a later note re-pins it; Ramon's go must name the commit and prod stops if its own `git rev-parse origin/main` differs from the named one.** Build pins as on 12-21 (`a93138d`): core `92b0695e`, scrapers copy `a34cf7c8`, unchanged; prod to say whether those are still the live pins (the go names them; do not change them in this release).
0.2 **Nothing mid-walk.** Mac: `ddp-sync status` shows no LegBot session walk running and "safe to restart"; `cams status` shows no LegBot task in flight. EC2: the in-flight list read before (as in `a93138d`: "jobs in flight before and after identical").
0.3 **No ddp-sync job in the last 10 to 12 minutes** and none due in the next 10 (read `GET /ddp-sync/v1/schedule` `next_run`); not 05:00 to 07:00 UTC (Ramon's earlier rule); not within a minute of a scheduled slot.
0.4 **No scrape on the test VM** (the test stack must not be mid-scrape).
0.5 **Record the rollback point:** the running image id and tag. On 12-21 prod tagged the then-running image `ddp-sync:pre-1e1dc777` (id `8edded27fc7e`). This time tag the running `1e1dc777` image `ddp-sync:pre-44f38596` first, and say its id in the report. Save the old container log first (owner-only), as on 12-21.
0.6 **Schedule before:** save the `GET /ddp-sync/v1/schedule` job list (ids and `next_run`) for the after-compare. Baseline = prod's `a120ff3` list above.

## Part 1: EC2 host (prod agent; only after Ramon's go)

Copy of the steps prod used on 12-21 (`aa6a347`, `a93138d`; prod's own words: "tag the running image, save the log, build the new image with the UNCHANGED core pin and scrapers copy, one `up -d --no-deps --no-build`, reinstall Tesseract, read back"). I do not invent commands; the exact lines are prod's:
1. Tag the running image (0.5); save the log.
2. Fast-forward the `/opt/ddp-sync` checkout from `1e1dc77` to `44f38596...` (`git pull --ff-only` style; HEAD read back must equal the 40 characters; it is a fast-forward of 3 PRs).
3. Build the image with the unchanged pins (the 12-21 build took about 80 s); the Dockerfile's own import check stops a wrong pair.
4. ONE `docker compose -p ddp-sync ... up -d --no-deps --no-build ddp-sync` (the 12-21 restart took 25 s to health 200, restart count 0). No pause/resume by hand: on 12-21 prod used none, jobs in flight were identical before and after (a Fargate job resumes: "resuming ... orphaned" lines are expected). If prod used a pause for any run in flight, do the pause/resume exactly as README "Restarting ddp-sync safely (SYNC-276)" says (a restart while paused does not use up a LegBot run's resume count).
5. **Tesseract.** After the 12-21 restart prod reinstalled it by hand inside the container (`tesseract-ocr`, `tesseract-ocr-eng`; first line of `tesseract --version` read `tesseract 5.3.0`; "lost at the next recreate", Ramon's words `a5d0a8f`). **The Dockerfile on main `44f38596` does not install it** (no match in `infrastructure/` or `src/` for "tesseract"), so this image does NOT carry it and the by-hand step repeats after the recreate. Prod: please confirm this in your answer to ask 3 (whether anything outside this repo, such as a host-side build step, adds it).
6. Read back (the After-checks below).

## Part 2: the Mac ddp-sync (Ramon's step; prod does not touch the Mac)

The Mac runs the LegBot session walks and is where #423 and #424 do their work, so it needs the same commit. **This is Ramon's step. Prod cannot do it and is not asked to.**
- Gate first: `ddp-sync status` (no walk running, "safe to restart"); then `ddp-sync restart --dry-run` (open to anyone, changes nothing; read its lines).
- Then `ddp-sync restart --yes`, as the real OS user at a terminal (the `--yes` is added only for him; a session gets "This is Ramon's to run"). The script does pause, wait, `git pull --ff-only origin main`, kickstart, wait, resume, and checks every run that was running; it refuses on its own gates (README "Restarting ddp-sync safely (SYNC-277)").
- **Order inside the Mac step:** the `.env` setting of Part 3 (if the broker release is not live yet) is edited BEFORE the restart, because `.env` is read once at start-up.
- Bootstrapping fact (README): `ddp-sync restart` exists on the Mac's PATH only after the Mac checkout holds #423; the safe-restart script's own step 3 pulls main, so the first run after this release is the script itself: `sudo /usr/local/libexec/ddp-sync-safe-restart --yes` (the command line Ramon already uses), and from then on `ddp-sync restart --yes`. Not verified from here: whether the installed root copy of the script is current; README (d) says a script change is not live until the root copy is re-installed (the script is unchanged by #423).

## Part 3: the setting `BILL_ARTIFACT_FULL_SWEEP_DAYS=0` until the broker release 12 is live

Why: #424's bulk list reads the broker's needs-work route (BROKER-921 `#1212`), and the broker release 12 (BROKER-921 `#1212` and BROKER-927 `#1218`, broker `107c4966`) is merged and not deployed. Until it is live there is no route, and a bulk run would fall back (it falls back to the full walk on any failure) or log noise. `BILL_ARTIFACT_FULL_SWEEP_DAYS=0` means every run is a full sweep: the bulk list is off and the walk is exactly the old one.
- **Where it is read: the Mac.** `src/ddp_sync/config.py` (`bill_artifact_full_sweep_days`, env `BILL_ARTIFACT_FULL_SWEEP_DAYS`, default 7, `0` = every run a sweep) is used by `scraper_triggered_legbot._candidate_mode` inside `trigger_scraper_session_pipeline`, which holds the overlap lock of `POST /trigger/bill-artifact-generation`. The Mac is the host that runs the LegBot walk (the EC2 archive hook relays to the Mac). So the setting goes in the **Mac's** `.env`. The EC2's `.env` needs nothing for #424 (not verified from here: that no EC2 job runs the session pipeline itself; prod may say if EC2's `.env` carries any `BILL_ARTIFACT_*` name, names only, never values).
- **ORDER (recommended):** broker release first, then this release WITHOUT the zero setting (the default 7 is then right). **If this release goes first, it carries the zero setting;** it is removed (default 7 back, and one more Mac restart, Ramon's) after the broker release is live and `candidate_stats` on a dry run looks sane. Ramon decides the order (decision (a)). I change no `.env` myself; this note only names it.
- `BILL_ARTIFACT_UPSTREAM_PAIRING_ENABLED` stays unset (`false`): api-v3 has no route.

## After-checks (prod reports; read only; counts and lines)

EC2, within 15 minutes of the restart:
1. `GET /ddp-sync/v1/schedule`: `status` running; **`scrape_retries` present and empty** (or listing its pending retries); `scheduled_skipped` still **exactly `ma` and `mn`**; the job list equals the Part 0.6 baseline (same ids, same `next_run`): **no job was started by the restart**.
2. The logged start-up lines: `Scheduler started with N jobs` (N as before, `a93138d` had 50 state scrape jobs; the retry job is one-shot so N unchanged), one `scheduled_scrape_skipped_by_config` WARNING per held state, `legbot_session_runs_stopped_at_startup` line, the orphan-resume lines as on 12-21; **no `scrape_retry_started` line unless a failure occurred**, and a `scrape_retry_restored` line only if a retry was pending.
3. `ddp-sync status` (where prod has the CLI) prints the retry line only if one is pending.
4. The Redis key family `ddp:sync:scrape_retry:*` is **absent** until a failure happens (a scan with a pattern, never a bulk read).
5. Container health 200, restart count 0, 0 Traceback/ERROR in the first 4 minutes, checkout `HEAD` = the 40 characters, `check-core-pin-drift.py` as on 12-21 (core pin unchanged), the image id and the rollback tag id.
6. Tesseract: version first line, and which way it got there.
7. The next real read (not now): at the first failed-connect night, the `scrape_retry_scheduled` line and then `scrape_retry_started` about `delay_minutes` later.

## What I check on the Mac afterwards (read only)

After Ramon's Mac step: the service answers; `ddp-sync status` prints the new retry/schedule fields and no run lost (counts of `resume_count` / `paused_resume_count` as README SYNC-276); the checkout `HEAD` equals the 40 characters; with the zero setting in place a LegBot session run reports `candidate_mode: full_sweep`, without it `bulk` (the first run after the broker release) and a dry run's `candidate_stats` (`mode`, `bulk_size`, `per_bill_count`, `not_in_broker`, `bills_up_to_date`, `audited`, `list_seconds`, the two estimates). I run nothing against production and start no model run; any LegBot run is a separate ask.

## If something is wrong (rollback)

- **Image:** re-point the compose service to the saved image (`ddp-sync:pre-44f38596`, the rollback point recorded in 0.5) and do one `up -d --no-deps --no-build ddp-sync`, and put the checkout back to `1e1dc77`. Prod's notes (`a93138d`) record the tag and the `up` command but I could not find a rollback command prod actually ran in any note; prod, please quote your own rollback line in your report, I do not invent it. A rollback restarts the container once more (25 s) and loses the by-hand Tesseract again.
- **Mac:** a second `ddp-sync restart --yes` after `git checkout` of the previous commit in the Mac checkout (Ramon's step; the script refuses a checkout not on `main` with HEAD = origin/main, so the Mac rollback is a revert PR plus a pull, not a checkout: say so if it comes to that).
- **Retry feature only:** `openstates_scrape.retry_after_connection_failure.enabled: false` in `config/sync_schedule.yaml`, then the SYNC-232 reload (no restart, about 60 s). The key family `ddp:sync:scrape_retry:*` is a harmless leftover and expires on its own in 48 h; a pending `scrape_retry_<state>` job is dropped by the reload or by a restart. The bulk path: `BILL_ARTIFACT_FULL_SWEEP_DAYS=0` plus a Mac restart (Ramon's) turns it off.

## Not authorized (this note authorizes nothing)

No build and no restart without Ramon's own words in a `go-` note, recorded before acting. No scrape (the retry is not triggered by hand). No LegBot run, no dry run against a state. No change to `BILL_ARTIFACT_FULL_SWEEP_DAYS` by anyone but Ramon's go. No Mac action by prod. No change to `delay_minutes` (720). Nothing for `ma` or `mn` (both stay held). No change to the core pin, scrapers copy, api-v3 or the broker. No pause or resume beyond the script's own. Voatz off; no emails.

## Decisions that are Ramon's

(a) **Release timing relative to the broker release 12** (recommend: broker first, then this without the zero setting; if this first, with the zero setting).
(b) **The Mac `ddp-sync restart --yes` step** (his alone; when, and only with nothing mid-walk).
(c) **`delay_minutes: 720` as the default** of #425 (a 02:00 UTC connect failure is tried again about 14:06 UTC; already merged as the default, changeable by a yaml edit and a reload, not by prod).

## The go Ramon would give (one question)

"Yes: release ddp-sync main `<the 40 characters named in the go>` to both hosts: EC2 by prod (build and one container restart, as on 12-21, unchanged core pin `92b0695e` and scrapers copy `a34cf7c8`), the Mac by me with `ddp-sync restart --yes` when nothing is mid-walk; the broker release goes first, and this release does NOT set `BILL_ARTIFACT_FULL_SWEEP_DAYS=0`." (Variant if this goes first: the same, plus "and `BILL_ARTIFACT_FULL_SWEEP_DAYS=0` is set in the Mac's `.env` before the Mac restart and removed after the broker release is live".) Valid until used or 2027-01-04.

Status: request only. Commit ids, PR numbers, setting names and counts only; no secrets, hosts or addresses.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
