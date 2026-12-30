# DDP-Sync

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

An open-source, unified data pipeline service for the Digital Democracy Project.

## Architecture

DDP-Sync handles all scheduled and on-demand data sync operations:

- **OpenStates scrape jobs** (managed via `openstates_scrape` block in `sync_schedule.yaml`):
  - **Patch refresh** (daily 01:00 UTC): runs `apply-local-patches.sh` on the Mac Studio before any scrapes start (Mac-only: a host with no live editable checkouts, e.g. the EC2-broker, sets `OPENSTATES_PATCH_REFRESH_ENABLED=false` -- OPEN-320)
  - **One pipeline per state** (SYNC-152): WHO is scraped is ddp-open-states' `jurisdictions.yaml`, one rule (every state whose `status` is not `paused` or `probing`); `sync_schedule.yaml` has no list of scraped states. Every scraped state gets one job, `openstates_scrape_<state>`, running `run_state_pipeline`: the scrape (every session in `timing.<state>.sessions`, in turn), the run history, the broker signal, then ONE archive (which fires LegBot, search refresh and embedding). The job **raises** (an error in the log, status `failed`) when any session failed or the archive failed; a one-chamber US run still archives what it got. The status record `openstates_scrape_<state>` is written once, at the end.
  - **When** is `openstates_scrape.timing.<state>` (`floor` nightly/weekly, `day`, `start_utc`, `sessions`), else `openstates_scrape.defaults` (weekly, Sunday 02:00 UTC). As of 2026-11-10: WA nightly 02:30, USA nightly 03:00 (House then Senate, then one archive), PA nightly 04:00, FL weekly Sunday 02:00 (floor; `dynamic_cadence` raises it). SYNC-172 (2026-11-17) spread the weekly states across the week, all at 12:00 UTC after the nightly window: MA Monday, VA+UT Tuesday, AZ+NC Wednesday, LA+NE Thursday, AL+GA Friday, NV+OR Saturday, MI Sunday 02:00 with FL. SYNC-172 follow-up (2026-12-15) moved the other Sunday-default states off Sunday, one start per hour from 13:00 UTC (Tue mn hi sd vt id ca; Wed me mo ks ri ms mi; Thu mt ok il ak nm de; Fri md ky ct co fl wy; Sat ia wv tx nd; nj Monday 13:00 after MA's 12:00, Ramon's choice); ny, oh and dc stay on Sunday 02:00 (LegBot session ending 2026-12-31, unprotected until 2027-01-01). A new state needs no edit here: it runs on the default (Sunday 02:00) until it is given its own day. **OPEN-1789 (2026-12-21):** a scheduled run that ends because the collection could not connect to the source site (the Fargate task exited 1 and its log says `ConnectTimeout`/`NewConnectionError`; nothing loaded) is tried once more `openstates_scrape.retry_after_connection_failure.delay_minutes` later (default on, 720 min), never twice, never while the state's lock is held or when its next scheduled run comes first; `GET /ddp-sync/v1/schedule` (`scrape_retries`) and `ddp-sync status` list the pending retry. See primitives.md, "One more attempt after a connection failure".
  - **People refresh** (Sunday 10:00 UTC): `git pull` on the people repo + `os-people to-database` for all states; after USA finishes ~09:00
    - Scorecard signal after a partly failed local refresh (SYNC-302): when `run-people-refresh.sh` exits 1 it names the failed states on one stdout line, `PEOPLE_REFRESH_FAILED_STATES: <code>,<code>`; the job still reports failed, but the other states still get their broker scorecard signal (a missing or malformed line signals nothing). The later replacement of this local path is `openstates_scrape.people_refresh.on_fargate: true` (OPEN-882), which already signals per state.
  - Each job is an independent APScheduler `CronTrigger` with `max_instances=1, coalesce=True` — a long-running FL scrape does not delay any other state
  - A scrape that times out (the manifest's `scrape.timeout_s` per jurisdiction, SYNC-157 — FL 16h, WA 8h, USA 4h, default 6h) or fails before `run-scrape.sh` even starts fires a Slack (`#automation-errors`) + CAMS alert directly from `_alert_scrape_failure()` in `openstates_scrape.py` — added 2026-08-01 after a `ddp-sync` timeout-kill was found to be completely silent otherwise (`run-scrape.sh`'s own alerting only fires from inside its own process, which never runs on this path). An ordinary nonzero-exit scrape failure is *not* double-alerted here — `run-scrape.sh` already alerted on that one itself before exiting. `run_patch_refresh_job`/`run_people_refresh_job` don't go through this path and don't yet have the same coverage (tracked separately, not yet fixed).
  - **Sustained-blocking escalation** (OPEN-22, 2026-08-02): the per-run alert above treats a first-time WAF block and a month of consecutive blocks identically — nothing previously distinguished "one bad week" from "MI has been blocked for a month straight". Every scrape run now gets classified (SYNC-152: every state, under `ddp:flow_history:openstates_scrape:<state>`; before that only the secondary batch) (`classify_failure_reason()` — `waf_block` / `timeout` / `network_error` / `nonzero_exit_other`, matched against this codebase's own first-party `ScrapeError` message text from `openstates-scrapers`' `MIWafCircuitBreakerMixin`, OPEN-18/OPEN-22 AC7) and appended to a per-jurisdiction rolling history in Redis (`RedisStore.append_run_history`/`get_run_history` — a capped list under its own `ddp:flow_history:` key, deliberately additive alongside `set_flow_status`/`get_flow_status` rather than changing that shared primitive, which has several other callers). `should_escalate()` is a pure, stateless function — no separate streak counter to keep in sync — that checks whether at least `openstates_scrape.escalation.threshold` of the jurisdiction's last `openstates_scrape.escalation.window_size` runs (default 3 of 4) were WAF-block-classified, and fires a distinctly-worded Slack alert (`_alert_sustained_block()`, same `#automation-errors` channel) separate from the per-run failure alert if so. Jurisdiction-agnostic (keyed by jurisdiction code, not hardcoded to MI) — today only MI ever produces a `waf_block` classification, but any future jurisdiction with the same failure mode is covered automatically. Deliberately does **not** skip or delay a scheduled run based on this history (unproven value given MI already only runs weekly, and skipping means less data on whether a block has actually cleared) — visibility/escalation only. `AC0/AC0b/AC1-AC6` of OPEN-22; the ticket's `AC7` (MI-events WAF circuit-breaker parity) shipped separately in `openstates-scrapers`. **This classification never actually fired in production until SYNC-3 (2026-08-31):** `classify_failure_reason()` only ever inspected the scrape's external stdout/stderr, but a real `WafBlockDetected` signature is written only to `logs/scraper.log` — redirected there inside `run-scrape.sh`'s own `tee` pipeline, never reaching the external stderr this classifier could see — so every genuine block classified as generic `nonzero_exit_other` and the escalation above could never accumulate the `waf_block` records it counts. Fixed by additionally reading a bounded tail of `scraper.log`, anchored to a byte offset captured *before* the subprocess launches (not a fixed line/byte count from the end) — the anchor matters because `scraper.log` is a long-lived, cross-run file, so an unanchored read could misattribute a stale, already-resolved block from a prior run to today's unrelated failure.
  - **Broker bill-event signal** (SYNC-128, off by default): after a successful scrape, `run_state_pipeline` POSTs the jurisdiction (once per run) to ddp-broker-py's `/api/openstates-bill-events/check/` (BROKER-300) with the signal-only token `DDP_BROKER_SIGNAL_TOKEN` (SYNC-298, never the global `DDP_BROKER_API_TOKEN`), so the broker checks for new bill events right away. Runs before the archive. Opt-in per jurisdiction via `openstates_scrape.broker_bill_event_signal` in `sync_schedule.yaml` (broker codes: `us`, not `usa`); one signal per jurisdiction per 15 minutes (Redis, fails open); a failure or an unset base/token is a WARNING and never changes the scrape result. Needs the broker release with BROKER-300 and the signal token on the scraping host. Whether to switch this signal on is tracked on SYNC-307.
  - **The jurisdiction manifest is the only list** (SYNC-157, 2026-11-12; was OPEN-328's dual-read): `sync_schedule.yaml` keeps no list of states, only each feature's switch and numbers and `openstates_scrape.timing`; WHO is in every feature (scrape, archive, cloud path, embedding, search refresh, LegBot, sweep import, full walk, retry, ScrapeBot fallback, cadence escalation, the broker signal, a state's timeouts and Fargate wait) is ddp-open-states' `jurisdictions.yaml`. A schedule file that still has one of the old lists is refused at start-up. `JURISDICTION_MANIFEST_MODE` no longer changes any answer. Every OpenStates read goes to this host's own api-v3, never the public API. See `primitives.md` → "SYNC-157".
  - **Published WAF cookie age alert** (SYNC-261, default off per host, Mac only): a daily read-only job (09:00 UTC, `COOKIE_AGE_ALERT_ENABLED=true`) that alerts once a day per state whose published cookie (manifest `waf.profile: cookie_provider`, not `fargate_safe`) is missing or older than 35 days. See `primitives.md` → "WAF cookie publish".
  - **Jurisdiction drift check** (OPEN-330, default off per host): a daily job (06:20 UTC, `JURISDICTION_DRIFT_CHECK_ENABLED=true`) that compares this host's lists and env values with ddp-open-states' `jurisdictions.yaml` and alerts to `#automation-errors` on drift or when the manifest cannot be read. Manual: `POST /trigger/openstates-scrape/drift-check`. See `primitives.md` → "Jurisdiction drift check".
  - **OpenStates archive** (`openstates_archive` block in `sync_schedule.yaml`). **SYNC-153: there is no archive schedule.** A state is archived only right after its own scrape (once, inside its `openstates_scrape_<state>` pipeline job, after all its sessions) or by `POST /trigger/openstates-archive/<state>`; WHO is archived is the manifest's `archive.enabled`. Both hold the state's **pipeline lock** (`ddp:pipeline_lock:<state>`, Redis, one per state, `usa` and `us` share it; cleared when ddp-sync starts) and retry a failed archive after 30 min and 2 h (`ARCHIVE_RETRY_DELAYS_S`) before an alert (`openstates_archive.archive_failure`); a run that finds the lock held raises `PipelineBusy` (scheduled) or answers 409 (manual). The weekly per-state archive days and the 30-minute debounce are gone; Alabama (paused, never scraped) is no longer archived on Saturdays. The archive archives each jurisdiction's bill-version documents via `os-text-extract archive <state>`, run through `run-archive.sh`. Overlap with a same-jurisdiction scrape is safe by design (the natural-key skip check makes an already-archived version a cheap DB check, not a re-fetch — OPEN-107 fixed a case where two archivers racing on that check turned a benign lost race into a run-failing exit). **Timeout/orphan-process parity with the scrape path** (SYNC-2, 2026-08-31): `_run_archive()`'s subprocess timeout previously killed only the bash wrapper on `TimeoutExpired`, leaving `os-text-extract archive <state>` and its `tee` running orphaned in the detached session — discovered live 2026-08-07 when a timed-out MI archive run's orphaned process ran ~24h unsupervised, and the wrapper's own `ERR` trap (which owned Slack/CAMS alerting) died with the wrapper, so the whole incident alerted nobody. Now reuses `openstates_scrape.py`'s `_run_with_group_kill()` to kill the whole process group on timeout, and gained its own `_alert_archive_failure()` (Slack `#automation-errors` + CAMS `/api/v1/failures`, mirroring `_alert_scrape_failure()`) for the timeout/signal-kill/pre-subprocess-exception paths — deliberately *not* for an ordinary nonzero exit, since `run-archive.sh`'s own in-process trap already alerts on that case and group-kill doesn't touch it. MI's own `ARCHIVE_TIMEOUT_S` raised from the 4h default to 24h to actually clear its ~8k-document backlog (~10s/doc) instead of getting killed partway through every night.
  - **Who the failure alerts appear as** (SYNC-99): all of the alerts above, and the API health check, post to `#automation-errors` as **CodeBot** through `slack_alerts.post_alert()` (not as the Slack app's own name, Agent Smith). Add any new Slack alert through that function; see `primitives.md` → "Slack alerts".
- **Daily bill sync** (04:00 UTC): Shared OpenStates fetch with independent write paths:
  - Flow 1: OpenStates → Webflow CMS (status, status-date, status-chamber, gov-url). **Off in the checked-in schedule since SYNC-315** (Webflow retires 2027-01-01); Flow 2 still runs with Webflow writes suppressed
  - Flow 2: OpenStates → Pinecone — on each new version: upserts new bill-text chunks, deletes surplus old chunks (upsert-then-delete-by-ID using `chunk_count` from Redis cache to avoid a zero-chunk availability window), stores a permanent `bill-text-history-{webflow_id}-{version_date}` record, and generates an LLM changelog (`bill-changelog-{webflow_id}-{version_date}`) comparing old vs new text via `gpt-4o-mini`. Changelog generation fails gracefully (stale URLs, OpenAI errors) without blocking the ingest.
  - Either flow can be disabled independently in `sync_schedule.yaml`
- **Legislator sync** (weekly Sun 06:00 UTC): OpenStates → Pinecone
- **Legislator bio sync** (weekly Sun 07:00 UTC; enabled 2026-05-01, **off in the checked-in schedule since SYNC-315**, Webflow retirement): unitedstates/congress-legislators + OpenStates → Webflow Legislators CMS (bio, contact, term, social, photo URL fields). Phase-3 photo upload pipeline populates the `legislator-image` (Image type) field with Webflow-hosted assets via the Webflow Assets v2 API. Per-state override registry handles jurisdiction-specific extraction (e.g., FL `official-website` from `links[]` "member detail page").
- **Organization sync** (monthly 1st 08:00 UTC): Webflow → Pinecone
- **Voatz → Brevo user sync** (every 30 min): Voatz → Brevo contact lists
- **Voatz → Brevo full-attribute sync** (monthly 1st 02:00 UTC): re-imports attributes for contacts already in each list
- **Opt-outs are never re-added** (SYNC-122): both jobs skip anyone on DDP's suppression list (ddp-broker-py `GET /api/email/suppressions/`, BROKER-305, service token) or blocklisted in Brevo; the 30-minute job also looks up each would-be new contact in Brevo and skips anyone who unsubscribed from that list. If the suppression list or a Brevo lookup cannot be read, those people are not added that run (they are retried on the next). The monthly job never adds anyone. Needs the broker with BROKER-305 deployed first, or nobody is added.
- **Webflow CMS batch jobs** (weekly Mon 03:00 UTC): Fill fields, sync refs, detect bill duplicates
- **API health check** (nightly 09:00 UTC): POSTs to `/get_events` for every configured Voatz org, asserts non-empty JSON results, and fires a Zapier alert on any failure. Manual run: `.venv/bin/python scripts/check_api_health.py [--dry-run]`

### Service Topology

```
nginx (:80/443)
  └── DDP-API (:5000) — Auth gateway + API proxy
        ├── VoteBot (:8000) — Chat/RAG (read-only)
        └── DDP-Sync (:8001) — Data pipelines (this service)
```

DDP-Sync is not exposed externally. All external traffic goes through DDP-API's catch-all proxy (`/sync/*`, `/trigger/*`).

### Pub/sub events

DDP-Sync publishes Redis pub/sub events that other services consume. Subscribers handle missed events via their own startup reconciliation; failures publishing are logged but never raised.

| Channel | When | Payload | Consumer |
|---|---|---|---|
| `votebot:cache:invalidate` | After a successful bill text re-ingestion (`chunks_created > 0`) and `set_bill_version()` update | `{"slug": "...", "reason": "bill_version_change", "version_note": "..."}` | VoteBot's button-cache subscriber clears `votebot:button:{slug}:summary` and `votebot:button:{slug}:pros_cons`. See [PLAN-quick-action-buttons.md](https://github.com/Digital-Democracy-Project/votebot/blob/main/plans/PLAN-quick-action-buttons.md) Phase 5. |

**Updated 2026-07-26 (Phase 4, PR #4):** the `ddp:bill_version:{webflow_id}` Redis record is now VoteBot-cache-only — `version_date`/`version_note`/`bill_slug`, so VoteBot's startup reconciliation can map webflow_id → slug without an extra Webflow API call. It no longer carries `chunk_count`, and it's no longer what `check_and_reingest_version` checks to decide "have we seen this version" — that check, and the surplus-chunk-deletion `chunk_count` it needs from the *previous* version, now come from `ddp-broker-py`'s `BillVersion` table via `broker_client.get_latest_bill_version()`/`write_bill_version()` (`ddp-infra`'s `PLAN-bill-document-provenance.md`, Phase 4). This closes a real risk the old Redis-only design had: the Mac Studio dev and EC2 civic production `ddp-sync` instances point at genuinely separate Redis, so each could independently decide "this is a new version" — a single shared Postgres table has no second instance left to diverge against. A `ddp-broker-py` read failure skips that bill's check for the run rather than treating it as "never seen" (an outage shouldn't look like every bill just became new).

## Configuration

- **Production**: AWS Secrets Manager (`ddp-sync/credentials`)
- **Local dev**: `.env` file (copy from `.env.example`)

Config is loaded once at startup. Source priority: Secrets Manager → `.env` → defaults.

### Webflow CMS package

All Webflow CMS batch logic lives in `src/ddp_sync/webflow_cms/` — a self-contained subpackage with `WebflowClient`, service classes (`BillOrgSyncService`, `DuplicateBillsService`, fill services), models, and utilities. It was previously maintained as a separate repo (`FillWebflowFields`, now deprecated) and absorbed here on 2026-06-03 so all cron-facing code lives in one place.

### Webflow API tokens

DDP-Sync uses two distinct Webflow API tokens with different scopes:

| Secret key | Scopes | Used by |
|---|---|---|
| `webflow_api_token` | `cms:read cms:write` | All Webflow CMS item PATCHes (bills, legislators, organizations) |
| `webflow_assets_read_write_key` | `assets:read assets:write` | Phase-3 photo upload pipeline (`POST /v2/sites/{id}/assets`); without this, `upload_photos: true` runs disable photo uploads with `metric=webflow_assets.config_error` per record |

The `cms:*` token does NOT carry `assets:write` — confirmed via 2026-04-30 production smoke (returned 403 OAuthForbidden on `POST /assets`). Keep them as separate keys so each can be rotated independently and the principle of least privilege is preserved.

### LegBot dispatch (CAMS)

`src/ddp_sync/services/legbot_client.py` (added 2026-07-21, `ddp-agents`' `PLAN-legbot.md` Phase 3) dispatches bill-analysis questions to LegBot — CAMS's legislative bill agent — via CAMS's generic task API, then reads the structured answer directly off CAMS's local filesystem (no HTTP result endpoint, matching how CAMS's own Agent Smith reads that same directory in-process). Only runs from the local Mac Studio `ddp-sync` instance, not EC2 production — same box as CAMS, no WireGuard hop needed.

| Env var | Default | Purpose |
|---|---|---|
| `CAMS_BASE_URL` | `http://localhost:8000` | CAMS's API base URL |
| `CAMS_API_TOKEN` | `""` | Bearer token for CAMS's task API (matches CAMS's own `CAMS_API_TOKEN`) |
| `CAMS_ARTIFACTS_DIR` | `""` (must be set) | Absolute path to `ddp-agents`' `artifacts/` directory — machine-specific, not guessed |
| `LEGBOT_DISPATCH_TIMEOUT_SECONDS` | `1200` | AGENTS-42: now specifically the *inference* timeout — how long `_dispatch_and_await`'s poll loop waits for a task to finish once `ddp-agents`' CAMS reports its `mlx_generation_started_at` marker as populated (real MLX generation has begun), measured from that moment. Raised 2026-08-15 from a hardcoded 120s — too short for an MLX-routed call under real pool contention (LegBot serializes all MLX-bound calls, see `ddp-agents` CLAUDE.md's LegBot section). On timeout, this client now also sends a best-effort `DELETE /api/v1/tasks/{task_id}` to CAMS so the abandoned task doesn't keep running as an orphan (SYNC-20) — a cancel failure is logged but never masks the original timeout error. |
| `LEGBOT_REQUESTER_LABEL` | `ddp-sync (Mac)` | AGENTS-268: how this ddp-sync names itself to CAMS in every LegBot task (`requested_by`), with the run kind, bill and run id the runners add (`requested_via`, `jurisdiction`, `gov_id`, `run_id`), so `cams status` shows who asked and for which bill. A second ddp-sync (a dev sample run) sets its own. Text, cut to 200 characters. |
| `LEGBOT_QUEUE_WAIT_TIMEOUT_SECONDS` | `3600` | AGENTS-42 (2026-08-19): the *queue-wait* timeout — how long `_dispatch_and_await` waits from dispatch for `mlx_generation_started_at` to first appear before giving up, before `LEGBOT_DISPATCH_TIMEOUT_SECONDS` above ever takes over. Added after a single crashed MLX request wedged `ddp-agents`' single-instance MLX pool and 45 consecutive tasks each burned their full (old, single, too-short) dispatch timeout waiting for a pool turn that never came — ~14h wasted. If the marker never appears at all (a non-MLX-routed task, or an older CAMS deployed without this field), this generous ceiling is what bounds the wait instead — still finite, just not the older, tighter number, since a genuinely-still-queued task and a task that will never start look identical until one of them actually happens. |
| `LEGBOT_POLL_INTERVAL_SECONDS` | `1` | SYNC-39: how often `_dispatch_and_await` asks CAMS whether a task has finished. Was a hardcoded `5`. The dominant cost of that was latency on every call, not cache loss: measured on VA 2026S1 (2026-08-27) from CAMS's own un-quantised `mlx_artifact_started`→`mlx_artifact_complete` timestamps, real generation ran a median of **1.72s** (p90 3.57s, n=220) while the client observed **5.10s** — so ~3.4s of every call was this loop sleeping, across 220 calls in an 830s run. A second, weaker effect: the interval also sets how long a bill leaves its MLX worker idle between calls, which is how competing bills claimed warm workers (13 of 18 cold `concept_statements` prefills). Do not over-claim that one — shortening the interval shortens the competitor's cadence too, so the steal rate may not improve; and on a small-bill corpus a lost prefill costs under a second (median 0.80s), though it costs far more on a large bill. Rejected below 0 or non-finite, falling back to the default rather than raising. `scrapebot_client.py` keeps its own `5` deliberately: its mint holds no per-bill cache. |
| `LEGBOT_ORG_RESEARCH_MAX_ORGANIZATIONS` | `500` | Cap on how many organizations `pipelines/bill_organization_position_research.py` will dispatch `verify_bill_position` calls for per invocation. Raised 2026-08-15 from a hardcoded 20 — some bills have hundreds of real supporting/opposing organizations. |
| `LEGBOT_ORGANIZATION_CONTENT_ENABLED` | `false` | SYNC-107: after org-position research confirms a position for an organization that still has no description, ask LegBot for its "About" content (`describe_organization`, AGENTS-104) and save it through the broker (`POST /api/organizations/<pk>/content/`, BROKER-204; empty fields only). Turn on only after BROKER-204 (the broker write) is deployed and AGENTS-104 (the LegBot question type, ddp-agents #332) is live on a reloaded CAMS; try one bill first and read the `organization_about_summary` log line. Rollback = turn it off. An organization that fails stays without a description and is asked again the next time a research run confirms a position for it. |
| `LEGBOT_ORGANIZATION_LOGO_ENABLED` | `false` | SYNC-161: after the About step, look for the logo of each organization a confirmed position resolved to and that the broker says needs one (`organization_needs_logo`, BROKER-502): Wikidata/Commons matched by website, then the organization's own site checked by LegBot `judge_logo` (AGENTS-240), then the parent's logo; stored by the broker (`POST /api/organizations/<pk>/logo/`). A rollout switch, not an approval step. Turn on only after BROKER-502 is deployed and AGENTS-240 is live on a reloaded CAMS; read the `organization_logo_summary` log line. The existing organizations are done with `scripts/backfill_organization_logos.py`. Rollback = turn it off. |
| `ORGANIZATION_LOGO_CATCH_UP_ENABLED` | `false` | SYNC-170: this host runs the weekly organization logo catch-up (`organization_logo_catch_up` in `config/sync_schedule.yaml`: Saturday 16:00 UTC, at most 1,500 organizations from the broker's due list through `backfill_organization_logos`; one summary log line, one alert if it fails or stops early). Mac only; Ramon turns it on after the first full catch-up. |
| `WIKIPEDIA_DESCRIPTIONS_ENABLED` | `false` | SYNC-144: this host runs the quarterly Wikipedia paragraph job (`wikipedia_descriptions` in `config/sync_schedule.yaml`) and answers `/trigger/wikipedia-descriptions`. Both this and the yaml `enabled` are needed |
| `WIKIPEDIA_CONTACT` | `""` (unset) | SYNC-144: optional shared DDP contact for the Wikipedia job's user agent, which Wikipedia asks for. Set per host in its own environment, never in code, the repo, docs or tickets. Empty leaves the user agent with the web address only; set, it is added as `DDPSync/1.0 (Digital Democracy Project; <web address>; <contact>) httpx` |
| `LEGBOT_ORGANIZATION_RESOLUTION_MODE` | `off` | SYNC-97: the resolve step after verify. `off` asks nothing; `suggest` shows LegBot a shortlist of existing organizations for each newly confirmed position on a stub and has the broker record the answer (nothing changes); `act` also asks the broker to apply a non-null answer (the broker's own act setting, off by default, decides). Any other value means `off`. Needs the broker's `/api/organization-resolution/` routes (BROKER-191) and LegBot's `resolve_organization` (AGENTS-112); turn on `suggest` only after both are deployed, and `act` only after both gates (SYNC-98) are recorded. |
| `LEGBOT_PERSON_RESOLUTION_MODE` | `off` | SYNC-150: the person step before it. A newly confirmed stub the broker takes as a person (BROKER-441) goes to LegBot `resolve_person` (AGENTS-220) instead of the organization resolver. `suggest` records the answer on the broker; `act` also asks the broker to link a named legislator (the broker's own `PERSON_RESOLUTION_ACT_ENABLED`, off by default, decides). Any other value means `off`. Turn on `suggest` after both are deployed, and `act` only after `scripts/person_resolution_gate.py` passes offline and shadow. |
| `LEGBOT_POLL_RETRY_MAX_ATTEMPTS` | `5` | SYNC-60 (2026-09-11): `_dispatch_and_await`'s status poll (`GET /api/v1/tasks/{task_id}`) retries a *transient* failure — a connection-level error (CAMS unreachable, e.g. a brief window during a `cams reload`) or a `5xx` HTTP response (CAMS reachable but overloaded/erroring) — against the *same* `task_id`, rather than treating either as a real task failure. Confirmed live 2026-09-11: a 947-bill backfill fired near-simultaneous polls and CAMS returned real `500`s 618 times over ~6 minutes; at least two affected bills had actually finished successfully on CAMS's side, but the poller gave up on the first `500` and never came back to collect the result. A non-5xx error (e.g. a 404) is **not** retried — no change to that path. Exhausting the retry budget cancels the orphaned CAMS task and raises `LegBotDispatchError`, the same as a normal client-side timeout (SYNC-20) — never an unbounded wait. |
| `LEGBOT_POLL_RETRY_BACKOFF_SECONDS` | `2.0` | SYNC-60: fixed backoff between the retries above. Deliberately separate from `LEGBOT_POLL_INTERVAL_SECONDS` (that cadence is tuned for throughput against a *healthy* CAMS; retrying a transient failure calls for a little more breathing room, not the same brisk interval). Rejected below 0 or non-finite, falling back to the default rather than raising, same posture as `LEGBOT_POLL_INTERVAL_SECONDS`. |
| `LOG_FILE` | empty (off) | SYNC-283: the service's own rotating log file. Empty = lines go to stdout/stderr as before (on the Mac that is one launchd-redirected `logs/ddp-sync.log` that never rotates). Set = every line, the stdlib ones and the pipelines' structlog ones, goes to this file, rotated at midnight. `scripts/start-ddp-sync.sh` sets it to `logs/ddp-sync-app.log` when `.env` does not name one (`LOG_FILE=` empty turns it off). Takes effect at the next service start. |
| `LOG_BACKUP_DAYS` | `14` | SYNC-283: old log files kept, one per day, so at least 14 days stay on disk however busy a day is. About 120 MB a day on the Mac (123 MB in 25 h on 2026-12-20), so about 1.7 GB for 14 days. |
| `BILL_ARTIFACT_FULL_SWEEP_DAYS` | `7` | SYNC-281: a LegBot session run works only on the broker's bulk "needs work" list, except that every this many days per (jurisdiction, session) a run is a FULL SWEEP that checks every bill one by one (the old walk), so a bug in the bulk list cannot hide a bill for long. `0` = every run is a sweep (the bulk list is off). One value for every state. Blank, garbage or negative falls back to 7 with a warning. |
| `BILL_ARTIFACT_BULK_AUDIT_BILLS` | `50` | SYNC-281: each bulk run re-checks this many random bills the bulk list did NOT include (read-only, the per-bill coverage rule) and logs a WARNING `bulk_candidate_under_inclusion bills=<n>` if any needs work (a finding for the broker route) and adds those bills to this run's candidates. `0` = off. |
| `BILL_ARTIFACT_UPSTREAM_PAIRING_ENABLED` | `false` | SYNC-281: when `true`, a bulk run and a dry run also read api-v3's latest version of every bill of the session (`GET /ddp/legbot/latest-versions`, OPEN-1788) and add a bill whose latest upstream version differs from the broker's (`upstream_newer`). The api-v3 route has been live since 2026-12-21 (OPEN-1788). Off by default: turn it on with this host environment value and a restart, after one dry run. |

**SYNC-281: a session run asks the broker ONE bulk question instead of checking every bill.** `POST /trigger/bill-artifact-generation` (and the archive hook's run) used to list every bill of the session and check each one (3 to 4 calls, about 0.57 s a bill beside another run: NJ 11,875 and US 119 20,988 bills took hours while about 0.3 % needed work). `pipelines/bulk_candidates.py` now pages `GET /api/bill-artifacts/needs-work/?jurisdiction=&session=&kinds=&after=&limit=&include_covered=true` (BROKER-921, service token) and the run works only on the bills it names; each listed bill still goes through the same per-bill rules (the safety net), so an over-included bill is harmless. **The broker route and api-v3's `GET /ddp/legbot/latest-versions` (OPEN-1788) are not built yet**: until the broker has the route every run falls back to today's full walk (WARNING `bulk_candidates_failed_full_walk_fallback`, result `candidate_mode: "full_walk_fallback"`). What the routes must return, and what ddp-sync checks:
- needs-work page: `results` (each `bill_openstates_id`, `gov_id`, `latest_version_id`, `version_note`, `version_date`, `needs: [{kind, reason}]` with reason `missing` / `rejected` / `failed` / `unknown_version`; an up-to-date bill has `needs: []` with `include_covered=true`), `next_after` (cursor, `null` at the end) and, as keys of the answer, `session_bills_in_broker`, `bills_up_to_date`, `bills_listed_total`. Kinds asked = the run's artifact types among the eight non-changelog kinds (`bill_summary`, `bill_impact_analysis`, `bill_pros_cons`, `bill_vote_yes_frame`, `bill_vote_no_frame`, `bill_supporting_orgs`, `bill_opposing_orgs`, `bill_topics`). A `failed` row (a decline is one) is dropped from the list unless `retry_failed`. Stale model/prompt pins are NOT in it (`/stale/` keeps them, Ramon SYNC-205).
- Checks: `bills_up_to_date + bills_listed_total == session_bills_in_broker` and the rows seen match those counts (fewer listed rows than `bills_listed_total` is never tolerated, because the listed bills are the rare work set; the up-to-date count may drift by 0.5 %, at least 5, while bills move between pages); `session_bills_in_broker` is compared with api-v3's own bill count for the session (the bill list's `total_items`, same filter as the lister); the difference is bills the broker holds no row for, found by listing api-v3's bills and taking away the ones the broker answered about, and walked the old way. Any failure (404 from an older broker, timeout, bad body, a cursor that does not advance, a mismatch) = the full walk, never an empty list.
- **Full sweep:** `trigger_scraper_session_pipeline` decides it (it holds the overlap lock): a run is `candidate_mode: "full_sweep"` when the body says `full_sweep: true`, `BILL_ARTIFACT_FULL_SWEEP_DAYS` is 0, or the session's Redis key `ddp:legbot_full_sweep:<JURISDICTION>:<SESSION>` (no expiry; an ISO time) is missing, unreadable, in the future or that many days old; otherwise `bulk`. The key is written only when a real (not dry), unlimited full sweep ends without being cut off, stopped early or partial/failed. `candidate_mode` is `explicit_list` for a caller's own `bill_candidates` and `full_walk_fallback` for a bulk run that fell back or that the list cannot answer (a `policy_statement` run, or a run with none of the eight kinds, e.g. only `bill_changelog`).
- **Not covered by the bulk list (the weekly sweep finds them):** a bill that lacks only a `bill_changelog` or concept statements. A NEW version of a bill makes the eight kinds missing, so it is listed, and then every rule runs for it, changelog and concept statements included.
- **Dry run:** `POST /trigger/bill-artifact-generation` with `dry_run: true` prints, in the result's `candidate_stats` and the log line `session_pipeline_candidate_stats`, `mode`, `bulk_size` next to `per_bill_count` (the session's bill count), `not_in_broker`, `bills_up_to_date`, `upstream_newer`, `audited` / `audit_under_included`, `broker_pages` and `list_seconds`, and the estimates `estimate_bulk_seconds` (pages x 1 s + listed bills x 0.6 s) and `estimate_per_bill_seconds` (bills x 0.6 s), labelled `estimate_basis`. A dry run of a full sweep reads the bulk list too (without walking the bills the broker lacks), so one dry run shows both numbers for NJ and US. The record of a background run saves `request.full_sweep` and `candidate_mode`, never a list: a resumed run works its list out again.

**2026-09-11 (SYNC-61): in-flight dispatches are tracked in Redis and recovered, not lost.** Before this, the only
record of a dispatched CAMS task was this process' own in-memory poll loop — if `ddp-sync` crashed or restarted
mid-poll, that record was gone even though CAMS itself often kept running and finished the work. A 947-bill
`bill_changelog` backfill found 193 of 723 dispatched tasks had already finished with real, complete answers
sitting untouched on disk hours after the poller died. `dispatch_bill_changelog` now records its `task_id` in
Redis (`ddp:legbot:task:*`, sibling to the scraper pipeline's own `ddp:sync:task:*`) before polling begins, and
`app.py`'s existing `_zombie_sync_watchdog` (30-minute loop) sweeps stale records: a genuinely-completed CAMS
task's real result is recovered and written to the original placeholder (no re-dispatch); a genuinely-failed one
falls through to the existing `retry_failed` mechanism (SYNC-42). Scoped to `bill_changelog` today; other
artifact types can follow later.

**2026-09-11 (OPEN-275/OPEN-276): a pre-dispatch replica-freshness check exists but is off by default in code (on for the LegBot host).** ddp-infra's
`PLAN-rds-local-postgres-replication.md` sets up Postgres logical replication from RDS into the Mac's own local
Postgres, so LegBot dispatch could read RDS-loaded (cloud-owned-jurisdiction) bills through the Mac's *existing*
local read path instead of a separate RDS-facing service. `services/replica_freshness.py`'s
`check_bill_version_freshness()` (a per-bill, fail-closed content-hash comparison against RDS) and a jurisdiction
allowlist (the manifest's `enrollment.legbot_replica` since SYNC-142/157; the env list is deleted) are wired into `_process_bill_inner`, both gated behind
`REPLICA_FRESHNESS_CHECK_ENABLED` (default `false`). **Updated 2026-12-29 (SYNC-312):** the replication it was
waiting for exists (OPEN-269, OPEN-271 and OPEN-275 are Done; the Mac's replica has run as a logical subscription since
mid-December). The code default stays `false`, set per host: the check is ON on the host that runs LegBot (the Mac) and OFF
on the production EC2 host. Turning it on needs an RDS dispatch-time credential on the host (without one every bill is
skipped, because the check fails closed), and the replica health script (OPEN-274, `RDS_MONITORING_DATABASE_URL`) has never
been run live. Whether to keep the per-bill RDS check or delete it in favour of a replication-lag alert read from the local
replica is open on SYNC-312 (default if undecided by 2027-01-15: delete the per-bill RDS check). This targets the same "how does LegBot dispatch see RDS-loaded data" problem SYNC-59's own
`RDS_OPENSTATES_API_BASE` setting also anticipated, via a different mechanism (replication vs. a second api-v3
instance) — the two have not been reconciled; see CLAUDE.md before building on either.

**2026-08-14/15 full-pipeline validation:** all of the above was live-validated end-to-end against a real bill (WA HB 2499) through the real dev `ddp-sync` → CAMS → `ddp-broker-py` path — every `BillArtifact` question type plus organization-position research completed and landed real content in the dev broker. This run is also what surfaced the two config gaps above and the AGENTS-16/SYNC-20 zombie-task fixes, plus a separate, still-open `ddp-broker-py` bug (BROKER-79 — that repo's own "latest BillVersion" resolution uses insertion order, not real chronology) and SYNC-19 (`session_pipeline_runner` can report an artifact as "generated" even when the row it wrote has `status="failed"` — filed, not yet fixed).

**Updated 2026-07-26 (Phase 8, PR #3):** now wired into a real write path. `pipelines/bill_artifact_generation.py` orchestrates dispatch → Pinecone ingest → a `ddp-broker-py` write (`broker_client.write_bill_artifact()`, `POST /api/bill-artifacts/`, shared-secret `ServiceTokenAuthentication` via `DDP_BROKER_API_TOKEN`) for `bill_summary`/`bill_pros_cons`. `model_version`/`prompt_version` are left null on every write — CAMS's task snapshot exposes a coarse `backend` tag, not LegBot's precise `model_used` string (tracked separately, `ddp-agents`' `PLAN-legbot.md` §14/AC15, not yet built). See `ddp-infra/PLAN-bill-document-provenance.md` Phase 8 for the full design and the production write path (still gated on `ddp-api`'s proxy + the EC2 broker's WireGuard peer — this only runs from the local Mac Studio instance today).

### Enterprise-search pipeline: `ddp-knowledge-base` and `ddp_bill_search` (SYNC-83/87/89/90/91)

`PLAN-enterprise-search.md` (ddp-infra) adds a second Pinecone index, `ddp-knowledge-base`, keyed by
canonical ids, and keeps api-v3's `ddp_bill_search` projection fresh. The legacy `votebot-large` path
is untouched. **As of 2026-10-05 the embedding hook and the search refresh are switched on in the
checked-in schedule, but each only acts on a host that also has its environment gate** (the table's
Gate column); the backfill and organizations are manual. See `CLAUDE.md` for the rules and
`primitives.md` for the building blocks.

| Piece | What it does | Gate |
|---|---|---|
| Embedding hook (SYNC-83) | After a jurisdiction's archive: embed each bill's per-version text (no version diffs, no votes) | `openstates_archive.knowledge_base_embedding.enabled` (on in the checked-in file since 2026-10-05) **and** `KNOWLEDGE_BASE_INDEX_NAME` (the real per-host gate: set only on the EC2 broker host) |
| Search refresh (SYNC-87) | After a jurisdiction's archive: `POST /ddp/search/refresh` on the RDS-backed api-v3 until drained | `openstates_archive.bill_search_refresh.enabled` (on in the checked-in file since 2026-10-05), plus `RDS_OPENSTATES_API_BASE`/`_KEY` (the real per-host gate) |
| Backfill (SYNC-90) | `POST /trigger/knowledge-base-backfill/{jurisdiction}`: three default stages (current, prior-sessions, history; a `diffs` stage exists but is not run), checkpoint per jurisdiction and stage, blackout window 04:45-07:00 UTC | manual; `dry_run=true` default |
| Reconcile plan (SYNC-95) | `POST /trigger/knowledge-base-reconcile/{jurisdiction}`: the dry run of the reconcile pass. Counts the archived bills the Redis version cache has no record of and estimates their documents, chunks, tokens and dollars from a sample of 20; writes nothing; the result is the log line `knowledge_base_reconcile_plan` | manual; always a dry run |
| Ledger embed (SYNC-287) | `POST /trigger/knowledge-base-ledger-embed/{jurisdiction}?max_usd=N[&execute=true]`: the ledger pass (`_reconcile_from_ledger`, the hook's own code) for ONE state, on request, with a dollar cap, orphan deletion forced off. Dry run by default; answers 202 at once with a `run_id`, the plan and the run happen afterwards and are read with `GET /trigger/knowledge-base-ledger-embed/{run_id}`; `execute=true` takes the state's pipeline lock and embeds; the outcome is the log line `knowledge_base_ledger_embed_done` | manual; `max_usd` required; no new setting |
| Organizations (SYNC-91) | `POST /trigger/knowledge-base-entities/organizations`; read from ddp-broker-py `/api/organizations/` (BROKER-144). Legislators are not embedded (SYNC-94) | manual; `dry_run=true` default |

**Reconcile (SYNC-95, off by default).** The embedding hook only lists bills archived or changed since a
watermark, so a bill nobody has touched since it was archived (a newly enrolled state, a gap after a
Pinecone or Redis problem) is never embedded by it. `openstates_archive.knowledge_base_embedding.
reconcile.max_bills_per_run: N` also embeds up to N bills per run (a random slice, bills attempted) that the Redis version cache has no
record of, the way the LegBot pipeline dispatches only what is missing. It ships at `0` (off) because
spend is per bill (a federal bill can be hundreds of thousands of tokens); turn it on deliberately and
watch for `knowledge_base_reconcile_backlog`. The version cache is now the record of what is embedded:
its knowledge-base entries no longer expire.

`knowledge_base_embedding.ledger.max_bills_per_run: N` (SYNC-95, needs api-v3 OPEN-319's
`GET /ddp/embedding/ledger`; ships at `0`) replaces both of the above with one reconcile against api-v3's
own list of the documents each bill should have: a missing document, a source row that changed, and (with
`delete_orphans`) a document no longer listed are all found on every run, with no watermark. Up to N bills
are attempted per run. Dry-run it with `POST /trigger/knowledge-base-reconcile/{jurisdiction}?ledger=true`.

**Ledger embed (SYNC-287): re-embed one state now, without a re-archive, with a dollar cap.** The archive hook above is the only
thing that embeds on its own, and `?ledger=true` on the reconcile route only plans. `POST /trigger/knowledge-base-ledger-embed/{jurisdiction}?max_usd=N`
runs the same ledger pass the hook runs for one state when you ask for it:

| | reconcile route (`?ledger=true`) | backfill route | archive hook (ledger) | **ledger-embed route** |
|---|---|---|---|---|
| writes | never | yes, staged | yes | yes, only with `execute=true` |
| what it embeds | nothing (plans) | whole stages, ignores `embedding_sessions` | missing and changed documents | missing and changed documents (the hook's code) |
| cost limit | none needed | none | none (`max_bills_per_run` counts bills; 1,000,000 = no cap) | **`max_usd` required; refuses and stops at the cap** |
| orphan deletion | counted if configured | no | only if `delete_orphans: true` | **never** |
| when | on request | on request | after each archive | on request |

- `max_usd` is required and positive (422 otherwise). It is an ESTIMATE, not a billed amount: the same formula as the dry run (4 characters per token,
  $0.13 per million tokens). The plan's `estimate.usd` is a 20-bill sample extrapolated, an order of magnitude, and it counts a changed bill at its full
  size. If it is above `max_usd` the run does not start (422). While running, each bill is sized first (the characters of the documents the version
  record does not have or whose text hash differs); a bill that would take the running estimated spend over `max_usd` is not embedded and the run stops
  cleanly (`stopped_reason=cap_reached`). The spend that counts is what was really embedded. Real billing can differ by the estimate's error.
- Always 202 with a `run_id` (the plan of a big state reads every ledger page and a sample of bill details with no overall time limit, so no request waits for it). The record is SYNC-280's mechanism (the same Redis store methods, record shape and heartbeat, its own key prefix; `lost` after 10 minutes without a heartbeat): `GET /trigger/knowledge-base-ledger-embed/{run_id}` returns `status` (queued, running, completed, partial, failed, lost), `error` (`estimate_over_cap`, `plan_error:<why>`, `state_busy`, `pipeline_error`, or the stop reason of a partial run) and `result` (`plan`, `would_embed`, and `run` when it embedded). A restart ends the run (marked `lost`); call again.
- Dry run by default: no `execute=true`, no write, no lock; the record's `result` is the plan and `would_embed`. Run it, read it, then repeat with `execute=true`.
- `execute=true` takes the state's pipeline lock (the one scrape and archive hold): 409 while any of them, or another run of this route, holds it. The
  lock is held until the run ends. The sessions are the manifest's `enrollment.embedding_sessions` (none listed = every stored session), as in the hook.
- Resume: no checkpoint of its own. A document the run embedded is recorded in the version records and drops out of the next ledger comparison, so after a
  `cap_reached`, `failed_bills_limit` (20 failed bills) or a crash, call again (with a higher `max_usd` if the cap stopped it) and it continues. Bills are
  read in ledger order; a bill that failed stays out of step and is tried again.
- Result: `knowledge_base_ledger_embed_start` (the plan) and `knowledge_base_ledger_embed_done` (`estimated_usd_spent`, `documents_embedded`,
  `documents_new`, `documents_reembedded`, `bills_skipped_unchanged`, `bills_failed`, `orphans_seen`, `orphans_deleted` (always 0), `stopped_reason`
  `done` | `cap_reached` | `failed_bills_limit` | `error`, `bills_not_reached`). `documents_new` and `documents_reembedded` count bills that finished clean.
- Which host: the one with `KNOWLEDGE_BASE_INDEX_NAME` set (EC2). It needs this code in the image and the embedding settings it already has.

New setting: `KNOWLEDGE_BASE_INDEX_NAME` (env, default unset = disabled; per host, never on the
votebot/ddp-api instance). Redis keys: `ddp:bill_version:{ocd_bill_id}` (bills),
`ddp:bill_version:organization:{id}` (organizations),
`ddp:kb_embed:since:{jurisdiction}` (live-hook watermark), `ddp:kb_backfill:{jurisdiction}:{stage}`
(backfill checkpoint), `ddp_sync:kb_backfill:lock:{jurisdiction}` (one backfill at a time).

**Shipped values in `config/sync_schedule.yaml` (2026-10-08).** `knowledge_base_embedding.enabled: true` for fl, us, va, mi, wa, az, ut;
`reconcile.max_bills_per_run: 0` (off); `ledger.max_bills_per_run: 1000000` (the ledger pass is on, effectively uncapped);
`alert_backlog_over: 100` (Slack alert when a run falls back from the ledger or leaves more than 100 bills out of step; was 0 until
SYNC-95's ddp-sync #203, `91eda71`); `delete_orphans: false`. A host uses these only after it has pulled this file and recreated ddp-sync.

**Status (2026-10-08, from the prod agent's `ops-handoff` notes; recorded, not re-run).** The staged backfill is complete: all 21 stages
(`current`, `prior-sessions`, `history` for FL, US, VA, MI, WA, AZ, UT) are done with no failed bills. Version diffs are not embedded
(decided 2026-10-05; the live hook no longer writes them) and neither are votes or legislator profiles (SYNC-94). The 5,121 organizations were
embedded by SYNC-91. `ddp-knowledge-base` held 431,380 vectors on 2026-10-07. The live hook and ledger pass are running on the EC2 host
(`faa9630` as of 2026-10-07 22:10 UTC, so it does not yet have the `alert_backlog_over: 100` value). Record expiry: knowledge-base entries
written before the no-expiry change carried a 90-day Redis expiry, and each state's first ledger pass makes its records permanent. On
2026-10-07, 62,432 of 66,539 records were permanent (Florida's pass ran early by hand); the remaining 4,107 are Michigan's and flip with its
archive pass (05:00 UTC on 2026-10-08). Check the host rather than assuming.

**Prerequisites for the hook on a host:** an api-v3 that serves the OPEN-311 fields
(`archived_document_id`, `version_stage`, `version_ordinal`) and the OPEN-317 XML-first version pick
(both live on the RDS-backed instance; the Mac's local api-v3 is a separate deploy and is not needed
while the Mac has no `KNOWLEDGE_BASE_INDEX_NAME`), plus `KNOWLEDGE_BASE_INDEX_NAME` and the OpenAI and
Pinecone keys in that host's own environment. **Set the index name on one host only**: each host has its
own Redis version cache, so a second host would embed the same changes again and pay twice.

## API

All endpoints are prefixed with `/ddp-sync/v1` (set in `src/ddp_sync/app.py` as `API_PREFIX`). The paths in the tables below are **relative to that prefix** — combine them when calling the service.

For example, the unified sync endpoint:
- **From localhost on EC2**: `http://localhost:8001/ddp-sync/v1/sync/unified`
- **From the public proxy** (DDP-API forwards to `/ddp-sync/v1/sync/{path}`): `https://api.digitaldemocracyproject.org/sync/unified`

### Sync Endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | `/sync/unified` | Trigger batch or single sync |
| GET | `/sync/unified/status/{id}` | Poll task status |
| POST | `/sync/unified/all` | Trigger sync for all content types |

The `/sync/unified` endpoint accepts optional `target` and `all_sessions` parameters:
- `target`: `"all"` (default), `"webflow"` (CMS only), or `"pinecone"` (vector store only)
- `all_sessions`: `true` to bypass session/jurisdiction filters for backfill

### Trigger Endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | `/trigger/bill-version-check` | Trigger daily bill sync (Flow 1 + Flow 2) |
| POST | `/trigger/bill-status-sync` | Trigger Webflow CMS status sync only (Flow 1) |
| POST | `/trigger/bill-artifact-generation` | Fill in missing BillArtifact rows (bill_summary, bill_pros_cons, etc.) for one jurisdiction/session, or for a caller-supplied `bill_candidates` list (SYNC-63). OPEN-290: also the WireGuard entry point OPEN-193's EC2-broker instance and the archive-completion hook use, sharing the same Redis overlap lock (SYNC-48) as any manual call -- `/trigger/scraper-session-legbot` (SYNC-59) is retired, consolidated into this endpoint |
| POST | `/trigger/bill-artifact-redo` | The "redo older versions" run (SYNC-206): one state and one artifact type; redoes the complete AI rows an older prompt wrote (the broker's stale list), over the same row. `dry_run` is required; never scheduled; 202 + `run_id`, counts at `GET /trigger/bill-artifact-redo/{run_id}`; 409 while another redo runs. Needs CAMS with AGENTS-282 and a broker with BROKER-649 |
| POST | `/trigger/legbot-analyze-bill` | On-demand single-bill LegBot analysis, for ddp-next's interactive UX |
| POST | `/trigger/legbot-analyze-bill-full` | Run every requested artifact type (default: all 8) plus org research for one bill, in a single call |
| POST | `/trigger/user-sync` | Trigger Voatz → Brevo incremental sync |
| POST | `/trigger/full-sync` | Trigger Voatz → Brevo full-attribute sync |
| POST | `/trigger/legislator-bio-sync` | Trigger legislator bio + contact sync (federal in Phase 1; state in Phase 2) |
| POST | `/trigger/webflow/{job}` | Trigger specific Webflow batch job |
| POST | `/trigger/openstates-scrape/{target}` | Trigger an OpenStates scrape job immediately (returns 202, runs in background) |
| POST | `/trigger/knowledge-base-backfill/{jurisdiction}` | SYNC-90: staged, resumable backfill of the `ddp-knowledge-base` index (`stage=`, `dry_run=true` default, `restart=`); 202, results in the log |
| POST | `/trigger/knowledge-base-reconcile/{jurisdiction}` | SYNC-95: dry run of the reconcile pass (unrecorded bills and an estimated cost from a sample); 202, result in the log as `knowledge_base_reconcile_plan` |
| POST | `/trigger/knowledge-base-ledger-embed/{jurisdiction}` | SYNC-287: the ledger pass for one state with a dollar cap (`max_usd` required, `execute=true` to write); 202 with a `run_id` at once, the plan and outcome in the record read by `GET /trigger/knowledge-base-ledger-embed/{run_id}` and in the log as `knowledge_base_ledger_embed_done` |
| GET | `/trigger/knowledge-base-ledger-embed/{run_id}` | SYNC-287: the record of a ledger embed run (status, error, result) |
| POST | `/trigger/knowledge-base-entities/organizations` | SYNC-91: embed organizations into `ddp-knowledge-base` (`dry_run=true` default); 202, totals in the log. Any other entity, including `legislators`, is a 404 (SYNC-94) |

`/trigger/docker-cleanup` — SYNC-119: run the nightly Docker cleanup (ddp-agents `deployment/scripts/docker-prune.sh`) once now (202), with the scheduled run's timeout and failure alert. Only on a host with `DOCKER_CLEANUP_ENABLED=true` (default off; 409 otherwise).

`/trigger/organization-logo-backfill` — SYNC-171: **the way to run the organization logo catch-up on production** (the Mac's ddp-sync; the script is for dev and dry runs). 202 at once with a `run_id` in every log line; the same run as the weekly schedule (`run_organization_logo_catch_up_job`). Query: `limit` (default: the whole due list), `older_than_days`, `dry_run`, `organization_ids=1,2,3` with `force=true` (re-check exactly those). 409 while a catch-up is running (with its run id), 503 when the run lock (Redis) cannot be read. An organization whose judging failed gets nothing written; ten in a row stop the run with one alert.

`/trigger/wikipedia-descriptions` — SYNC-144 (with BROKER-411): run the Wikipedia paragraph job once now (202). **`connectivity_check=true` (SYNC-305)** skips the job and makes ONE read-only GET to Wikipedia's summary service for a fixed article with the job's user agent, answering 200 `{ok, status, latency_ms, error}` (writes nothing, no broker call; works with the host flag off; run it from the host before the first real run). **A dry run unless the call says `dry_run=false`**: it lists the sitting legislators (every state the jurisdiction manifest scrapes, plus the federal one), fetches each one's Wikipedia opening paragraph (at most 4 requests a second, backing off on a 429) and logs the counts (`wikipedia_descriptions_summary`: found, no_link, not_an_article, empty, name_missing, unreachable, skipped, and `trimmed`, the found paragraphs cut at 1,000 characters); it sends nothing to the broker and alerts nobody. `dry_run=false` posts each result to the broker's `POST /api/legislators/<id>/wikipedia-description/` (service token `DDP_BROKER_API_TOKEN`); a repeat changes nothing. `jurisdictions=wa,ut` and `limit=20` narrow a rehearsal. Only on a host with `WIKIPEDIA_DESCRIPTIONS_ENABLED=true` (default off; 409 otherwise). The same job runs quarterly on the yaml `wikipedia_descriptions` block (`months: [1, 4, 7, 10]`, day 6, 11:15 UTC; a paragraph cut at 1,000 characters is posted with `adapted: true`, which the broker does not store yet) where that host flag is on, one run at a time, and stops after `max_consecutive_failures` Wikipedia or broker failures in a row or `max_runtime_seconds`, with one alert. For a printed dry run from a shell: `.venv/bin/python scripts/wikipedia_descriptions.py --limit 20` (dry run by default; `--send` posts). The host needs outbound HTTPS to en.wikipedia.org; the optional `WIKIPEDIA_CONTACT` host setting adds a contact to the user agent.

`/trigger/slack-citations` — SYNC-127: run the nightly Slack #legislation citation pull once now (202). It follows the yaml `slack_citations.mode`: `report_only` (the default) only logs what it would send; `write` verifies and stores them through the same path as `/trigger/verify-org-citations`. Only on a host with `SLACK_CITATIONS_ENABLED=true` (default off; 409 otherwise), which needs `SLACK_BOT_TOKEN` with `channels:history`. **SYNC-195: with a JSON body `{"since": "2026-10-08", "until": "2026-10-18", "limit": 200, "mode": "write"}` it is a one-off import of the citations posted on those UTC days instead (for a gap the nightly window missed): `limit` and `mode` are optional, it is `report_only` unless the body says `write`, it never changes `start_date` or `lookback_days`, and sending the same range again continues where a capped run stopped. For a whole batch send an explicit `limit` above its size (the yaml default of 200 would stop early) and treat the report-only totals (`bills`, `distinct_items`) as complete only when the logged `slack_citations_summary` shows `left_for_next_run=0`; the real run is the same body with `"mode": "write"`.**

`/trigger/openstates-archive/{state}` — SYNC-153: 202 for any state whose manifest entry has `archive.enabled` (`us`, or `usa`), 409 while that state's pipeline lock is held (a scrape pipeline or another archive), 404 otherwise (the `all` target is gone). Same retry and alert as the archive after a scrape; the outcome is the status record `openstates_archive_<state>` (`completed`/`failed`, with the attempt count).

`/trigger/openstates-scrape/{target}` — 202 (409 while the state's pipeline lock is held, SYNC-153). Valid targets: `patches`, `people`, `people-pull`, `fork-check`, `drift-check`, and any state the manifest says we scrape (status not `paused` or `probing`; `usa` for the US), which runs the same pipeline as its scheduled job: scrape, archive, LegBot (SYNC-152; the old `fl`/`wa`/`usa`/`secondary` batch targets are gone, and Pennsylvania no longer answers 404). The outcome is the status record `openstates_scrape_<state>` and the log, never the HTTP answer. An unknown target returns 404 with the current list.

**Comma-joined bills are refused (SYNC-278).** Bills go in ONE entry joined with `+` (`bill_no=HB1+HB2`, sent as `%2B`); a comma starts a new session entry. After an entry that carries `bill_no=`, a later entry that is only letters then digits (`HB4003`, `SB 12`) answers 400 "join bills with +, not commas" before anything starts. Session-code shapes in use (the PM's list from the manifest and the sessions we run; this repo's config and tests show only `119`, `2025-2026`, `2027-2028`, `222`): `90R` (TX), `114S1` (TN), `222` (NJ), `119` (US), `2027`, `2027-2028`, `2025-2026`, `58th-1st-regular` (AZ). All start with a digit or contain a dash. Assumption: no real session code is letters followed by only digits with no digit or dash start (like `S1`, `AB12`). A real session code can always be placed BEFORE the `bill_no=` entry, and then it parses as before. Narrowing the guard to 3+ digit numbers was considered and rejected: it would let short comma-joined bill numbers through, the very mistake the guard prevents.

`/trigger/bill-status-sync` accepts query params: `all_sessions` (bool), `jurisdiction` (str)

**Regenerating complete changelogs (SYNC-304, opt-in).** `POST /trigger/bill-artifact-generation` with `"regenerate_changelog": true`
asks LegBot again for every hop of each bill in `bill_candidates` whose stored `bill_changelog` is already `complete` (the normal run and
`retry_failed` never do: BROKER-130). Use it after a comparison fix, one state and one current session per run, **dry run first**
(`"dry_run": true` lists the hops as `changelog_hops_planned` and calls LegBot for nothing). The bill list is yours to give: ddp-sync
cannot read when a comparison changed. The request must be `artifact_types: ["bill_changelog"]` with every `include_*` false and a
non-empty `bill_candidates`, or it answers 400 before reading anything (so does a session api-v3 does not flag current). A row is replaced
only by a clean new answer; a decline, insufficient information, an unreadable or cut-off reply, a timeout or any error leaves the old
row (logged, `changelog_hops_kept_after_failure`), and a hop whose diff is over the paid-backend size (34,200 characters) is skipped
(`changelog_hops_skipped_for_size`), so the run makes no paid call. The run-end line `session_pipeline_run_end` carries the
regenerated / kept-after-failure / skipped-for-size counts. A regeneration is never resumed after a restart. Needs a ddp-sync restart
onto the SYNC-304 code before first use.

`/trigger/bill-artifact-generation` with `"background": true` (SYNC-162) answers **202** with a `run_id` at once and runs the
same pass afterwards (same overlap lock, same result); `GET /trigger/bill-artifact-generation/{run_id}` returns its record
(`queued` / `running` / `completed` / `partial` / `failed` / `lost`, the wrapper's `error`, and the run's counts; a list in the result is
kept as its length). **SYNC-196:** a policy_statement run that stopped early (or had failed bills) reads `partial` (`failed` if no started bill got through), with `bills_failed`, `bills_not_started`, `stopped_early` and `first_failure` in `result` and the stop reason as `error`. `updated_at` moves every minute while the run goes, so a run ddp-sync restarted under reads `lost` after
10 minutes. A refusal (`already_running`, `trigger_disabled`, `redis_unavailable`) is the record's `error`, not an HTTP
status. EC2's archive hook (`openstates_archive._trigger_legbot_session_via_mac_wireguard`) uses it: it checks the record
every minute for up to 6 hours, and a real failure (the Mac unreachable for 10 checks in a row, a failed or lost run, or no
end after 6 hours) logs `archiver_triggered_legbot_wireguard_trigger_failed` and sends one operator alert. Another run of the
same session, or the Mac's automated trigger switched off, is a warning, not an alert. Before SYNC-162 one request was held
open for the whole run and gave up at 3,600 s, so Massachusetts' 88-minute pass was logged as a failure every week.

`/trigger/bill-artifact-generation` (SYNC-9) is `run_legbot_pipeline`'s (`pipelines/session_pipeline_runner.py`)
first real production caller — it fills in whatever `BillArtifact` types are missing for every bill in one
jurisdiction/session. Takes a JSON body, not query params: `jurisdiction_iso2`, `session_code`, `artifact_types`
(list, e.g. `["bill_summary", "bill_pros_cons"]`), `include_org_research` (bool), `limit` (int),
`retry_failed` (bool, SYNC-42), `dry_run` (bool, default `false`) — no field has a default except `dry_run`,
matching `run_legbot_pipeline`'s own "no silent
defaults for cost-relevant params" discipline. `limit` has no upper ceiling (removed 2026-08-15 — the previous
hard cap of 25 assumed there was no concurrency protection for a shared CAMS/LegBot/MLX backend, but that
protection already exists one layer down (CAMS's own `_mlx_semaphore`, `ddp-agents/src/legbot/reasoning.py`,
shipped 2026-08-04, serializes every MLX call regardless of caller), and this pipeline dispatches sequentially
anyway; MLX inference also has no per-call cost, unlike a metered cloud API.

**Updated 2026-09-11 (SYNC-63): optional `bill_candidates` field targets a specific list of bills instead of
scanning the whole session.** Root cause of a real incident (2026-09-10/11): a 947-bill `bill_changelog` backfill
was run by calling `/trigger/legbot-analyze-bill` (the on-demand, single-bill endpoint, no concurrency awareness)
once per bill from an external script — the send-side pacing controlled nothing about how many dispatches were
actually in flight at once, and hundreds ended up genuinely concurrent, overloading CAMS. `bill_candidates`
(a list of `{gov_id, bill_openstates_id, live_url_fallback?}` objects) feeds this same `session_pipeline_
concurrency`-bounded, coverage-aware pipeline a caller-supplied list instead of a session scan — the same
mechanism, fed differently, not a new one. When supplied, `limit` does not select or truncate (every entry is
processed; `limit` is still required and validated, just unused for that purpose in this mode), and duplicate
`bill_openstates_id` entries are deduped (keeping the first occurrence) the same way the session-wide scan
already dedups its own candidates. **This is the intended way to run a large targeted backfill going forward** —
not an uncoordinated external script.

**Updated 2026-11-15 (SYNC-165): the session scan lists only real bill types.** It asks api-v3 for
`bill_types_only` (OPEN-519), the same rule the website's lists use; the list of labels lives only in api-v3's
`api/bill_types.py`. Massachusetts files reports, orders, communications and study requests under bill numbers,
none with bill text: measured on the Mac api-v3 on 2026-11-15, Massachusetts 194th drops from 11,932 candidates
to 8,781 (3,151 fewer), Louisiana 2026 by 2 (its two House study requests), every other live state by 0. A
caller-supplied `bill_candidates` list is not filtered.

**Updated 2026-08-28 (SYNC-42): `retry_failed` is required, and it reaches `failed` and nothing else.**
Once a `BillArtifact` was recorded `failed`, no later run ever retried it and there was no option to —
so a failure caused by a bug, an outage or a since-fixed prompt stayed failed permanently, and the only
recovery was deleting rows in the broker by hand. This was found the expensive way: a dry run meant to
verify a LegBot prompt fix reported `gen=0` on all five bills, because the four artifacts it existed to
re-test were precisely the ones marked `failed`.

`retry_failed` has **no default on either endpoint** — omitting it is a 422 — for the same reason every
other cost-relevant field here is required: a retry spends real inference and rewrites real rows. The one
place it does default is the automatic run after an archive (`trigger_scraper_session_pipeline`, called from
`openstates_archive.py`), to `False`, because an automatic run must keep doing exactly what it did yesterday
when a new option appears. Pair it with `dry_run=true` first; the preview
honours the flag by construction, since it reports whatever reaches `needs_dispatch`.

**`complete` is never dispatched at any value of this flag**, and the skip for it is deliberately kept a
*separate branch* from the failed one in `session_pipeline_runner.py` so that no later edit can widen retry
onto it by folding the two buckets together. `pending`/`processing` stay stuck, knowingly: `failed` is
terminal and unambiguous, while a `pending` row may be genuinely in flight, and telling "stuck" from "still
running" needs an age threshold and a way to observe in-flight dispatches — a different design.

**One invariant this depends on, which is not obvious.** A retry *replaces* the failed row rather than adding
one only while ddp-sync leaves `model_version`/`prompt_version`/`prompt_hash` unset — which it does at every
call site today. `ddp-broker-py` resolves which row a write lands on using those fields, and its
`unique_billartifact_generation` index includes them; because Postgres treats NULLs as distinct, that index
does not constrain these rows at all. What actually makes the NULL case work is `_existing_ai_row`'s explicit
both-NULL branch in the broker. Populate those fields and a retry stops matching the failed row and creates a
parallel one instead — leaving a `failed` and a `complete` row for the same version and type with nothing to
say which is current. **So these fields stay unset while `retry_failed` exists**, and two tests enforce it:
one pins the wire payload, the other scans `src/` for any call site that populates them and fails naming the
file and line.

**Updated 2026-08-28 (SYNC-44): `bill_changelog` now generates one changelog per version transition,
not just the last one.** `generate_and_store_bill_changelog` used to diff only `versions[-2]` against
`versions[-1]` — the bill's current version against its immediate predecessor — no matter how many
versions the bill actually has. For any bill that reached enrollment, that pair is almost always
*engrossed → enrolled*, the typesetting-only step, so the changelog it produced was accurate and
described nothing of substance. Confirmed against FL 2026E: all six multi-version bills that produced a
changelog described only whitespace/formatting, with zero genuinely new lines across all six, while the
`Filed → e1` pair those same bills never got diffed was one to two orders of magnitude larger.

Fixed by walking every version transition api-v3 has already archived a diff for
(`get_archived_version_transitions`, `services/local_openstates_client.py`), oldest-first, and writing
each one as its own `bill_changelog` attached to its own (newer) `BillVersion` — `ddp-broker-py` already
supports two changelogs coexisting on two different versions of the same bill (spiked live against the
dev broker, no schema change needed). Order is never re-derived on this side: api-v3 already returns
`versions` stage-classified and ordered (`openstates-core`'s `version_sort_key`, OPEN-92/OPEN-118), each
entry already carrying its own precomputed `diff_from_previous_version` — a transition this function
walks past without a diff attached (an unclassifiable version, or a predecessor whose text isn't
archived yet) is simply skipped, not guessed at. A bill's earliest version has nothing to diff against
and is not a failure — it writes no row at all, replacing the old blanket `failed`/
`no_archived_changelog_inputs` row (actively harmful once `retry_failed` shipped: it looked identical to
a real, retryable failure and got retried forever). A pathologically long version history is capped at
`_MAX_CHANGELOG_TRANSITIONS_PER_CALL` (10) LegBot dispatches per call, since each transition takes its
own uncached LegBot call inside a still-synchronous HTTP request.

**Updated 2026-08-29 (SYNC-44's AC2, once [BROKER-130](https://digitaldemocracyproject.atlassian.net/browse/BROKER-130) merged):**
`generate_and_store_bill_changelog` now takes an optional `gov_id` and, when given, reads coverage
across *every* version of the bill (`?versions=all` on the existing status endpoint) and skips any
transition whose target already has a `bill_changelog` of any status — a repeat call (e.g. because the
bill gained a new version) generates only what's missing rather than re-walking and re-dispatching
everything, which previously churned already-approved changelogs back through `ddp-broker-py`'s
BROKER-105 revision-review path on every re-run. `session_pipeline_runner.py`'s batch callers pass
`gov_id` through; the on-demand single-bill endpoint (`/trigger/legbot-analyze-bill`) doesn't carry
`gov_id` in its request body and keeps the pre-BROKER-130 behavior, since it's a one-shot user-triggered
dispatch rather than a recurring batch. Six real FL 2026E bills that already carry a wrong-pair
changelog on their current latest version are **not** retroactively corrected by this — the per-bill
coverage gate one level up (`session_pipeline_runner.py`'s own `get_bill_artifacts` call) still only
checks the current latest version, so it never re-opens for them at all; that gap is
[SYNC-45](https://digitaldemocracyproject.atlassian.net/browse/SYNC-45).

**Updated 2026-08-31 (SYNC-45): the gap above is now closed.** The per-bill coverage gate escalates
past the cheap single-version check specifically for `bill_changelog` — coverage now means *every
classified version after the oldest holds a changelog*, read via `get_bill_artifact_coverage_all_versions`
(BROKER-130's `?versions=all`). The escalation only fires when the single-version check already says
"covered", which is exactly where the miss hides — a bill whose latest version has no changelog at all
still takes the original dispatch branch, paying no extra broker read. The six FL 2026E bills above now
get dispatched for their missing `Filed`→`e1` transition instead of being permanently skipped; their
existing `e1`→`er` changelog is left alone (it's a real analysis of a real, if trivial, diff). A broker
predating BROKER-130 is treated as "cannot tell, so covered" rather than "not covered" — the safe
direction, since the alternative would re-dispatch every bill in a session on every run against an old
broker.

**Updated 2026-08-29 (SYNC-46):** the version-mismatch guard (`ArchivedVersionMismatchError`) used to
compare the caller's version against the *last transition's own target* — the newest version that
happens to have an archived diff — rather than the bill's true latest archived version. Those two are
not always the same: a version can be real and current while having no diff of its own (its
predecessor's text is byte-identical, or an extraction gap), in which case it never becomes any
transition's target at all. That mismatch cost a bill its **entire** changelog history rather than the
one un-analysable hop — observed live on a Utah 2026 dev run: SB 59 has 6 versions and 5 real archived
transitions, all with genuine diffs, and produced **zero** changelogs because "Enrolled" (real, current,
simply undiffed) didn't match the last transition's target ("Substitute #2"). Fixed by comparing against
`versions[-1]` — the same value `get_current_version_identity()` resolves as "current" for this exact
caller — instead. A genuinely stale caller (a requested version absent from the bill's archived list
entirely) still raises and still writes nothing, unchanged.

**Updated 2026-11-18 (SYNC-177): one failed transition no longer stops the bill's others.** A LegBot
timeout or failure (`LegBotDispatchError`) or a broker write rejection (`BrokerClientError`) on one
transition used to leave the walk at once, so every later transition went untried — NC SB1041's Edition 2
hit the 1,800 s inference timeout and Edition 3, Edition 4 and Ratified were never dispatched. Now the walk
logs `bill_changelog_transition_failed` and carries on. Nothing is written for the failed transition (as
before), so the next run's coverage checks offer it again. A later transition can still be written: its
compare_version is a non-latest version, and the up-front ledger backfill already wrote every one of those.
Reporting: if the caller's own version got its row, the call returns `status="failed"` (`failure_stage=
"dispatch_error"`) and the batch runner counts `bill_changelog` in `artifacts_failed`; if it did not, the
first error is raised after the walk, exactly as before. Any other exception still stops the walk. No
retry, timeout or setting changed.

**Updated 2026-11-17 (SYNC-158, supersedes the SYNC-110 and SYNC-164 rules below): the old side is read,
not inferred.** The archiver now stamps on every stored comparison the document it was taken against, and
api-v3 returns it (`diff_baseline_id`, with each version's `current_document_id`; PLAN-state-specific-handling
phase 1.2). A transition's old version is the one whose document that id names (`_baseline_version`,
`services/local_openstates_client.py`); when api-v3 returned no version with that document as its text, the
transition is skipped (`bill_changelog_transition_skipped_no_baseline_text`). This retires ddp-sync's copy of
the baseline rule (`_diff_baseline_index`), the media-type skip and SYNC-164's cross-media exception: with the
true baseline named, a media-type mismatch cannot occur. Before the switch (Mac replica, 2026-11-17): every
stored comparison in every state carries the id (0 without), and every Virginia and Massachusetts bill with a
comparison gave the same transitions under both rules (VA 6,194, MA 354), with each version's text always
its current document. The two entries below are kept as history.

**Updated 2026-10-13 (SYNC-110): a transition's *old* version is the one its diff was taken against, not
the entry before it in api-v3's array.** The walk used to pair each version with `versions[i - 1]`. But
openstates-core keeps some documents out of the diff lineage (a short procedural document, OPEN-224/246):
they get no diff and are never the baseline for the next version, so the entry before a version can be
one its diff was never computed against. The old text sent to LegBot, and the `compare_version` recorded
on the artifact, were then those of the wrong document. The old side is now the nearest earlier version
that carries a diff (`""` counts: identical text), or, with none, the first version with archived text
(`_diff_baseline_index`, `services/local_openstates_client.py`). api-v3 does not return the baseline, so
this is read off what it does return; nothing is classified or re-ordered here. Replaying the archiver
read-only over the stored documents (21,804 transitions, VA/FL/WA/MI/AL/AZ/US plus a Utah what-if) the
old rule was wrong for 131 of Virginia's 3,184 transitions and for about half of Utah's once its redline
and excerpt documents are excluded; this rule named the true baseline every time except one Michigan
transition. A pair whose two returned documents are known to be of different media types is skipped
(`bill_changelog_transition_skipped_media_type_mismatch`): the archiver diffs each media type against its
own earlier documents (OPEN-217) and api-v3 returns one document per version, so that baseline's text is
not available. Not fixed here: bills whose versions share a sort key (Utah's "Comparison to Sub #N" and
"Substitute #N" are one, 491 of 1,021 Utah bills), whose lineage order the archiver took from the
database's unspecified row order.

**Updated 2026-11-15 (SYNC-164): the one mixed-media pair core compares itself is kept.** For
Massachusetts, openstates-core compares the enacted chapter law (HTML) with the bill's PDF, because the
law has no HTML before it (OPEN-223, `_diff_baseline` in core's `text_extract.py`). The check above
skipped all of those. A mixed-media pair is now kept when the newer document has no earlier document that
could be of its own type (`_no_earlier_document_of_type`): core stores a diff for such a document only
through that cross-media rule, so the stored diff is core's own comparison with the PDF returned as the
old side. No list of states is kept here, so the rule follows the stored row: a cross-media diff in any
other state would be kept too, and core's strict rule never stores one. Measured on the Mac replica, 2026-11-15: 364 stored diffs have
that shape, all Massachusetts; 354 of those bills now yield a transition (10 have identical text).

**Updated 2026-08-26 (SYNC-37, paired with `ddp-agents`' AGENTS-74):** `_process_bill()` no longer
**blocks** on organisation research. It launches as an `asyncio` task after `version` is resolved and
`ensure_bill_exists()` has run — the latest point it can start, since both can still return early —
and is awaited at the very end.

**Why:** org research sat between a bill's artifact set and its concept statements, and it is a slow
network call. Traced live on the WA 2025-2026 run of 2026-08-27: eight artifacts five seconds apart,
every one a warm MLX cache hit, then **~45 seconds of dead MLX time** while the bill waited, then
`concept_statements` paying a full re-prefill because the idle worker had — correctly — been given to
another bill in the meantime. **Six of seven full-artifact bills paid 2–3 prefills instead of one.**
The MLX fleet was not at fault; the scheduling around it was.

**The task has an owner, deliberately.** A task that raises with nobody awaiting it becomes an
unhandled-exception warning and a silently lost result. `_process_bill()` is now a thin wrapper whose
`finally` consumes the task on every path — normal return, exception, and whole-run cancellation
(which has happened twice under memory pressure) — with `_process_bill_inner()` handing it up through
`org_holder` the moment it creates one. Two subtleties worth not re-deriving: the task is consumed
**unconditionally, not only while pending**, because a task that already finished *with an exception*
is `done()` and skipping it leaves that exception unretrieved; and an org-task failure logged from
inside `finally` **cannot displace** whatever exception is already on its way out, so a bill that
failed for its own reason still reports that reason.

The per-bill result dict is unchanged in shape and content — `_run_org_research()` returns the three
`org_research_*` fields and the caller merges them, rather than assigning them inline.

**Also removed: `timeout_seconds=240.0` on `find_bill_positions`.** The defect was never the duration.
When that cap fired the call returned *fewer organisations than exist*, and nothing downstream could
tell "found 3 organisations" from "found 3 before we cut it off" — a silently truncated research pass
looked exactly like a thorough one. Worth knowing how it got there: it was originally *raised* from a
then-120s default, after a real FL SJR 2F run finished at ~119s and tripped a spurious client-side
timeout. The default is now `settings.legbot_dispatch_timeout_seconds` (1200s), **so the override had
quietly inverted into a lower cap.** This is not unbounded — that setting still applies, and
`LEGBOT_STATE_TIMEOUT_S` (7200s) bounds the CAMS side. What is gone is an arbitrary inner cap, not the
backstops.

**Not yet measured.** Whether this actually reclaims the ~45s/bill, and whether prefills-per-bill
falls toward 1, needs a run with both this and AGENTS-74 deployed. Tracked as **AGENTS-75**; the
baseline to beat is AGENTS-71's 62.9% fleet idle.

**Updated 2026-08-17 (SYNC-21, paired with `ddp-broker-py`'s BROKER-80):** `_process_bill()` now calls a new
`ensure_bill_exists()` (`broker_client.py`) before dispatching any artifact/org-research work for a bill that
isn't already fully covered — gated on `not dry_run` and on a fresh `get_archived_bill_text()` check (a bill
with version metadata but no archived text yet, the common case for every jurisdiction but FL today, never
triggers this and never gets a stub created). Previously, `write_bill_artifact`/`write_bill_organization_position`
silently discarded real, costly LegBot output for any bill Voatz/Webflow hadn't already brought into
`ddp-broker-py` — this closes that gap by letting the pipeline create its own minimal, untracked `Bill` stub via
`ddp-broker-py`'s new `POST /api/bills/ensure/`, which Voatz's/Webflow's existing logic promotes later exactly
as it already does for any other pre-existing row. A failed `ensure` call shows up as its own `"ensure_failed: ..."`
result category, distinct from `artifacts_failed` (a systemic problem, e.g. the broker endpoint down, reads
differently from a handful of bills individually lacking archived text). Since all three `/trigger/*` routes in
this section reuse `_process_bill()` directly, this behavior applies to `/trigger/bill-artifact-generation`,
`/trigger/legbot-analyze-bill-full`, and (via `bill_artifact_generation.py`'s shared dispatch path)
`/trigger/legbot-analyze-bill` alike. **Requires BROKER-80 deployed to the target `ddp-broker-py` instance** —
until then, `ensure` fails gracefully as `ensure_failed` for every affected bill rather than crashing the run.

This route is still synchronous,
though, so a very large `limit` means a very long-held HTTP request — a client/proxy timeout consideration, not
a cost or concurrency one. Start with a small `artifact_types` subset, not all 8 at once.

`/trigger/legbot-analyze-bill` (SYNC-10) is the on-demand, single-bill counterpart to
`/trigger/bill-artifact-generation` above — ddp-next's interactive "explain this bill"/"pros and cons" UX,
reusing the exact same dispatch → ddp-broker-py write path (`bill_artifact_generation.py`) just for one bill
instead of a whole session batch. Body: `bill_openstates_id`, `jurisdiction`, `session_code`, `bill_source`,
`artifact_type` — no field has a default. Requires an `X-DDP-Environment: dev|prod` header, which `ddp-api`'s
`/trigger/*` proxy stamps onto the forwarded request based on which API key made the call (API-5) — never a
value trusted from the caller's own request body — so the right `ddp-broker-py` instance gets the result even
though this same `ddp-sync` process serves both the dev and prod `ddp-next` deployments. Returns `202` with
`{"status": "pending", ...}` immediately: it writes an initial `pending` `BillArtifact` row, dispatches to
LegBot in the background, and updates the *same* row once a real answer comes back (via `write_bill_artifact`'s
existing upsert-by-natural-key semantics) — `ddp-next` polls `ddp-broker-py` (via `ddp-api`'s existing
`/broker` proxy) for that row until `status` is no longer `pending`, rather than blocking on LegBot's own
response time or polling CAMS directly.

**Mac-Studio-only by construction:** CAMS/LegBot dispatch is a same-box call — `legbot_client.py` reads
LegBot's result off the local filesystem, with no network equivalent — so this endpoint only works correctly
when `ddp-sync` itself runs on the same host as CAMS. Host-guards on `CAMS_BASE_URL`/`CAMS_ARTIFACTS_DIR`
being configured (`503`, not a confusing stack trace) rather than assuming the caller reached the right
instance. **Known cross-repo gap:** `ddp-api`'s `/trigger/*` catch-all currently forwards to the EC2-co-located
`ddp-sync` instance by default, not Mac Studio — this endpoint needs a scoped routing override on the
`ddp-api` side to actually be reachable through the real proxy path in production (tracked separately, not
yet built).

`/trigger/legbot-analyze-bill-full` (SYNC-15) is the single-parameter "run everything for this bill"
counterpart to `/trigger/legbot-analyze-bill` above — one call for every requested `BillArtifact` type
(default: all of `ALL_ARTIFACT_TYPES`) plus optional org position research, instead of 8+ separate calls.
Reuses `session_pipeline_runner.py`'s `_process_bill()` directly (the same per-bill unit
`run_legbot_pipeline`'s batch loop already calls) via a new `run_single_bill_full()` wrapper that skips the
jurisdiction/session candidate-listing step entirely, since the caller already knows exactly which bill they
want. Body: `bill_openstates_id`, `jurisdiction`, `session_code`, `gov_id` (required — the coverage check is
keyed by `(jurisdiction, session, gov_id)`, not `bill_openstates_id` alone), `bill_source`, `artifact_types`
(optional list — omit or pass `null` for all 8), `include_org_research` (no default, same "every cost-relevant
param is a conscious choice" discipline as everything else in this file), `retry_failed` (no default either —
see the SYNC-42 note above; this endpoint carries the identical field and semantics), `dry_run` (default
`false`).

**Synchronous, unlike `/trigger/legbot-analyze-bill`'s async/202 shape** — returns the full per-bill result
payload directly. That endpoint's dispatch-and-poll design exists specifically because it's ddp-next's
public-facing interactive UX with a real user waiting; this one is operator/backfill-facing (at most 10 real
dispatches — 9 artifact types + org research — for one bill), which fits the same synchronous convention
`/trigger/bill-artifact-generation` already established for potentially many more dispatches than that.
Reuses `_process_bill`'s existing coverage-check skip logic unchanged — already-present artifacts are still
skipped, this is not a force-regenerate mode. Same `X-DDP-Environment: dev|prod` header requirement and
Mac-Studio-only construction as `/trigger/legbot-analyze-bill` above.

**A bill id with `ocd-bill/` in front, and a bill whose version cannot be read (SYNC-288).** `bill_openstates_id` is the bare uuid;
a leading `ocd-bill/` (api-v3's own form of the id) is **removed** by the route (one info line, `bill_openstates_id_prefix_stripped`),
because every api-v3 lookup adds that prefix itself (the session walk strips it the same way). A bill whose current version cannot
be read from api-v3 (a 404, an unreachable api-v3, no versions) used to answer `completed` with every requested type in
`artifacts_failed` and `error: null`. Now, for a real run **and a dry run** alike (the preview does the same read-only api-v3 lookup,
no model, no dispatch): `error` is `no_version_identity: <why>` (for example `no_version_identity: api-v3 status 404`), the
requested types are in the new `artifacts_unresolved` list (`artifacts_failed` keeps only real dispatch failures), and org research
reads `org_research_skipped_reason: "no_current_version_resolved"` (a dry run no longer says "dispatched"). A background run's record
(`GET /trigger/legbot-analyze-bill-full/{run_id}`) stays `completed` and carries the same text in its `error`. The status code is
still 200; the field shapes are additive. **The session walk is unchanged**: it never asks for this reading, so its counts and
`artifacts_failed` read as before.

**Organization research alone, and staff redo (SYNC-140; the LegBot side is ddp-agents AGENTS-201,
`docs/reference/legbot-redo-contract.md`).** Three additions to `/trigger/legbot-analyze-bill-full`, all for the broker's
staff-tools screens (BROKER-388, 390, 391); a call that sends none of them behaves exactly as before.
* **Research alone:** `artifact_types: []` with `include_org_research: true` runs organization research for the bill and
  dispatches **no** result type. An empty list with research off is still refused (400). The `already_researched` skip is
  unchanged: it is per bill (any earlier completed research), not per bill version, so research alone on a bill that has
  been researched before answers `org_research_skipped_reason: "already_researched"` and does nothing, **unless the
  request sends `force_org_research: true` (SYNC-204)**: a staff request to research one bill again (new organizations
  have taken a position, or the bill changed). It needs `include_org_research: true` (else 400), skips the skip and the
  broker's status read, and the result has `org_research_forced: true`. It costs money each time; the broker stores
  findings as an upsert, so a repeat adds and updates rather than duplicates. A session run never sends it, so a big
  batch still skips bills an earlier batch researched. The batch pipeline (`run_legbot_pipeline`) still refuses an empty
  list. A single-bill run also shows in `ddp-sync status` while it works, and a restart is reported as not safe (SYNC-203).
* **The version research used:** the result has `org_research_version_date` and `org_research_version_note` (the version
  ddp-sync resolved and gave to the research; LegBot never sees a version), `null` when nothing was researched. They are in
  the response and in the `single_bill_full_run_end` log line.
* **`request_id` and `redo`:** `request_id` (1 to 120 of `A-Za-z0-9:._-`, made by the **caller**, never per attempt here) goes
  to LegBot unchanged, so a retry with the same id is **one** LegBot run (LegBot answers 200, not 201, with the task it already
  made; ddp-sync reads that task's answer). `redo` is `{reason, note}` (`reason` one of `bill_information_wrong_or_missing`,
  `result_does_not_match_bill`, `other`; `note` at most 500 characters) and needs a `request_id`. Bad shapes are a 422. An id
  belongs to **one** LegBot task (LegBot keeps ids per bot), so both need **exactly one** artifact type and not `bill_changelog`
  (one task per version change): anything else is a 400. A result is regenerated only when its stored row is rejected or
  missing (SYNC-115): a present result is skipped, so the broker records the rejection before it asks for the redo.
  **Failure handling:** a LegBot 409 (id claimed, task not stored yet) is an error to retry or to replace with a new id; a
  result LegBot wrote for a different `request_id`, or with none (a CAMS that predates AGENTS-201), is **ignored** and the
  type is reported failed; after a failure or a cancel the id stays claimed in LegBot, so the next request needs a **new** id.
  **One id, one request:** LegBot's contract is that an id means "this request", not "this content", and its result records the id, not
  the bill: reusing an id for a different bill or result type returns LegBot's old task, and ddp-sync cannot tell. The caller makes one id
  per request (BROKER-388 uses its own request row's id). A retry after the result was written is skipped by the coverage check (no
  second dispatch or write); after a failed write it reuses LegBot's task (200) and writes once.

`/trigger/legislator-bio-sync` accepts query params:
- `dry_run` (bool) — preview the diff without writing
- `auto_create` (bool) — create drafts for upstream-only members
- `jurisdiction` (str) — `us` for federal or 2-letter state code
- `target` (`all` / `webflow` / `pinecone`)
- `limit` (int) — cap items processed (0 = unlimited)
- `historical_since` (YYYY-MM-DD)
- `audit_only` (`A` = federal join-key coverage / `B` = bulk-import readiness — no missing or duplicate openstatesid / `C` = pre-existing state CMS records lacking openstatesid)
- `strict_schema` (bool) — Phase-3 fail-fast on schema-cache silent drops; flip True for the first run after adding a new write target
- `upload_photos` (bool) — Phase-3 photo upload to Webflow's asset library (populates `legislator-image`); requires `webflow_assets_read_write_key` with `assets:read assets:write` scopes
- `upload_photos_dry_run` (bool) — Phase-3 connectivity smoke; fetches + size-validates source images but skips Webflow asset creation

Returns 503 + `Retry-After: 60` while the unitedstates dataset is still being parsed at app startup (~55s; pre-warm fires at startup).

After non-dry-run completion (including aborted runs) the bio sync POSTs a summary to the Zapier webhook configured via the `ZAPIER_WEBHOOK_URL` env var (same setting used by the Voatz→Brevo sync). Both alerts share the webhook and route via the top-level `alert_type` field — `user_sync_complete` for Voatz→Brevo, `legislator_bio_sync_complete` for bio-sync. Bio-sync payload includes `on_failure` and `on_large_changes` boolean flags + pre-formatted `failure_warning` and `large_changes_warning` strings (empty when not applicable, populated text otherwise — Zapier doesn't support Mustache conditionals, so flatten at the source). Phase-4 photo coverage metrics: `photo_uploads_attempted`, `photo_uploads_succeeded`, `photo_uploads_failed`, `photo_coverage_ratio` (rounded to 3dp; null when no attempts). Set `ZAPIER_WEBHOOK_URL=` (empty) to disable alerts without removing the variable.

The bio sync uses a multi-reference `seat` field on Legislators CMS records to determine federal vs state classification (refs into a Seats CMS with 4 items: `us-house`, `us-senate`, `state-house`, `state-senate`). The two federal seat ref-IDs are hardcoded in `pipelines/legislator_bio.py::_FEDERAL_SEAT_REF_IDS`. If the Seats CMS items are ever recreated, that constant needs a one-line update.

Phase 1 + 2.5 + 3 + 4 (V1) shipped 2026-04-30 → 2026-05-01 against the FL congressional delegation (32) + 192 FL state legs. End-state population (read-only Webflow probe): federal `bioguide-id` / `wikidata-id` / `ballotpedia-slug` / `govtrack-id` / `birth-year` / `gender` / `term-start` / `term-end` / `phone-capitol` / `office-address-capitol` / `contact-form-url` / `official-website` / `photo-source-url` / `open-states-url` all 100%; state `gender` / `open-states-url` 100%, `office-email` 99%, `official-website` 98%, `photo-source-url` 98%, `legislator-image` 96.4%, `birth-year` 71%, capitol contact ~80%. Audit B is wired (`audit_only=B` returns missing-openstatesid records and openstatesid duplicates). Phase-3 photo upload pipeline uploads source images to Webflow's asset library (federal records have a congress.gov fallback when the unitedstates/images dataset 404s). Phase 4 V1 hardened the scheduler-enable path (config wiring for `upload_photos` / `strict_schema`, startup-time scope validation, photo coverage metrics). **The bio sync is enabled in the weekly cron as of 2026-05-01** (`legislator_bio_sync.enabled: true` + `upload_photos: true` in `sync_schedule.yaml`). Phase 4.5/5 backlog: `--undo-last-run` mass-revert; post-upload HEAD probe; Redis cross-run photo dedup; bulk-data state term-history; alternate state social-handles upstream.

**⚠ Schema-change checklist for the Legislators CMS:** when adding a new field to the Webflow Legislators collection, **publish the Webflow site** before running the bio sync. The schema endpoint reflects new fields immediately, but the items endpoint silently ignores writes to unpublished fields (PATCHes return 200 but the value doesn't persist). Verify with `scripts/probe_webflow_legislators.py` after the first sync run.

Available Webflow jobs: `fill-session-code`, `fill-map-url`, `bill-org-sync`, `org-about-parse`, `check-org-missing`, `find-duplicates`

The Webflow organization merge (`merge-duplicate-orgs`, which deleted duplicate organizations in Webflow) was removed in SYNC-113: organization de-duplication belongs to ddp-broker-py (BROKER-189: dry run, tombstone, undo), and nothing in ddp-sync deletes an organization in Webflow.

### API Health Check

Runs nightly at 09:00 UTC via APScheduler. Dynamically generates one check per configured Voatz org (each org is scoped to a jurisdiction) and POSTs to `/get_events` on `api.digitaldemocracyproject.org` with Voatz auth tokens. Asserts HTTP 200, non-empty body, valid JSON, and at least one item in the results list.

**Manual run:**
```bash
.venv/bin/python scripts/check_api_health.py           # run + alert on failure
.venv/bin/python scripts/check_api_health.py --dry-run # run without alerting
```

**Zapier payload** (`alert_type: api_health_check_failed`, fires only on failures):

| Field | Description |
|---|---|
| `on_failure` | Always `true` when the webhook fires |
| `failure_count` / `total_checks` | e.g. `2` / `9` |
| `slack_message` | Pre-formatted mrkdwn string — use as `{{slack_message}}` in Zapier's Slack action |
| `failures_text` | Same content as bullet list, without the header line |
| `failures` | Array of `{name, description, error, status_code, body_preview, duration_ms}` |
| `checked_at` | ISO 8601 timestamp |

Add checks for non-Voatz endpoints in `FALLBACK_CHECKS` in `src/ddp_sync/pipelines/api_health_check.py`.

### Health / Schedule

| Method | Path | Description |
|--------|------|-------------|
| GET | `/health` | Health check (scheduler, Redis, Pinecone, flow status) |
| GET | `/schedule` | Scheduled jobs, next run times, and the effective scrape cadence per jurisdiction |

### Scrape cadence: where it actually lives (OPEN-140, 2026-08-25)

A jurisdiction's scrape cadence is **not** simply what `sync_schedule.yaml` says. Redis is the
runtime source of truth and the YAML `floor` (`openstates_scrape.timing.<state>.floor`, else `defaults.floor`; it was
`sync_day` before SYNC-152) is a **floor**: automation may make a jurisdiction
run more often than the file says, never less, and nothing ever writes back to the file.

That means the live cadence is not visible in a git diff, which is why `GET /schedule` reports
`openstates_cadence`. **Read that, not the YAML, to answer "is Florida nightly right now?"**

Two structural facts to know before changing anything here:

- **Startup never reads Redis.** `start()` registers every job from the YAML floors; overrides
  arrive from the cadence-review job, which also runs a few minutes after boot so a restart does
  not leave a jurisdiction on its floor until the next daily review. This is deliberate — boot
  cannot depend on Redis being up, so a Redis outage can only mean "the committed cadence stays in
  force", never "this jurisdiction is unscheduled".
- **Escalating a state is a trigger edit on its own job** (SYNC-152). Every scraped state has one
  job, `openstates_scrape_<state>`, whatever its tempo; escalation re-registers it by id without a
  weekday. The review covers every scraped state and reads `ddp:flow_history:openstates_scrape:<state>`,
  which every pipeline writes (FL's review used to read a key nothing wrote; WA, USA and PA were never
  reviewed). While a state has no record there yet, it reads the retired
  `openstates_secondary_scrapes:<state>` history, which expires by itself within 30 days.

Escalation is automatic; **demotion is only ever advice.** "No new bills" is exactly what a broken
scraper looks like — Arizona imported zero new bills across ten consecutive runs because it was
wedged, so a demote-on-quiet rule would have demoted Arizona *because* it was broken and then
checked the broken thing less often. Acting on a demotion suggestion is a human edit to the state's `floor`.

MI is never escalated (OPEN-53: more traffic against a WAF worsens a block). That is enforced both
in the decision function and again in the registration path, so neither a future caller nor a
hand-written Redis value can get it onto a nightly job.

`dynamic_cadence.enabled` ships **false** — with it off, no review job is registered at all and
cadence is exactly the YAML floors. Enablement steps and rollback are documented in
`config/sync_schedule.yaml` beside the flag.

### When a Fargate load gets stopped (SYNC-238)

A load that runs as its own Fargate task (`scrape.load_on_fargate`) follows the same silence rule as a cloud scrape: it is stopped only
after `stall_seconds` (45 min) with no new line in its task log, never because `load_timeout_seconds` ran out while it logs. That limit
(or a state's `scrape.load_timeout_s`) is only the age of one "still running" alert. The load importer must keep logging while it
works (a periodic line), or a healthy long load would count as silent. A local load is unchanged: killed at the limit.

### When a scrape gets killed (OPEN-155, 2026-08-25)

A scrape is ended because it **stopped making progress**, not because a clock ran out. A watchdog
inside `_run_with_group_kill` polls the jurisdiction's own scraped-data directory and kills the
whole process group after `SCRAPE_STALL_SECONDS` (default 45 min) with no new bill file. That
directory is the actual work product, so the signal needs no cooperation from the scraper.

Wall-clock ceilings got both failure cases wrong. They killed healthy-but-slow runs — MA's full
walk measured 5.7h and then 8.21h on consecutive attempts, a spread caused entirely by
malegislature.gov's own response time — and they tolerated a genuinely wedged run right up until
the ceiling expired, which for FL is sixteen hours of nothing happening.

The per-state ceiling (the manifest's `scrape.timeout_s` since SYNC-157, formerly `SCRAPE_TIMEOUT_S`) still exists, but it is now a **far backstop** for the one case a stall
detector cannot see: a run making steady, genuine progress that will simply never finish. Being
generous with those numbers is safe precisely because a wedged run no longer waits for them.

Why a timeout kill is worth understanding before tuning any of this: it kills `run-scrape.sh` from
outside its own process, so the script's cleanup, marker writes and failure alerting never run —
and openstates-core has already wiped the jurisdiction's data directory at scrape start.
Overshooting costs nothing; undershooting discards a whole run's collection, quietly.

A stall reports `error: "stalled"` and alerts, but deliberately reuses the **`timeout`**
`failure_reason`: OPEN-22's sustained-pattern escalation counts categories, and to that logic a
stall and a ceiling hit are the same thing — "this jurisdiction keeps not finishing" — so a new
category would make one repeatedly-stalling jurisdiction look like two smaller unrelated problems.

**`SCRAPE_STALL_SECONDS=0` disables stall detection** and falls back to the ceilings alone, i.e.
the pre-OPEN-155 behaviour. That is the escape hatch if it ever starts killing healthy runs — env
var and a restart, no deploy.

## Deployment

ddp-sync runs on **three hosts**, no leader election — each runs its own scheduler
(`app.py`: "single worker, no leader election"), so their job sets overlap harmlessly. See
`CLAUDE.md`'s "ddp-sync runs as three independent instances" section for the full picture —
settings never carry across any of these.

| Host | Manager | Role |
|------|---------|------|
| **EC2 civic** (votebot/ddp-api) | systemd (`ddp-sync.service`) | Webflow CMS, Pinecone, Brevo, legislator-bio. **Runs `feat/rds-openstates-routing-standalone`, not `main`** — see the warning below. Planned for retirement ~Dec 2026 (Webflow removal); its Pinecone-ingestion job is planned to eventually move to the EC2-broker instance's own pipeline instead. |
| **EC2-broker** (OPEN-193) | Docker Compose (`infrastructure/docker-compose.prod.yml`) | Co-located with production `ddp-broker-py`/api-v3/RDS/Fargate. Fargate-based scraping + RDS loading for its configured jurisdiction list; every scheduled job here is deliberately disabled (manual/webhook-triggered only) — see that compose file's own comments. |
| **Mac Studio** | **system LaunchDaemon** (`com.ddp.ddp-sync`) | Runs the OpenStates **scrapes** — must be local (subprocesses `run-scrape.sh` against the local Postgres). Only instance with CAMS/LegBot/MLX access. |

A change to this repo's `main` should be deployed to the **Mac Studio and EC2-broker**
targets. **Do not deploy `main` to the EC2 civic (votebot/ddp-api) host** — see below.

### EC2 civic (systemd)

> **⚠️ This host runs `feat/rds-openstates-routing-standalone`, not `main`.** It needed
> OpenStates-replica routing (SYNC-6/SYNC-8's capability) without `main`'s newer
> `ddp-broker-py` Flow 2 dependency or per-host job-disable flags/LegBot/Fargate machinery
> it will never use — and it's slated for retirement (~Dec 2026, Webflow removal) rather
> than reconciled with `main`. **Never run `git pull origin main` on this host** — deploy
> updates with `git pull origin feat/rds-openstates-routing-standalone` instead. Full
> history and reasoning: the `notes/ops-handoff` branch, notes dated 2026-09-15/16.

```bash
cd /home/ubuntu/ddp-sync
git pull origin feat/rds-openstates-routing-standalone
source .venv/bin/activate
pip install .
sudo systemctl restart ddp-sync
```

### Mac Studio (system LaunchDaemon)

The Mac is administered SSH-only with no reliable Aqua session, so ddp-sync there is a
**system LaunchDaemon** (`/Library/LaunchDaemons/com.ddp.ddp-sync.plist`, source in
`infrastructure/com.ddp.ddp-sync.plist`) — **not** a GUI LaunchAgent, which can't be
reloaded over SSH. Deploy from an admin account:

```bash
cd /Users/agentsmith/Developer/repos/ddp-sync && git pull origin main
ddp-sync status                                       # SYNC-178: anything a restart would interrupt? (below)
sudo launchctl kickstart -k system/com.ddp.ddp-sync   # restart to pick up changes
curl -s http://localhost:8001/ddp-sync/v1/schedule    # verify the six OpenStates jobs
```

**Restarting ddp-sync safely (SYNC-277): `scripts/ddp-sync-safe-restart`.** The hand-typed recipe (pause, pull, kickstart, resume) has no
checks. The script does the six steps and refuses what a hand-typed restart does not: 1) `status`: refuses while a cloud load/scrape
(Fargate job), a sync task, a single-bill or redo run is in flight, while anything could not be read, and for any LegBot session run
that has been resumed `limit - 1` times or more (each run's count is printed; **a run at the limit is marked `lost` by the next
restart**, so `--yes`, Ramon only, is needed; a run already AT the limit is refused even with `--yes`; and with resuming turned off (`LEGBOT_SESSION_RESUME_MAX=0`) it refuses while any run is in flight, because a restart then marks every run lost, `--yes` only); it also refuses when LegBot is already paused by someone else (an api-v3 or broker
rebuild: it resumes only a pause it made); 2) `pause`, then polls `status` until **paused** (up to 10 min; at the timeout it restarts
NOTHING and takes its pause off again); 3) `git pull --ff-only origin main` as the `agentsmith` user in the ddp-sync checkout only,
on `main`, origin = this repo, with no change to a TRACKED file (modified, staged, deleted: refused), and HEAD must equal origin/main afterwards (local commits ahead are never restarted onto). **Untracked files do not refuse** (an untracked file cannot stop a fast-forward pull): the script prints their names (never contents; at most 20, then "and N more") and leaves them alone. It first runs `git fetch origin main` as `agentsmith` (moves origin/main only, changes no working file) and refuses only when an untracked path is in the way of a file the pull would ADD (the same name, or a folder or file prefix of it; a rename onto that path counts as an add; names are read NUL-separated, so spaces, quotes and accents compare exactly), naming the paths. A failed fetch refuses before anything is paused. **Note for Ramon:** the checkout holds backup copies of `.env` (`.env.bak-*`, `.env.save`), untracked and not covered by `.gitignore`. They are SECRET copies inside the repo directory and belong outside the checkout (your call; the script does not touch them and this PR does not edit `.gitignore`);
4) `launchctl kickstart -k system/com.ddp.ddp-sync`, that service only (never pkill/killall/limactl/colima/cams); 5) waits for the
service, then `resume`; 6) checks every run that was running: each must read queued/running/completed/partial, any `lost`
(with its reason) fails the script, exit non-zero. `--dry-run` runs the same checks (including the fetch) and changes nothing else. Each step is logged with a UTC time to
the screen and `/var/log/ddp-sync-safe-restart.log`; a lock stops two copies. **What a restart does to LegBot runs:** pause holds new
bills only; start-up (SYNC-211) starts each `queued`/`running` run again from its saved request (the bills in flight are redone) and
adds one to its `resume_count`; at `LEGBOT_SESSION_RESUME_MAX` (2) the run is marked `lost`. **SYNC-276 (merged; see the next section):** a restart while ddp-sync is paused does not count against a run's resume limit, and the restart this script makes always happens while paused; a run already at its limit is also resumed in a paused restart. The script's limit-1 and at-limit refusals are therefore now over-cautious but safe, and can be relaxed in a later change (the limit-0 refusal stays: with resuming off every run is lost, paused or not).

*Installing it (once; nothing in this repo does it).* Two macOS accounts: `ramonperez` is Ramon, the admin account with sudo; `agentsmith` is the agent account every session runs as, and the account the ddp-sync launchd job, the checkout and its `.env` belong to. The sudoers rule is `ramonperez` granting `agentsmith` ONE narrow root command. `ramonperez` needs sudo for the install, for `--yes`, and to remove the grant. Step 1 fetches the two files from the public repo at one pinned commit into a new empty folder and checks them against these SHA-256 sums (commit 059aca10 holds the final script and sudoers file; a commit cannot name itself, so the pin is that commit, and later commits on the branch change docs only. Check these sums, not older ones: any earlier sums, such as ones starting 5a509c38 or a201b08d, are for a script that is no longer current). Absolute paths only: `~` is a different folder for each account.

```text
28a6658ea89795f59fa81abc7cd5b93ce84e096f0a3c940007a9c027b4885d6d  ddp-sync-safe-restart
4a1f681a14051285bb65800b5002817762649761efc06c2d48b91c0db0fc92de  ddp-sync-safe-restart.sudoers
```

```bash
# 1. fetch and check (any account; the folder must not exist yet)
D=/Users/Shared/ddp-sync-277-pinned && mkdir "$D" && cd "$D" && B=https://raw.githubusercontent.com/Digital-Democracy-Project/ddp-sync/059aca1095eea173ef00c54b0bee8cc89eba09f8 && \
  curl -fsSLO "$B/scripts/ddp-sync-safe-restart" && curl -fsSL -o ddp-sync-safe-restart.sudoers "$B/infrastructure/ddp-sync-safe-restart.sudoers" && \
  printf '%s\n' '28a6658ea89795f59fa81abc7cd5b93ce84e096f0a3c940007a9c027b4885d6d  ddp-sync-safe-restart' \
  '4a1f681a14051285bb65800b5002817762649761efc06c2d48b91c0db0fc92de  ddp-sync-safe-restart.sudoers' > SHA256SUMS && shasum -a 256 -c SHA256SUMS
# 2. install, as ramonperez, from that folder (only if step 1 printed OK twice)
cd /Users/Shared/ddp-sync-277-pinned
sudo install -d -m 0755 -o root -g wheel /usr/local/libexec /usr/local/etc/ddp-sync-safe-restart
sudo install -m 0755 -o root -g wheel /Users/Shared/ddp-sync-277-pinned/ddp-sync-safe-restart /usr/local/libexec/ddp-sync-safe-restart   # re-run after each script change
sudo install -m 0600 -o root -g wheel /dev/null /usr/local/etc/ddp-sync-safe-restart/api-key
# 3. put the service's key into the root-only file WITHOUT printing it. It is the DDP_SYNC_API_KEY line of the checkout's .env
#    (ddp-sync's setting `api_key`; .env is mode 644, so ramonperez can read it). tee keeps the file 0600 root:wheel; nothing is shown.
grep -m1 '^DDP_SYNC_API_KEY=' /Users/agentsmith/Developer/repos/ddp-sync/.env | sed 's/^DDP_SYNC_API_KEY=//' | tr -d '\r"' | sudo tee /usr/local/etc/ddp-sync-safe-restart/api-key > /dev/null
#    check: prints only mode, owner and size (about 30 to 70 bytes; 0 means the line was not found), never the content
sudo stat -f '%Sp %Su:%Sg %z bytes' /usr/local/etc/ddp-sync-safe-restart/api-key
# 4. stage the sudoers file under a DOTTED name (sudo ignores names with a dot), check it, and only then give it its live name
sudo install -m 0440 -o root -g wheel /Users/Shared/ddp-sync-277-pinned/ddp-sync-safe-restart.sudoers /etc/sudoers.d/ddp-sync-safe-restart.staged
sudo visudo -cf /etc/sudoers.d/ddp-sync-safe-restart.staged && sudo mv /etc/sudoers.d/ddp-sync-safe-restart.staged /etc/sudoers.d/ddp-sync-safe-restart
# 5. verify the INSTALLED copies against the sums above (the sudoers file is root-only, so sudo)
shasum -a 256 /usr/local/libexec/ddp-sync-safe-restart
sudo shasum -a 256 /etc/sudoers.d/ddp-sync-safe-restart
sudo ls -l /etc/sudoers.d/ddp-sync-safe-restart       # expect -r--r----- root wheel
# 6. what agentsmith may now run as root (the new grant beside the existing narrow ones)
sudo -l -U agentsmith
```

**Before the first deploy (order).** The installed script needs the new `resume_count` / `session_resume_max` fields in `ddp-sync status`, which only this code serves: 1) merge this PR; 2) one normal pull + restart of ddp-sync by hand onto that code (pause first, as today); 3) only then install the script. If the script runs while ddp-sync is still on the old code and any LegBot session run is queued or running, it refuses before touching anything: `REFUSED: run <id> (<state> <session>): its resume count or the limit is not reported by the running ddp-sync (an older version)`, exit code 1, nothing paused, pulled or restarted (a test pins this, `--dry-run` included). With no run queued or running there is nothing for it to protect, so it does not refuse on that ground.

A session (as `agentsmith`) then runs `sudo -n /usr/local/libexec/ddp-sync-safe-restart` or the same with `--dry-run`: the rule names `agentsmith` ONLY and lists exactly those two argument lists, so `--yes` and any other argument are refused by sudo. `ramonperez` is not named in the rule: he runs `sudo /usr/local/libexec/ddp-sync-safe-restart --yes` with his own sudo, and can remove the grant by deleting `/etc/sudoers.d/ddp-sync-safe-restart`. The script reads the key as root from a root-only file and sends it in an HTTP header (never printed, never on a command line); the HTTP client follows no redirect and uses no proxy, so the key goes only to `http://localhost:8001`.

**`ddp-sync restart`: the safe restart with NO sudo (SYNC-286).** Run as `agentsmith`, like `ddp-sync pause`, `resume` and `status`: `ddp-sync restart --dry-run` (the checks only) and `ddp-sync restart` (the restart). **What runs where:** the command only calls the running service (`POST /ddp-sync/v1/restart`, then `GET /ddp-sync/v1/restart` to follow it, the same API key as `pause`); the SERVICE does the work itself, as `agentsmith`, because it already owns its checkout and its pause: the same checks as the sudo script (they are loaded from `scripts/ddp-sync-safe-restart` in the checkout, not copied, so the two cannot drift), then pause, wait until paused (up to 10 min), check again, `git pull --ff-only origin main`, then the process stops itself (SIGTERM, as `launchctl kickstart -k` does) and launchd's `KeepAlive` starts the new code. The new process takes the pause off (only a pause THIS restart made, and only when its Redis record says a restart was requested) and checks that every run that was running is running, queued or finished; a run turned `lost`, `failed` or `cancelled` fails the command (exit 1) and posts one operator alert. The command waits through the stop and start (up to 20 minutes) and exits 0 only when the record says `done`. **`--yes` (Ramon, 2026-12-21: "Yes: sessions may use --yes"), off by default:** `ddp-sync restart --yes` (and `--dry-run --yes`; the route's `yes` field) means EXACTLY what `--yes` means in the script (`check_restartable`, `scripts/ddp-sync-safe-restart` lines 138-142 and 151-153; the check is the script's own, not a copy). It accepts a restart that marks a run `lost` when that run is **one resume short** of its limit (`resume_count == limit - 1`), and when resuming is turned off (`LEGBOT_SESSION_RESUME_MAX=0`) with runs in flight (every running run is lost). It does **not** accept a run already AT its limit (lines 148-150: "refused even with --yes; end or re-send it first"), a run whose count or the limit is not reported (lines 146-147), or any other refusal (a cloud load, other work, a sync task, an unreadable status, someone else's pause, any git check). Without `--yes` a restart that would mark a run lost is refused with nothing changed. **The answer says so loudly:** the command prints `!!! MARKED LOST by this restart (re-send them afterwards): <run id> (<state> <session>, resumed N of LIMIT); ...` before it starts (a dry run with `--yes` prints the same and pauses nothing), and `will_be_lost` / `warning` in the route's answer carry the run ids, jurisdiction/session and counts. After the restart those runs are reported as `MARKED LOST AS ANNOUNCED, re-send NOW: <ids>` (exit 0: the restart did what was announced; the caller re-sends them); a run counts as lost-as-announced only when it was announced AND its error is the restart's own (`RESTART_STOPPED_ERROR`, written only by the start-up scan); a run that turned `lost`, `failed` or `cancelled` and was NOT announced, or was announced but lost for another reason, is still a PROBLEM (exit 1, one operator alert). The sudo script and Ramon's real-user + terminal check are unchanged and still work for him. **Two restarts cannot overlap:** one Redis lock (`ddp:safe_restart:lock`, 25 min TTL, SET NX) and one record (`ddp:safe_restart`, 1 h); a second request is `busy` (HTTP 409), and the sudo script refuses while a pause it did not make is on (this path's pause is one). **A crash or stop between the pause and the exit** does not leave the pause on: the next start-up sees the record in a state other than `exiting`, takes this restart's pause off, says INTERRUPTED, and still checks the runs; and `ddp-sync status` shows the last restart's state and message (so a `stopped` or `problem` restart is never silent) next to the pause (who, since when). A pause left on because Redis was down at start-up is not provably this restart's: it stays and shows in `status`, with the existing long-pause alert. **No install step:** the plist is unchanged (`UserName` agentsmith, `KeepAlive`, `RunAtLoad`), no sudoers or key file is involved, nothing needs root or `ramonperez`. The new code is live only after the service runs it, so the FIRST restart onto this code is the old way (the sudo script, or `ddp-sync pause`, pull, `sudo launchctl kickstart -k system/com.ddp.ddp-sync`, `ddp-sync resume`); from then on `ddp-sync restart` needs no sudo. Not verified on the real service (no restart was run for this change): in particular that the daemon's own git (the plist's environment, no GUI keychain) can fetch from origin the way the script's `sudo -u agentsmith env -i` run does; if it cannot, the restart stops at the fetch check with nothing changed.

**The sudo script from the command (SYNC-277, now only a fallback).** `ddp-sync restart` no longer runs it. Ramon can still type `sudo /usr/local/libexec/ddp-sync-safe-restart --yes` himself; a session may still run `sudo -n /usr/local/libexec/ddp-sync-safe-restart` and `--dry-run` where the sudoers rule above is installed.

**What this does and does not protect.**
(a) It is a trust decision: any session can restart ddp-sync, guarded only by the script's checks. This is one more narrow grant beside the narrow grants `/etc/sudoers.d` already holds for the agent account (other files there, contents not read here); this PR does not claim `agentsmith` has no other sudo, and a session cannot check (`sudo` is blocked in its sandbox). Ramon checks with `sudo -l -U agentsmith` (step 3 above).
(b) **The key.** ddp-sync's own process runs as `agentsmith` and reads its API key from the checkout's `.env` (on this Mac the Secrets Manager read is denied to the Mac's AWS identity; the start-up log says so). So the key must stay somewhere `agentsmith` can read, and **any key the service can read, a session running as the same `agentsmith` account can read too.** The root-only key file therefore adds NO real protection against sessions, however it is installed, and removing the key from `.env` would break the service. Its only benefit is that the script works without a session having to read the key. The guarantee "no session sees the key" is not technical on this Mac. What WOULD make it technical (out of scope here, a decision for Ramon): the service running as a separate account, or the key coming from a store only that account can read. The `.env` is mode 644 `agentsmith:staff` inside `/Users/agentsmith` (mode 750 `agentsmith:staff`), so it is also readable by members of group `staff` (macOS puts every normal user there, so most likely `ramonperez` too; not checked), and not by other users.
(c) A session as `agentsmith` can read and write the checkout; a git hook or config it planted there runs as `agentsmith`, never as root. The service runs as `agentsmith` too, so the checkout's code never runs as root; root runs only the installed copy, `launchctl kickstart`, and (through `sudo -u agentsmith`) git. The script refuses a checkout that is not at origin/main after the pull.
(d) A script change is not live until the root copy is re-installed. After installing, check the owners: `ls -ld /usr/local/libexec /usr/local/etc/ddp-sync-safe-restart; ls -l /usr/local/libexec/ddp-sync-safe-restart /usr/local/etc/ddp-sync-safe-restart/api-key /etc/sudoers.d/ddp-sync-safe-restart` (all owned by root, none writable by anyone else).

**Restarting ddp-sync safely while LegBot runs are going (SYNC-276).** The rule: **a restart that happens while ddp-sync is PAUSED
(the global `ddp-sync pause`) does not count against a LegBot run's resume limit; an unpaused restart counts as today; the limit
(`LEGBOT_SESSION_RESUME_MAX`) stays 2.** "Pause, pull, restart, resume" does not use up a run's resumes. A background session run is
started again after any restart (SYNC-211) under its own run id; the safe order is:

1. `ddp-sync status`: read each run's line, `resumed N time(s) after a restart (counted C of 2; P while paused)`. A run with C at its limit is lost by the next *unpaused* restart.
2. `ddp-sync pause`, then wait until `ddp-sync status` says paused (the bills in flight finish).
3. `git pull origin main`, then `sudo launchctl kickstart -k system/com.ddp.ddp-sync`.
4. `ddp-sync resume`.

The pause is saved in Redis and restored before start-up looks at the runs, so the restart sees it. A run already at its limit is also
resumed during a paused restart. Do the restart that deploys this change while paused too. One tradeoff: a crash while paused is also
not counted (the pause survives a crash), accepted because a paused ddp-sync starts no new bills; every unpaused restart still counts.
To stop runs on purpose, use `ddp-sync no-resume` first (it also applies while paused).

**SVG logo drawing (SYNC-163), once on the Mac:** the logo step draws website SVG candidates for LegBot's judge with
`resvg-py`, an optional extra: only the Mac draws SVGs (the logo step runs there), so EC2's image leaves it out. Install
it into the Mac's venv with `.venv/bin/pip install -e ".[svg-logos]"` before the restart. **Keep `-e`:** the Mac runs
ddp-sync as an editable install, and a plain `pip install ".[...]"` replaces it with a frozen copy, so later `git pull`s
would silently not take effect (SYNC-169). Without the extra, website SVGs are skipped and counted as `svg`, as before.

**`ddp-sync status` (SYNC-178), the ddp-sync counterpart of `cams status`.** `cams status` sees only what reaches CAMS, and a
LegBot session walk that skips most bills reaches it rarely (2026-11-18: US 119 ran for an hour while `cams status` said "No
active tasks"). `ddp-sync status` prints, from the running service (`GET /ddp-sync/v1/status`, same API key as the triggers;
`?format=text` for the text):

* **LegBot pause (SYNC-269), first line:** `LegBot runs: not paused`, or `PAUSING` / `PAUSED` with since when (UTC), by whom and why
  (`--json`: the `pause` object). Read only: it never changes the pause;
* **Safe to restart: yes/no**, and what a restart would interrupt (and what it would not lose: a Fargate job resumes, a
  LegBot task in CAMS is collected by the recovery sweep);
* **Running now:** each run with who started it, since when, its progress (bills done/total, generated, skipped, failed) and
  the bill(s) it is on; background LegBot session runs; sync tasks; Fargate jobs being waited on; LegBot tasks in CAMS;
* **Locks held**, with owner and expiry (why a trigger answers 409 right now);
* **Scheduled next** (the `/schedule` list, next run first);
* **Recently finished**, including a run a restart stopped ("stopped by a restart"). Since SYNC-179, start-up also marks the previous process's background LegBot session runs that way and releases their per-session locks, so right after a restart nothing of the old process shows as running and a resend is accepted at once.

**Pausing LegBot runs (SYNC-212), to rebuild api-v3 or the broker without LegBot reads failing.** `ddp-sync pause --reason "rebuild
api-v3"` stops any new LegBot bill from starting (and any run from starting its broker reads); the bills already running finish, and
nothing is cancelled or failed. Run `ddp-sync status` until it says **PAUSED** and "Safe to rebuild api-v3 or the broker: yes"
(it says PAUSING, with how many bills still run, until then); rebuild; then `ddp-sync resume` and the waiting bills go on in the
same process, in their normal order. The pause is kept in Redis, so a ddp-sync restart does not end it (`ddp-sync resume` does).
It holds LegBot session runs only: not scheduled jobs, scrapes, the post-archive embedding hook, or a staff single-bill run.
`RUN_PAUSE_ALERT_AFTER_SECONDS` (default 7200, 0 = never) sends one alert when a pause has been on that long; nothing is resumed
by it. HTTP: `POST /ddp-sync/v1/pause` and `/resume`, same API key as the triggers.

**Holding ONE LegBot session run (SYNC-272): `ddp-sync pause --run <run_id> [--reason "..."]`, then `ddp-sync resume --run <run_id>`.**
The run id is the `legbot-session-...` id `ddp-sync status` shows. The run starts no new bill, its bills already running finish,
nothing is cancelled or failed, and the other runs go on (a place that frees goes to another run, never to the held one). `resume
--run` lets it go on in its normal turn. The plain `ddp-sync resume` does NOT release a held run, and the plain `pause` still stops
everything, held or not. The hold is kept in Redis (a restart keeps it) and ends with the run (done, killed or lost). `status`
shows `HELD by <who> since <UTC>: <why>` under the run. 404 for an unknown run, 409 for one that already ended; holding a held run
or releasing one that is not held changes nothing. HTTP: `POST /ddp-sync/v1/session-runs/<run_id>/hold` (`{by, reason}`) and `/release`,
same API key. The run's heartbeat and session lock go on while it is held. The host that scraped (the archive hook) stops waiting
for a run after 6 h and alerts "still not finished": harmless, the run itself is untouched, but a run held for days needs the
archive follow-ups re-run after it ends. Its pre-bill broker reads are not held (they are light). The hold needs the ddp-sync of the
host that runs LegBot (the Mac).

**Ending one LegBot session run (SYNC-268): `ddp-sync kill <run_id> [--reason "started by mistake"]`.** The run id is the
`legbot-session-...` id `ddp-sync status` shows. It ends that ONE run, waiting or running, **with the pause on or off**: no new bill
starts, a bill in flight is stopped with the run (its CAMS task keeps going unattended, as at a restart), the run's record becomes
`cancelled` (who, when, why), and its session lock is freed. Bills already finished keep their stored results; nothing is deleted.
`status` lists it under Recently finished as `cancelled ... (cancelled by <who>: <why>)`. Other runs and the pause are not touched.
A cancelled run is final: a restart does not start it again (SYNC-211 only resumes `queued`/`running`). Exit 0 when the kill was accepted; 1 for an unknown run (404), a run that already ended (409) or a service that does not answer.
A bill that has not stopped after 30 s says "being cancelled": the run writes `cancelled` when it has, even if it then finishes
(a kill still pending when a run ends wins over its result). HTTP: `POST /ddp-sync/v1/session-runs/<run_id>/kill`
(`{by, reason}`), same API key. It does not change which sessions the archive hands to LegBot (SYNC-243); a later archive of a
still-open session can start a new run.

Install once per host, from the checkout the service runs: `sudo ln -sf "$PWD/scripts/ddp-sync" /usr/local/bin/ddp-sync`
(`DDP_SYNC_URL` if the service is not on `http://localhost:8001`). `ddp-sync status --json` prints the JSON. `status` is read only (`pause`, `resume`, `kill` and `no-resume` are the commands that change something); while the `no-resume` marker (SYNC-211) is set, `status` shows one line saying so and when it expires (`status --json`: `no_resume.set`, true, false, or null when it could not be read); the API
key is read through ddp-sync's own settings and never printed.

Reinstall the plist (after editing it) and full recovery steps are in
`ddp-infra/README.md` → "Restart Procedures".

### Systemd Service

```bash
sudo systemctl status ddp-sync    # Check status
sudo systemctl restart ddp-sync   # Restart
sudo systemctl stop ddp-sync      # Stop
sudo journalctl -u ddp-sync -f    # Stream logs
```

### First-Time Setup

```bash
cd /home/ubuntu
git clone git@github.com:Digital-Democracy-Project/ddp-sync.git
cd ddp-sync
python3.11 -m venv .venv
source .venv/bin/activate
pip install -e .

# Verify
python -c "from ddp_sync.config import get_settings; print('OK')"

# Install systemd service
sudo cp infrastructure/ddp-sync.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable ddp-sync
sudo systemctl start ddp-sync
```

The unit only starts the existing `ddp-sync:prod` image (`up -d --no-build`); it fails with a plain message if the image is
missing (SYNC-300). Build the image first, as its own step, with `scripts/ddp-sync-build`: it reads the two build pins
(`DDP_CORE_SHA`, `DDP_SCRAPERS_SHA`) from `/etc/ddp-sync/build-pins.env` (format: `infrastructure/build-pins.env.sample`) and
never touches the running container. Then `sudo systemctl restart ddp-sync`.

## Local Development

```bash
# Clone and setup
git clone git@github.com:Digital-Democracy-Project/ddp-sync.git
cd ddp-sync
python3 -m venv .venv
source .venv/bin/activate
pip install ".[dev]"

# Copy env
cp .env.example .env
# Edit .env with your API keys (see votebot/.env and DDP-API/.env for values)

# Run
uvicorn ddp_sync.app:app --host 0.0.0.0 --port 8001 --reload
```

> **Note:** Use `pip install .` (non-editable) instead of `pip install -e .` if you encounter `.pth` file issues with Python 3.13 on macOS. Non-editable install requires re-running `pip install .` after code changes. The `config/sync_schedule.yaml` path resolves from either the package directory or CWD.

## Logs

```bash
# Stream logs
sudo journalctl -u ddp-sync -f

# Filter by time
sudo journalctl -u ddp-sync --since "04:00" --until "05:00" --no-pager

# Errors in last 24 hours
sudo journalctl -u ddp-sync --since "24 hours ago" -p err --no-pager
```

### The Mac log and what a session run writes there (SYNC-283)

On the Mac, the pipelines' lines go to `logs/ddp-sync-app.log` (rotated at midnight, 14 days kept: `LOG_FILE`, `LOG_BACKUP_DAYS`); `logs/ddp-sync.log` (launchd's `StandardOutPath`) keeps only uvicorn's own output and start-up lines. **Host steps, not done by the code (Ramon / the prod agent):** restart ddp-sync once to start the new file (a restart is Ramon's call; check `ddp-sync status` first), and rotate or trim the old `logs/ddp-sync.log` (e.g. a `newsyslog` entry; `newsyslog` renames the file, so it needs the service restarted to reopen it).

A LegBot session run writes: `session_pipeline_run_start` (`candidate_mode` asked for, `session_code`); `session_pipeline_candidate_stats` (how the candidates were found, SYNC-281); `session_pipeline_run_end` (`candidate_mode`, `candidates_listed` (what api-v3's listing returned, repeats included), `unique_candidates`, `duplicates_dropped`, `pages_fetched`, `api_reported_total_items`; the last four are empty in a bulk run, which does not walk the list); and a WARNING `session_pipeline_candidates_short_of_api_total` when a whole-session listing holds fewer bills than api-v3's own `total_items`. One `session_pipeline_bill_skipped` line (`gov_id`, `reason`) for each bill dropped before the ensure call: `jurisdiction_not_on_allowlist`, `replica_not_fresh`, `empty_bill:<no_version|no_text|newest_text_pending|text_not_exposed|text_too_short>`, `coverage_check_failed`, `no_version_identity`, `ensure_failed` (the last drop: the ensure call itself failed after its retries). SYNC-289: when a run skipped any bill as empty, `session_pipeline_run_end` and the run summary also carry `skipped_empty_by_reason` (count per reason), `skipped_empty_bills` (reason -> up to 50 gov_ids) and `skipped_empty_more` (ids left out); and when more than 10% of the bills considered (at least 20 considered, not a dry run) were skipped as empty, one alert (`source=legbot.empty_skips`, key `legbot_empty_skips:<run id>`) goes to `#automation-errors` as CodeBot with the counts and the first 10 gov_ids. `newest_text_pending` = the newest version has no stored text yet while an older one has; `text_not_exposed` = its text is stored but api-v3 shows it only as `archived_raw_text` (unplaced versions); `no_text` = no version has text. What is skipped is unchanged. A bill that was never listed has no line (it never reached the code); the short-of-total warning says how many are missing, not which. A hand-off received on this host logs `archiver_triggered_legbot_received` and `archiver_triggered_legbot_received_result` (`outcome=accepted|dropped`, `error`, `run_id`), even when no run starts; the sending host writes its own `archiver_triggered_legbot_*` lines.

## Troubleshooting

See [TROUBLESHOOTING.md](TROUBLESHOOTING.md) for known issues, past bugs, and their resolutions.

### Webflow CMS field name reference

Key bill fields (actual Webflow API names):

| Field | Type | Example | Notes |
|-------|------|---------|-------|
| `session-code` | string | `"2026"`, `"57th-2nd-regular"` | OpenStates session identifier |
| `bill-session` | integer | `2026` | Calendar year — **NOT** `session-year` |
| `open-states-url-2` | string | `https://openstates.org/az/bills/...` | Used for jurisdiction resolution |
| `status` | string | `"Referred to committee"` | Written by Flow 1 (OpenStates → Webflow) |
| `status-date` | string | `"2026-01-20T00:00:00.000Z"` | Written by Flow 1 |
| `status-chamber` | string | `"Senate"` | Chamber of latest action (e.g. "House", "Senate", "Office of the Governor") |
| `gov-url` | string | `https://www.azleg.gov/...` | Official bill text URL, written by Flow 1 |

## Related Repositories

- [DDP-API](https://github.com/Digital-Democracy-Project/ddp-api) — Auth gateway + API proxy
- [VoteBot](https://github.com/Digital-Democracy-Project/votebot) — Chat/RAG service

## License

This project is open source and available under the [MIT License](LICENSE).
