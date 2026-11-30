# CLAUDE.md

Instructions for Claude Code sessions working in this repository.

## BINDING RULE: no state-varying behaviour in this repo (Ramon, 2026-11-30)

Do not add behaviour that varies by state here (code, per-state table, manifest key read only for one state, prompt text, database rows, a flag that is only true for some states). State-specific handling lives in ONE place: the ETL (openstates-core `ddp_states` / `motion_classification.yaml` / `classify_motion`) or a manifest value that the ETL reads. A manifest value is allowed only if the ETL reads it; no downstream repo (agents, sync, broker, ddp-next, votebot) may read a manifest key to branch its own behaviour by state. Our own product decisions are keyed on standard fields, never on a state code. If a ticket seems to need a state-varying change here, stop and ask Ramon (owner of PLAN-state-specific-handling.md, epic OPEN-536).

Why and where it lives instead: [PLAN-state-specific-handling.md](https://github.com/Digital-Democracy-Project/ddp-infra/blob/main/PLAN-state-specific-handling.md) (ddp-infra); the same rule is the BINDING note in `primitives.md`.

**Named exception (Ramon, 2026-11-30, /ask-me on SYNC-217, "In the state list"): ONE generic manifest value, `scrape.task_family`.** It names the ECS task-definition family a state's *collection* task runs on; the image build / ETL (OPEN-1131) and ddp-sync's collection launcher both read it, and ddp-sync passes it through as the task definition. ddp-sync names no state and no family (a state with no value gets the shared `cloud_path.fargate.task_definition`, byte for byte as before); load, archive and the backfills stay on their own definitions. Closest precedent: `scrape.load_on_fargate`. This is the only exception: it does not open the door to any other per-state manifest key read here (`tests/test_sync_157_no_state_lists.py` still applies). See primitives.md, "A state's own collection task family (SYNC-217)".

## ⚠️ WEBFLOW IS BEING DEPRECATED SOON ⚠️

**DO NOT design, build, or extend any new mechanism around Webflow** (the CMS sync
jobs, `webflow_id`-keyed flows, `bill_version.py`'s `check_and_reingest_version`/
Flow-2 write path, etc.). It is on its way out. Any new trigger, pipeline, or
feature — including bill-version-change detection, changelog generation, or
anything else that might naturally reach for the existing Webflow-driven poll job
as a hook point — must be built on the newer, Webflow-independent reach instead
(`/explore`'s own OpenStates-direct path, `session_pipeline_runner.py`,
`ensure_bill_exists`, etc.). Confirmed directly by Ramon, 2026-08-21 (see SYNC
session history around that date for the context this came up in — a discussion
of how to auto-trigger `bill_changelog` generation on a new scraped bill version).

## ddp-sync runs as three independent instances -- settings do not carry across them

There are three separate, independently-configured deployments of this same codebase, not
one: the **Mac Studio** instance (the only one with CAMS/LegBot/MLX access — it runs the
scheduler for most jurisdictions' scraping into local Postgres), the **EC2-broker**
instance (OPEN-193, co-located with production `ddp-broker-py` — it owns Fargate-based
scraping + RDS loading for a specific, configured list of jurisdictions), and the
**votebot/ddp-api EC2** instance (co-located with VoteBot and `ddp-api` — keeps the
(deprecated) Webflow CMS current and populates Pinecone for VoteBot's knowledge base; this
is README's older "EC2 civic" row). Exactly one instance owns any given jurisdiction's
scraping (`_cloud_path_owns()`); a jurisdiction never runs on both of the scraping-capable
instances.

**The votebot/ddp-api instance is planned for retirement (~Dec 2026, once Webflow is fully
removed)**, with its Pinecone/VoteBot-knowledge-base ingestion job eventually folding into
the EC2-broker instance's own pipeline instead (which already runs scrape → archive →
extract → LegBot-summarize for every bill — appending "send to Pinecone" there is the
planned long-term home, not a fourth instance). Given that horizon, this instance
deliberately runs its own permanently-diverged branch (`feat/rds-openstates-routing-
standalone` as of 2026-09-16) rather than being kept current with `main` — it needed
OpenStates-replica routing (SYNC-6/SYNC-8's capability, reimplemented by hand on its old
pin) without also taking on `main`'s newer `ddp-broker-py` Flow 2 dependency or LegBot/
Fargate machinery it will never use. **Do not "fix" this by pulling it up to `main`** —
that's a deliberate, reviewed decision, not drift; see that branch's own `README.md`
guardrail note and the `notes/ops-handoff` branch (dated 2026-09-15/16) for the full
reasoning and history. No PLAN doc/ticket for the retirement + consolidation plan itself
existed as of 2026-09-17 — check `ddp-infra` and Jira for one before assuming it's still
unplanned.

Because these are separate processes, **an env var/setting set on one has no effect on the
other** — there is no shared config store. This bit SYNC-59 directly: the EC2 instance now
reaches the Mac's `ddp-sync` over the existing WireGuard mesh (`MAC_DDP_SYNC_BASE_URL`,
same live pattern `ddp-api`'s proxy already uses to reach the Mac's local api-v3, API-6) to
trigger LegBot after a cloud-owned scrape+RDS-load finishes. The gate for this,
`LEGBOT_SCRAPE_COMPLETION_TRIGGER_ENABLED`, is checked independently on **both** sides —
enabling it only on the Mac (already the case for the pre-existing in-process scrape hook)
does **not** also enable the cloud path; both deployments need their own copy turned on.
If a cloud-owned jurisdiction's LegBot trigger looks silently inactive, check both
instances' own env, not just one.

**Known, deliberate gap as of 2026-09-11 (SYNC-59) — superseded, see the section below.**
This originally said cloud-owned jurisdictions with no single, explicitly-configured
session (VA/UT/MI/MA/AZ/NC) couldn't trigger LegBot at all, pending an RDS-facing read
replica. That replica shipped and went live 2026-09-13 (OPEN-269 epic) — the real
remaining gap by 2026-09-16 was narrower and different in kind (a trigger-path
endpoint-duplication bug, then a silent session-resolution failure), both fixed. Kept
here as a historical marker only; the section immediately below is current.

## Crash-survivable LegBot dispatch tracking, and the RDS-replica gates layered on top of it (SYNC-61/275/276)

`pipelines/bill_artifact_generation.py`'s `bill_changelog` dispatch records each in-flight
task in Redis (`ddp:legbot:task:*`, sibling to the scraper pipeline's own `ddp:sync:task:*`
convention) before polling starts, so a process crash mid-dispatch doesn't lose a real,
already-computed CAMS answer — `recover_stale_legbot_dispatches()`, wired into the existing
`_zombie_sync_watchdog`, sweeps stale records on the next cycle. `read_task_result()` is the
one place that validates a stored CAMS answer is actually a dict before any caller touches
it — two real production crashes (a corrupted stored answer hitting first the recovery
sweep, then a live dispatch's own completion log line) were both fixed here, at the source,
rather than patched at each call site individually. If you add a new caller of a CAMS task
result, it goes through this function; don't re-implement your own JSON read.

**A real mechanism for reading RDS-loaded data on the Mac is a *different shape* than the
`RDS_OPENSTATES_API_BASE` override above, and the two have not been fully reconciled.**
`ddp-infra`'s `PLAN-rds-local-postgres-replication.md` sets up Postgres logical replication
from RDS into the Mac's own local Postgres (a `ddp_local_replication` subscription,
publishing all tables for every jurisdiction RDS holds any data for) — the idea being that
the Mac's *existing* `local_openstates_api_base` read path becomes correct for cloud-owned
jurisdictions too, once replication has caught up, rather than reading through a second,
separate RDS-facing api-v3 instance. Two gates sit in `session_pipeline_runner.py`'s
`_process_bill_inner`, both from the `PLAN-rds-local-postgres-replication.md`/OPEN-269 epic:
- `REPLICA_FRESHNESS_CHECK_ENABLED` (OPEN-275) — before dispatching a bill, compares an
  `md5(raw_text)` content hash between RDS's current version-document row and the Mac's
  local replica, failing closed (skip, no `BillArtifact` write) on any mismatch or error.
  Independently overridable via `REPLICA_FRESHNESS_CONTENT_CHECK_ENABLED` (OPEN-289
  follow-up) — set `False` in production for now, since OPEN-274's own health-check script
  also needs a live RDS credential that isn't configured, so "trust the health check
  instead" doesn't avoid a live-RDS dependency, it just moves it. Revert to `True` once
  OPEN-274 is properly built out (real `RDS_MONITORING_DATABASE_URL` + a scheduled run).
- `LEGBOT_RDS_REPLICA_JURISDICTION_ALLOWLIST` (OPEN-276) — checked *before* the freshness
  check (cheap local test, no reason to pay an RDS round-trip for a jurisdiction dispatch
  won't trust regardless), gates which jurisdictions may dispatch from the RDS-fed replica
  at all.
  **SYNC-142 (2026-11-03): the switch is now the shared list.** The gate reads each state's
  `enrollment.legbot_replica` from ddp-open-states' `jurisdictions.yaml` (the ONE setting a human flips for
  LegBot, because it depends on the data being good). **SYNC-157 (2026-11-12) deleted the env list and its
  fallback:** an unreadable shared list sends nothing and alerts once; an empty answer sends nothing.
  **SYNC-186 (2026-11-22): this check is no longer inside `REPLICA_FRESHNESS_CHECK_ENABLED`**; it runs on every
  bill, and the archive hook and `trigger_scraper_session_pipeline` refuse a state whose `legbot_replica` is false
  before any run starts (North Dakota and Kentucky started real runs on 2026-11-22 that only the per-bill check stopped).

**As of 2026-09-13, both are live in production**, not just built: real logical replication
from production RDS is up (OPEN-271/272/273/274 all Done, independently verified), and
the LegBot allowlist (then `LEGBOT_RDS_REPLICA_JURISDICTION_ALLOWLIST`, now the manifest's `legbot_replica`) covered 9 of the 10 tracked jurisdictions
(`mi,ut,fl,va,wa,us,ma,az,nc` — only `al` excluded, since it never migrated to the RDS/cloud
path at all). If asked to make a cloud-owned jurisdiction trigger LegBot end-to-end and it's
not already working: **check `PLAN-rds-local-postgres-replication.md` and this epic's own
Jira tickets for current status** before assuming either this mechanism or SYNC-59's own
`RDS_OPENSTATES_API_BASE` needs building — most of this epic's build work is done; what's
most likely still open is the specific per-jurisdiction session-resolution gap SYNC-59's own
section above describes.

**OPEN-290 (2026-09-14): the two HTTP entry points into this dispatch machinery
(`/trigger/scraper-session-legbot`, automated-only; `/trigger/bill-artifact-generation`,
manual) were consolidated into one.** They called the identical underlying function
(`run_legbot_pipeline`) but only one of them held SYNC-48's Redis overlap lock — a real
incident (two full FL/2026E runs dispatched 20 seconds apart, invisible to each other)
proved this. `/trigger/scraper-session-legbot` is deleted; `/trigger/bill-artifact-generation`
now routes through `trigger_scraper_session_pipeline` (the lock wrapper) for every caller,
manual or automated. An `X-DDP-Automated-Trigger` header on the request is what still lets
the automated (WireGuard-relayed, archive-completion-hook) caller be gated independently by
`LEGBOT_SCRAPE_COMPLETION_TRIGGER_ENABLED` — a plain manual call omits that header and is
never subject to that flag. The lock key is case-normalized (`.upper()` on both jurisdiction
and session) specifically because the two callers didn't agree on casing before this.

**OPEN-291 (2026-09-14): a jurisdiction's archive job now fires automatically off that
jurisdiction's own scrape completion**, not a fixed weekly cron alone — `_run_scrape()`
(every scrape path funnels through it: FL, WA, USA, the whole secondary batch) calls
`maybe_trigger_archive_after_scrape()` on success. Config-driven opt-in only (a
jurisdiction just needs to be in both its own scrape config and
`openstates_archive.jurisdictions` — no per-jurisdiction code). A Redis debounce inside
`_run_archive_with_hook` itself (not just at the trigger call site) prevents FL/USA's
multi-session-per-run shape, or the still-registered weekly cron landing close to a
hook-triggered run, from launching two overlapping archive Fargate tasks for the same
jurisdiction — it fails *open* (proceeds) if Redis is down, deliberately, since this
feature must never make archiving less reliable than it was before it existed.
**SYNC-153 (2026-11-10) removed both the weekly cron and that debounce:** see below.

**SYNC-152 (2026-11-10): one pipeline per state; no primary/secondary.** WHO is scraped is the
manifest alone (`enrolled_scrape_states`: status not `paused`/`probing`); `sync_schedule.yaml` holds
only WHEN (`openstates_scrape.timing.<state>` / `defaults`). Every scraped state has one job,
`openstates_scrape_<state>`, running `run_state_pipeline`: all sessions, history, broker signal, then
ONE archive (`archive_with_retry` since SYNC-153; moved out of `_run_scrape`, so the US is archived once, not once
per chamber). The job raises `PipelineFailed` on a failed session or archive (APScheduler then logs an
error instead of "executed successfully"). The manual trigger runs the same function for any scraped
state. **Never add a list of scraped states, a tier, or a per-tier code path back** — every reader
that took "tier" as "the states we scrape" was wrong for the other half (SYNC-57, then Pennsylvania's
404 on 2026-11-10). Guard: `tests/test_sync_152_one_pipeline_per_state.py` against the real manifest.

**SYNC-153 (2026-11-10): archive only after a state's scrape.** No archive job is registered on a schedule
(the weekly per-state days are gone, and so is `openstates_archive.jurisdictions`): a state is archived by
its own pipeline, once, after all its sessions (`archive_with_retry`), or by
`POST /trigger/openstates-archive/<state>` (`run_archive_only`). WHO is archived is the manifest's
`archive.enabled`. One Redis lock per state (`ddp:pipeline_lock:<archive code>`, `redis_store.state_lock`)
covers the whole run, scheduled or manual; the manual triggers take it BEFORE answering (409 when held) with a
15-minute hand-off TTL that the run extends to the full one when it starts (a run never dispatched frees it), and
every lock is cleared at startup (`app.lifespan`), which is what makes its long TTL (`pipeline_lock_ttl_s`,
the run's worst case, ~53-68 h) safe. It fails open when Redis is down. The 30-minute debounce is gone: it
was claimed before the archive ran and so blocked retries. A failed archive is retried after
`ARCHIVE_RETRY_DELAYS_S` (30 min, 2 h), then alerted. **Do not add an archive cron or a second overlap
guard back.**

**OPEN-292 (2026-09-15): the SYNC-48 overlap lock is now a renewed lease, not a flat
TTL.** A real full-session sweep (`limit=5000`, no `bill_candidates` cap) has no natural
duration bound — MI's own first full run took 31.4 hours (see `PLAN-legbot.md` §34),
which blew straight through the old flat 4-hour TTL, leaving most of that run with zero
overlap protection. The TTL is now short (`legbot_scrape_completion_trigger_lock_ttl_seconds`,
default 600s) and renewed on a background heartbeat every
`legbot_scrape_completion_trigger_lock_renewal_seconds` (default 120s) for as long as the
pipeline call is actually still running — each renewal re-checks ownership (GET-and-compare)
before extending the expiry, so it can never resurrect a lock a newer trigger has already
legitimately acquired. Real side benefit: a hard-crashed process (no clean shutdown) now
loses its lock within about one TTL window instead of up to 4 hours.

**SYNC-103 (2026-10-10): a scraper-triggered run has NO bill limit by default.**
`legbot_scrape_completion_trigger_limit` used to default to 10,000, and a cap there is a cut
of the session's bill list in api-v3's default order (`updated_desc`) taken *before* any
"artifacts already present" skipping — so on a session bigger than the cap (MA 194th ≈ 11.7k
bills, US 119th ≈ 18.5k) it left out the least recently updated bills, run after run, until
something touched them. It is now `None` (unlimited) unless `LEGBOT_SCRAPE_COMPLETION_TRIGGER_LIMIT`
is set to a positive integer (blank = unlimited; a non-integer or ≤ 0 raises at startup). The
EC2 relay sends that value as JSON `null` to `/trigger/bill-artifact-generation`, whose `limit`
field is nullable but still required — **deploy the Mac first**, or an EC2 host that has the
new code will get a 422 from a Mac that doesn't. Expect long runs: ~170 bills/hour per run
(MA ≈ 66 h, US ≈ 107 h), holding the shared worker slots the whole time, so another
triggered run queues behind it.

**SYNC-66 (2026-09-16, caught live in production): `resolve_touched_sessions()` used to
return `[]` both when nothing was genuinely touched AND when it couldn't check at all**
(api-v3 unreachable, rejected the request, or returned a malformed body) — logged at the
same INFO level either way. A real transient connection blip during the `us`
archive→LegBot hook (46 documents genuinely archived that run) was silently indistinguishable
from a clean no-op, and an entire archive run's worth of new content never reached LegBot.
Fixed: the function now returns `None` (not `[]`) when resolution genuinely fails and no
session was already found on an earlier page — `[]` is reserved for a real "nothing touched"
result. The caller (`_maybe_trigger_legbot_for_archive`) logs `None` at ERROR, not the
"nothing to do" INFO path. A small fixed retry (3 attempts, 2s apart) rides out the
specific connection-failure mode that was confirmed transient in production. **If you touch
this function, remember `None` and `[]` mean different things to every caller — don't
special-case "falsy" without checking which one you actually got.**

**SYNC-185 (2026-11-22): the Mac's LegBot slots are a fair line, not first come.**
`get_legbot_line()` (`LegBotLine` in `pipelines/session_pipeline_runner.py`) replaces the
SYNC-72 semaphore, with the same `session_pipeline_concurrency` cap across all runs. A freed slot
goes to a **polled** bill first (each run reads its state's polled bills once at start:
`broker_client.list_polled_bill_ids`, the broker's `has_poll=true` list; a broker that cannot
answer marks none). Otherwise it goes to the waiting **run served longest ago**, each run's bills in
order. So a small run no longer waits for a large run's last bill (US 119 waited ~20 h behind
Louisiana). A staff single-bill run (`run_single_bill_full`) never enters the line and stays
first. **Do not add a second gate or a per-state queue.**

**SYNC-79 (2026-09-27): the gate's acquire/release is now
logged** (`session_pipeline_semaphore_acquired`/`_releasing` in `_process_bill_bounded`,
each carrying the real, process-wide `active_holders` count and `configured_concurrency`
at that instant). Added to answer a real, still-partially-unresolved anomaly: a completed
MI run's summed per-bill `duration_seconds` (95,530s) exceeded the run's own real
wall-clock (56,812.8s) by ~10.75 hours, but CAMS's own `mlx_gate` admission log never
showed 2 workers active across the run's full 771 checked admission-decision lines — hard
evidence against "2 bills really ran concurrently" that the semaphore itself had no way to
confirm or refute. If a similar "concurrency looks wrong" question comes up again, check
these two log lines first before re-deriving evidence from CAMS's own logs the way SYNC-79
originally had to.

## ddp-sync reads only our own api-v3 and only the manifest's states (SYNC-157, 2026-11-12)

Every OpenStates read goes to this host's own api-v3 through ONE function, `services/openstates_route.api_v3(settings,
jurisdiction)`: the RDS-backed api-v3 on EC2 (no `cams_api_token`, `RDS_OPENSTATES_API_BASE` set), the local one on the
Mac. There is no public base (`OPENSTATES_API_BASE`), no public key (`OPENSTATES_API_KEY`) and no routing list
(`DDP_OPENSTATES_JURISDICTIONS`): before this, any state missing from that per-host list fell through to
v3.openstates.org (on 2026-11-12 EC2's list lacked pa, ne and la). A state not in ddp-open-states' `jurisdictions.yaml`
raises `NoOpenStatesRoute` and alerts once; an empty base raises too. The callers' `_get_api_base_and_key` methods
(bill_sync, legislator_sync, the OpenStates source, the people client, the federal cache) all delegate to it, and the
opaque-id lookups (`/bills/{id}`, `/people?id=`) and no-state crawls go to our api-v3 as well. **Never add a public base,
a key for it or a routing list back**: `tests/test_sync_157_no_public_openstates.py` fails if any code names the public
host. Every per-state list ddp-sync kept (in `sync_schedule.yaml`, env vars or code tables) is read from the manifest
instead (see primitives.md, "SYNC-157"), and `tests/test_sync_157_no_state_lists.py` guards against one coming back.

### Historical: legislator_sync's RDS-replica routing (SYNC-6/7/8/75/76/77/78) and its gap (SYNC-80)

Before SYNC-157 each of those call sites had its own `_get_api_base_and_key(jurisdiction)` that routed a state to the
replica only when it was in `settings.ddp_openstates_jurisdictions`, else to the public API (epic **SYNC-7**). File any
new ticket in this lineage under that epic with the `local-openstates-migration` label.

Three real, independent bugs in this specific lineage were found and fixed 2026-09-26/27:
**SYNC-76** (federal Congress members routed by home state instead of `us`, causing
~30K/week unneeded public-API calls), **SYNC-77** (a separate, ~8-month-old
`ocd-person/`-prefix mismatch silently zeroing out every legislator's bill/vote match,
unrelated to RDS routing at all — present since this codebase's first commit), and
**SYNC-78** (`_get_sponsor_name()` never passed `jurisdiction` through to the routing
helper it already had access to). Full writeups: `notes/ops-handoff` branch.

**Still open as of 2026-09-27 (SYNC-80): `fetch_sponsored_bills()` returns 0 bills for
every RDS-routed federal legislator, prolific or not** — confirmed against five
long-serving sponsors (Grassley, Pelosi, DeLauro, McConnell, Blumenthal), not just
recently-seated ones, ruling out "too new to have sponsored anything." The replica's
`/bills` endpoint carries sponsor info as `extras.sponsor_bioguides` (bioguide ID
strings), not the `sponsorships[].person.id` shape the public API returns and this code's
post-filter is written against — and the replica silently ignores the unsupported
`sponsor=<name>` query param rather than erroring, so the failure is a silent empty list,
not a visible one. **Do not assume SYNC-76/77/78 landing means legislator_sync's RDS
routing is fully working end-to-end** — sponsor-name resolution and jurisdiction routing
are fixed, but bill-level sponsor attribution through this path is still broken for every
RDS-routed jurisdiction. `fetch_legislator_votes` has not been confirmed to have the same
problem (SYNC-76/77's validation reported a real `total_votes=3` working), but that's an
assumption worth verifying, not trusting, given how wrong "the replica has full data so
lookups must work" turned out to be for bills.

## An api-v3 key never goes in a URL (SYNC-68)

Every call to an api-v3 (the Mac's local one, the RDS-backed one, the public API) sends its key as the
`x-api-key` header. It used to ride in the query string for the DDP instances (`?apikey=`), and httpx logs
the full request URL at INFO, so the real key was written to every log sink on every call, twice noticed in
production (2026-09-16, 2026-10-06). `local_openstates_client._auth_headers()` is the helper; the other
modules build the header inline. `_get_api_base_and_key()`'s `is_local_replica` flag no longer selects an
auth style, only which instance. `tests/test_api_key_never_in_url.py` fails, naming file and line, if any
string literal `"apikey"` appears in `src/`, and runs the real httpx logging to prove the key is in no URL
or log record; `app._configure_logging` additionally keeps httpx's INFO request line off. Treat a key that
was logged before this as exposed: rotating it is an ops action, and old log lines persist until they rotate out.

## Recurring jobs are scheduled by ddp-sync, not by CAMS

Every recurring/scheduled pipeline in this stack is meant to be scheduled by **ddp-sync's own
scheduler** (`src/ddp_sync/scheduler.py` and its YAML config) and fired into the target service
via an on-demand API call — e.g. OpenStates scrapes/archives, bill-version checks, and votebot
evals all work this way, each with a matching `/trigger/*` endpoint in
`src/ddp_sync/api/routes/triggers.py` for manual/ad-hoc runs alongside the cron-driven call. CAMS
(`ddp-agents`) must never self-schedule a recurring job internally (e.g. via its own
`cams.scheduler.CronScheduler` registered inside `app.py`'s lifespan) — if a job needs to run on a
cron, that cron belongs in ddp-sync, calling CAMS's existing on-demand trigger endpoint for it.

If asked to change a schedule (frequency, timing) for a recurring job, check first whether it's
actually scheduled this way — if it turns out to be self-scheduled inside CAMS or another service
instead, that's an architecture violation to flag and fix (typically a linked pair of Jira tickets,
one in `AGENTS` and one in `SYNC`), not just a config edit. Confirmed directly by Ramon, 2026-08-23,
when GrantBot's weekly Notion-funder-scrape job (self-scheduled inside CAMS at `"0 7 * * 1"`) was
found and flagged this way instead of just editing its cron string in place — see AGENTS-54 and
SYNC-36.

## Dispatch poll cadence is load-bearing, not cosmetic

`legbot_client.py`'s poll interval (`LEGBOT_POLL_INTERVAL_SECONDS`, default 1s)
governs more than how promptly this service notices a task finished. It sets how
long a bill leaves its MLX worker idle between calls, and CAMS's
`MLXWorkerSupervisor` cannot tell an idle-but-still-needed worker from a free
one — so a competing bill takes it, and the bill pays a fresh prefill when it
comes back.

It was 5 seconds until SYNC-39. Lowering it to 1 took a 20-bill VA 2026S1 run
from 830s to 501s (**40%**), cut re-prefills from 27 to 2, and took
`concept_statements`' cache hit rate from 10% to 100%. Nothing about the MLX
work changed: real generation stayed at ~1.5s throughout. The gain was waiting
that stopped happening.

Two rules follow.

**Do not raise this interval without measuring.** It looks like a politeness
knob against a service on the same machine. It is not; it is roughly a 40%
throughput lever.

**Do not use this client's reported durations as work timings.** They include
poll latency. Under the old 5s interval every artifact duration in a run was a
multiple of five, and a figure derived that way ("a cold prefill costs 15-30s")
propagated into `ddp-agents`' own CLAUDE.md and misled analysis for a session —
the real prefill on that corpus was 0.80s. For work timing use CAMS's
`mlx_artifact_started`→`mlx_artifact_complete` audit lines, which are not
quantised by anything here.

Full write-up and data: `ddp-agents`' `bench/legbot-throughput-2026-08-27/`.

`scrapebot_client.py` has its own copy of the constant, still 5, deliberately —
its mint holds no per-bill cache, so cadence costs it nothing there.

## Scrape cadence can now escalate itself (OPEN-140 `dynamic_cadence`, rolled out 2026-09-16)

`sync_schedule.yaml`'s per-jurisdiction `sync_day`/cron entries used to be the
whole story: a human decided how often a jurisdiction got scraped, and that
stayed fixed until someone edited the file. `dynamic_cadence` adds a second,
automatic layer on top, controlled by `config/sync_schedule.yaml`'s
`dynamic_cadence` block (`enabled`, `jurisdictions_excluded`).

**Redis holds the runtime truth; the YAML value is only a floor.** When a
jurisdiction's own signals (real recent legislative activity — new bills,
votes, status changes since last scrape) justify scraping more often than its
configured cadence, ddp-sync escalates it by writing a shorter effective
interval to Redis; the scheduler reads Redis first and falls back to the YAML
value only when nothing is there. **Escalation is automatic. Demotion back
down is advisory-only** — nothing here silently reduces a jurisdiction to a
sleepier cadence than its configured floor; a human decides that.

**MI was excluded from this mechanism from OPEN-140's initial rollout until
2026-09-16**, for WAF-safety reasons tracked under OPEN-53 — MI's legislature
site had a history of rate-limit/WAF trouble, and letting a self-escalating
system scrape it more aggressively without a human in the loop was judged too
risky until that history was reviewed. The exclusion was removed, and the
mechanism enabled system-wide for FL plus all 6 (then) secondary jurisdictions (since SYNC-152:
every scraped state with a weekly floor), only
after two separate explicit confirmations from Ramon in the same session (one
for lifting MI's exclusion specifically, one for enabling the mechanism itself
beyond MI) — **treat either half of that as requiring its own sign-off if it
ever needs touching again; a decision to relax one does not imply the other.**
FL's `sync_day` comment, which had drifted into a stale manual-reminder TODO
predating this mechanism, was cleaned up to describe the current automatic
behavior instead.

## Running a targeted LegBot backfill: use `bill_candidates`, not a loop over the on-demand endpoint

A 947-bill `bill_changelog` backfill (2026-09-10/11) was run by calling
`/trigger/legbot-analyze-bill` (the on-demand, single-bill endpoint, with zero
concurrency awareness) once per bill from an external script, paced only by a
0.3s delay between *sending* each request. That pacing controlled nothing
about how many dispatches were actually in flight at once — each call's own
poll loop runs for potentially minutes, so hundreds ended up genuinely
concurrent regardless of the send-side delay. That overloaded CAMS's
status-check endpoint (618 real `500`s in ~6 minutes) and triggered a chain of
fixes: SYNC-56 (a stuck-placeholder bug this surfaced), SYNC-60 (retry past a
brief connection failure/5xx instead of hard-failing), SYNC-61 (track
in-flight dispatches in Redis and recover a genuinely-completed one instead of
losing it), SYNC-62 (id-targeted BillArtifact writes the recovery path needed),
and SYNC-63 (this section).

**Don't reach for an uncoordinated script again.** For a large targeted
backfill against a specific, known list of bills (not "every bill in a
session"), use `/trigger/bill-artifact-generation`'s `bill_candidates` field
(SYNC-63) instead of scripting a loop over `/trigger/legbot-analyze-bill`. It
feeds the same `session_pipeline_concurrency`-bounded, coverage-aware pipeline
the session-wide scan already uses (`session_pipeline_runner.py`'s
`run_legbot_pipeline`) a caller-supplied list instead of a session scan — real
concurrency stays capped regardless of how large the list is, `retry_failed`/
`dry_run` work exactly the same way, and an already-covered bill is skipped
automatically rather than requiring a caller's own ad hoc checkpoint file:

```
POST /trigger/bill-artifact-generation
{
  "jurisdiction_iso2": "fl", "session_code": "2026F",
  "artifact_types": ["bill_changelog"],
  "include_org_research": false, "include_concept_statements": false,
  "retry_failed": false, "limit": 1,
  "bill_candidates": [
    {"gov_id": "SJR 2F", "bill_openstates_id": "a3afb726-0000-0000-0000-000000000001"},
    ...
  ]
}
```

`limit` is still a required, validated positive value, but it does not
select or truncate `bill_candidates` in this mode — every supplied entry is
processed regardless of what `limit` is set to; pass any positive integer.

## Concept-statement dedup reads every status, not just published (SYNC-85, 2026-09-29)

`session_pipeline_runner.py`'s concept-statement step used to skip a bill only if
`get_concept_statement_set` found a **published** set. That read is the broker's public
`GET /api/concept-statements/`, which resolves `ConceptStatementSet.objects.current()`, i.e.
published only. With `CONCEPT_STATEMENT_REQUIRE_REVIEW` on (the default, and prod), every set sits
`pending`, so every re-run wrote another duplicate pending set per bill (US/119: about 3,860
duplicates before the fix, and ~30 hours of MLX time being re-spent).

The dedup now calls `broker_client.get_concept_statement_statuses()`, which reads ddp-broker-py's
service-token-only `GET /api/concept-statements/status/` (broker PR #378, the ConceptStatementSet
counterpart of `/api/bill-artifacts/status/`): `published` skips as `already_published`, `pending`
as `already_exists_pending`, and a bill with only `rejected` sets is still regenerated.

- **Do not use `get_concept_statement_set` for dedup**, and do not widen the public endpoint
  (it is unauthenticated; pending sets must stay staff-only). It is only a published-set read.
- **Broker first, then ddp-sync.** Against a broker without the route, a 404 falls back to the old
  published-only check and logs `concept_statement_status_endpoint_missing_falling_back_to_published_only`
  once per process. If that line appears after a deploy, the fix is **not active** and duplicates are
  being written again; check the route through the real proxy with the service token first.
- **Do not turn off `CONCEPT_STATEMENT_REQUIRE_REVIEW`** to make this go away: that would make
  concept sets the only LegBot output that skips human review in production.
- The ~2,600+ duplicate pending sets that already exist were deliberately not cleaned up by the fix;
  that is BROKER-177 (read-only report from the prod agent first, then reject or delete with a backup).
- Verified live 2026-10-01: a US/119 run skipped 752 of its first 868 bills as `already_exists_pending`.

## The `ddp-knowledge-base` pipeline: one embedder, gated per host (SYNC-83/87/89/90/91, SYNC-94)

`PLAN-enterprise-search.md` 5.6 adds a **second, independent** Pinecone index, `ddp-knowledge-base`,
keyed by canonical ids (`ocd_bill_id`, bare openstates person uuid, broker org id), next to the
legacy `votebot-large` (keyed by `webflow_id`). The legacy path is **never touched** by any of this
and stays live until VoteBot has cut over (SYNC-92) and soaked. Read `primitives.md` (the
"Knowledge-base ..." sections and the document-type table) before touching any of it.

**Rules that are easy to break**
- **One embedding path.** Everything goes through `KnowledgeBaseEmbedder`
  (`pipelines/knowledge_base_embedding.py`): `embed_bill` (text per version; never votes (SYNC-94) and, since 2026-10-05, no diffs by default),
  `embed_entity` (an organization), narrowed by `EmbedScope`. The live post-archive hook
  and the staged backfill share it so they cannot diverge. **Do not write a second path** to the index
  or call Pinecone from a pipeline; add a stage or a document kind to the embedder instead.
- **Legacy index refusal is structural.** The embedder is built from
  `config.knowledge_base_settings(settings)`, which raises for an unset `KNOWLEDGE_BASE_INDEX_NAME`,
  an index equal to `pinecone_index_name`, and `votebot-large`. Keep it that way.
- **No Webflow, no LegBot output.** Organizations come from ddp-broker-py `/api/organizations/`, bills
  from the archived text in the OpenStates DB. Legislators are not embedded at all (SYNC-94, Ramon
  2026-10-02): their structured facts come from api-v3 directly and DDP has no narrative biography to
  embed. Nothing here reads Webflow, and no `BillArtifact`/changelog text is ever embedded (Ramon's decision, 2026-09-30).
- **The version cache is the record of what is embedded (SYNC-95).** `ddp:bill_version:<ocd_bill_id>`
  entries are written with no expiry (`set_bill_version(..., persistent=True)`) and the optional
  reconcile pass (`knowledge_base_embedding.reconcile.max_bills_per_run`, default off) treats "no entry"
  as "never embedded". Do not give those entries a TTL again, or every bill untouched for 90 days would
  look unembedded and be re-embedded and re-paid for. `RedisStore.find_unrecorded_bill_versions` returns
  `None`, not a list, when Redis cannot answer: keep it that way, because an outage must never read as
  "nothing is embedded". A Redis flush still makes everything look unembedded (the cap bounds the
  cost); a durable record is the open design question on SYNC-95.
- **Orphan removal deletes vectors; keep its guards (SYNC-95).** `knowledge_base_embedding.delete_orphans`
  (off, literal `true` only) removes only vectors this path recorded, by exact id, for documents api-v3
  no longer lists for a bill. Do not widen it to a prefix or metadata delete, do not treat "listed but
  no text" as an orphan, and keep the per-run circuit breaker (`MAX_ORPHAN_DOCUMENTS_PER_RUN`): a
  systematic change in how api-v3 returns document ids would otherwise delete real vectors en masse. The
  budget is a hard cap (each bill gets only what is left of it), and each deletion re-reads the record and
  skips a document another writer changed.
- **Cache digests exclude timestamps.**- **The ledger pass replaces the watermark; it does not add a second one (SYNC-95 / OPEN-319).**
  `knowledge_base_embedding.ledger.max_bills_per_run` (> 0; ships 0) makes the hook compare api-v3's
  `GET /ddp/embedding/ledger` (per bill, the documents the embedder would write, each with the source
  row's `updated_at`) with this path's own Redis records, and read only bills that disagree: a document
  missing, a source row whose `updated_at` is not the one stamped on the record (`source_updated_at`), or
  (with `delete_orphans`) a recorded document the ledger no longer lists. It reads and writes no
  `ddp:kb_embed:since:*` key and ignores `reconcile`. `updated_at` only means "look again": `embed_bill`
  compares the text hash, so a bulk update of rows costs reads, not embeddings. Never copy a bill's ledger
  entry into the record without the text hash; the ledger says what should exist, only a hash says it is
  embedded. The ledger needs api-v3 OPEN-319 deployed on the read host; without it the run logs
  `knowledge_base_ledger_unavailable` and uses the watermark path. A bill whose every document vanished
  from the ledger is not on it, so its record is not found this way (a known gap, kept out of scope).
 `DocumentMetadata.to_dict()` stamps `created_at`/`updated_at`
  with "now"; hashing it raw makes every entity look changed on every run (found while building
  SYNC-91). The `embed_entity` digest covers content plus the rest of the metadata.
- **The cache race guard narrows a race; it does not close it.** `embed_bill` re-reads a document's
  cache entry right before writing it and skips one another writer changed; an unreadable cache is
  *undone*, never "raced". There is no atomic compare-and-set across Pinecone and Redis, by design;
  any residual mismatch heals on the next pass.
- **The yaml is ON since 2026-10-05; the environment is the real gate, per host.** `config/
  sync_schedule.yaml` is shared by every ddp-sync host and now has `openstates_archive.
  knowledge_base_embedding.enabled: true` (bill embedding) and `bill_search_refresh.enabled: true`
  (refresh of api-v3's `ddp_bill_search`; always the RDS-backed api-v3, never the Mac's local one). A host
  acts only if it also has the matching environment: the embedding hook needs
  `KNOWLEDGE_BASE_INDEX_NAME` (without it the hook logs `knowledge_base_embedding_enrolled_but_index_unset`
  and returns), the refresh needs `RDS_OPENSTATES_API_BASE` and its key. **Set the index name on exactly
  one host**: every host has its own Redis version cache, so a second host would embed the same changes
  again and pay twice. It is set only on the EC2 broker host; this Mac has it unset (checked 2026-10-05),
  so the shared file is inert here. Never set it on the votebot/ddp-api EC2 instance. The manual routes
  `/trigger/knowledge-base-backfill/{jurisdiction}` and `/trigger/knowledge-base-entities/organizations`
  still default to `dry_run=true`.

**State as of 2026-10-05 (from the EC2 host's operator notes in `ddp-broker-py`'s `notes/ops-handoff`;
re-check before relying on it).** The staged backfill is complete: all 21 stages (`current`,
`prior-sessions`, `history` for FL, US, VA, MI, WA, AZ, UT) are done with no failed bills, and
`ddp-knowledge-base` holds 426,166 vectors, exactly what the checkpoints recorded. **Not run:** the
backfill's `diffs` stage (keeping version-diff documents is still undecided, SYNC-94; **but the live hook
uses the default `EmbedScope`, which includes diffs, so once a host runs it, it writes `bill-version-diff`
documents for every bill it touches**) and organizations (the
ddp-broker-py Organization import, BROKER-144's data steps, has not run, so `/api/organizations/` is
empty and an organization run would embed nothing). Votes and legislator profiles are not embedded
(SYNC-94). api-v3 on the RDS-backed instance serves the OPEN-311 fields and the OPEN-317 XML-first
version pick; the Mac's local api-v3 is a separate deploy. SYNC-93's routing fix (2026-10-02) and SYNC-94's
removal of votes and legislators (2026-10-03) were deployed on the EC2 host. Whether a particular host is *running* the live hook
depends on it having pulled the 2026-10-05 yaml and recreated ddp-sync; verify on the host.

## The shared Redis is a single point of failure for several things at once

ddp-sync's Redis (`redis://localhost:6379/0`) is the same `ddp-agents-redis-1` container CAMS uses.
When it restarts, `/health` reports `redis: error`, ddp-sync logs `Redis is loading the dataset in
memory`, and everything that is built to fail soft does (lock renewals, LegBot task records, version
caches), but a long restart can let a run's overlap-lock lease lapse. Observed twice on 2026-09-30/10-01
(each reload took about 25 seconds). At that point the instance held about 8 GB across 518,649 keys,
nearly all `cams:state:*` (CAMS's own state), only 3,430 of them with an expiry, and `maxmemory` unset;
why the container keeps restarting is an open question, recorded in the `notes/ops-handoff` session
note (it is not ddp-sync's data, so not ddp-sync's to fix). Before concluding a pipeline "stopped",
check the Redis container first (`docker ps`, `docker logs ddp-agents-redis-1`).

## Dev/prod checkout discipline

`~/Developer/repos/ddp-sync` is **production** — the `com.ddp.ddp-sync` LaunchDaemon
(`/Library/LaunchDaemons/com.ddp.ddp-sync.plist`) runs `scripts/start-ddp-sync.sh` directly out
of that checkout, `RunAtLoad`+`KeepAlive`, with no separate dev instance. It can also carry real
in-progress uncommitted work on a feature branch at any time (confirmed 2026-08-02: it was
sitting on a feature branch with an uncommitted diff) — treat it the same way as
`ddp-open-states`'s production checkout: **do not edit files or switch branches there.**
Read-only operations (checking `git log`/`git status`, reading logs, checking which branch is
live) are fine.

**`~/Developer/repos/ddp-sync-dev`** is the isolated checkout for actual code changes — a plain
`git clone` of the same remote, created 2026-08-02 (OPEN-22) precisely because no such split
existed yet and the production checkout couldn't safely be used for development. Do all edits,
and run tests, there instead.

**Running tests:** this clone has no venv of its own. Reuse the production checkout's
(`~/Developer/repos/ddp-sync/.venv` — Python 3.12, pytest + ruff already installed) but override
`PYTHONPATH` to point at *this* clone's `src/`, e.g.:

```
cd ~/Developer/repos/ddp-sync-dev
PYTHONPATH="$PWD/src" ~/Developer/repos/ddp-sync/.venv/bin/python -m pytest tests/ -q
PYTHONPATH="$PWD/src" ~/Developer/repos/ddp-sync/.venv/bin/ruff check src/ tests/
```

`ddp_sync` is installed **editable**, pointing at the production checkout's `src/` — without the
`PYTHONPATH` override, you'd silently run tests against the live checkout's code instead of this
clone's.

**Run tests from a checkout or worktree that is NOT inside `~/Developer/repos/ddp-sync/` (SYNC-148).** `config._load_from_env()`
calls `load_dotenv()`, which walks up from the code's folder, so a worktree under `ddp-sync/.worktrees/` finds the production
checkout's real `.env` (a live alert route and tokens). `tests/conftest.py` now blocks that and fails any test that tries a real
alert post, but a worktree inside the production folder also shows about 28 spurious failures on `main` from the same `.env`.
On 2026-11-03 such a run sent two real false alerts ("scrape failed for va / mi") to #automation-errors. `ddp-sync-dev/` and a
worktree of it outside any repo folder are fine.

**Work developed here must land in production via a pull request** — same discipline as
`ddp-open-states`: branch, commit, push, open a PR against this repo's `main` on GitHub. Never
push directly to `main` or fast-forward-merge locally and push. After a PR merges, updating the
live checkout (`git checkout main && git pull origin main` in `~/Developer/repos/ddp-sync`) is a
separate, deliberate step — check `git status`/`git log` there first to confirm it's actually on
`main` with no uncommitted work before pulling.

## Writing BillArtifacts: two invariants that look like free improvements

Both of these were established by measurement against the dev broker
(2026-08-28, SYNC-42 and SYNC-43), and both look like obvious upgrades until
you check what they actually do.

**Leave `model_version` / `prompt_version` / `prompt_hash` unset.** `ddp-sync`
passes none of them at any call site today, and all 1,459 artifact rows in the
dev broker have them NULL. That is load-bearing, not an oversight. ddp-broker-py
resolves the row a write lands on with those fields in the key, so with them
NULL a regeneration or retry **updates the existing row**; populate any of them
and the same write **creates a parallel row** instead — leaving a `failed` row
and a `complete` row for the same version and artifact type with nothing to say
which is current. Demonstrated both ways inside a rolled-back transaction:
delta 0 rows with them NULL, +1 row and a duplicate group with
`prompt_version="v2"`. SYNC-42 (#85, merged) added a test in
`tests/test_broker_client.py` that scans `src/` and fails, naming file and
line, if anything starts populating them. Adding "proper provenance" is not a
free improvement — it silently
changes what a retry means, and retry semantics have to be decided first.

Worth knowing why the constraint does not save you: the
`unique_billartifact_generation` partial index includes both fields, and
Postgres treats NULLs as distinct, so **that index does not constrain these
rows at all**. What makes the NULL case work is an explicit both-NULL branch in
ddp-broker-py's `_existing_ai_row`. The safety is deliberate application code,
not the database.

**`review_status` is not a signal you can use, and `validation_notes` must not
be blanked.** `review_status` defaults to `pending_review` for every artifact
the broker stores (1,278 of 1,459 rows), and its write path deliberately
*resets* it to `pending_review` on every write, because an approval belongs to
specific text. So it does not discriminate — "list everything awaiting review"
returns nearly the whole table — and it is deliberately not caller-writable,
since a generating service must not be able to mark its own output approved.
Do not reach for it as a "this one needs a look" marker; that was SYNC-43's
original design and it could not have worked.

`validation_notes` is the discriminator instead (empty on all 1,459 rows), and
it is **editable by a human reviewer** in ddp-broker-py's admin Content
fieldset. So never write it unconditionally: sending `""` on every write lets
each regeneration silently erase a reviewer's own notes. Send the field only
when there is something to record. `ddp-broker-py` #363 (merged) is what makes
the field writable at all; SYNC-43 (`ddp-sync` #86, merged) establishes the
convention of a `source_support=inferred: ...` prefix there, queried with
`bill_version__session_code` — note `session_code` lives on `BillVersion`, not
`BillArtifact`, and the obvious spelling raises `FieldError`.

## A rejected BillArtifact is rewritten on the next run (SYNC-115, 2026-10-14)

Every "is this artifact already generated?" check used to count any row that is not `failed` as
present, so a row staff had rejected in the broker was skipped forever. They now share
`broker_client.artifact_counts_as_present(entry)`: only a row whose `review_status` is `rejected`
counts as missing. It is used in three places that must agree: the per-type gate in
`session_pipeline_runner._process_bill_inner`, `_changelog_fully_covered` (SYNC-45), and the
per-transition filter in `generate_and_store_bill_changelog` (SYNC-44). If you add a fourth coverage
check, use the same helper.

- **It applies to every bill artifact type, not just `bill_changelog`** (Ramon's decision). A row
  rejected on purpose is written again on the next run, for any jurisdiction (ConceptStatementSet has
  always behaved this way, SYNC-85). A rejection beats `failed`: it needs no `retry_failed`.
- **It needs ddp-broker-py's BROKER-217** (`/api/bill-artifacts/status/` reporting `review_status` in
  both shapes). A broker without it omits the field, which reads as "not rejected": exactly the old
  behaviour, silently. If rejected rows are still skipped after rejecting them, check that the
  production broker has BROKER-217 before looking anywhere else.
- **Why this is safe:** the broker's write path overwrites a rejected row in place, and queues a new
  pending revision beside an *approved* one instead of replacing it, so regenerating never destroys
  approved text. Production auto-approves new rows (`BILL_ARTIFACT_REQUIRE_REVIEW` off), so a rewritten
  row goes live immediately, and a rejected row is off the public site until it is rewritten.
- **The use case:** bulk-rejecting a known-bad set (Utah's redline-based changelogs, SYNC-111) and then
  running the normal pipeline with `bill_candidates` or a session scan. Do not delete rows for this
  (see "Writing BillArtifacts" above: leave `model_version`/`prompt_version`/`prompt_hash` unset so a
  rewrite lands on the same row).

**State and procedure as of 2026-10-14 (the Utah 2026 cleanup, SYNC-111; re-check before relying on it).**
BROKER-217 is deployed on the production broker (`643bd802`, 14:22 UTC) and a real status read shows
`review_status` in both shapes. Production runs `BILL_ARTIFACT_REQUIRE_REVIEW=false` and
`CONCEPT_STATEMENT_REQUIRE_REVIEW=false`. The production agent rejected all 1,567 Utah 2026
`bill_changelog` rows (311 bills; none deleted) and the Utah run was started from the Mac the same
evening: `/trigger/bill-artifact-generation`, `jurisdiction_iso2=ut`, `session_code=2026`,
`artifact_types=["bill_changelog"]`, no org research, no concept statements, `limit=null`.
- **Reject the whole set, not just the bad rows.** A first plan matched each stored changelog's
  (compared-against, new) version pair to what api-v3 returns now, but it matched by version note, so
  it could wrongly *keep* a bad row. Rejecting everything is simpler and has one count to check. The
  prod agent does it row by row with `.save()` (as the admin's `mark_rejected` does, not a queryset
  `.update()`), after a backup of each row's review fields and a one-row test.
- **A rewrite overwrites the row in place, so the old text is gone.** The backup restores only the
  review fields; the old wording survives only in the broker database's 7-day restore. Save any text
  you want to compare *before* the run.
- **To test one bill against the dev broker**, send `X-DDP-Environment: dev` to
  `/trigger/bill-artifact-generation` (it reads `ONDEMAND_BROKER_API_*_DEV`; without the header it uses
  the global `DDP_BROKER_API_BASE`, which is **production** in the Mac's `.env`: the last duplicate
  line wins). The dev broker is a copy of production data, so **reject that bill's rows in dev first**
  or the run skips them as present. A real run took 141 s for 5 changelogs (about 28 s each).
- **A rejected row that is not a real version pair stays rejected on purpose.** After the fixes, the
  "Comparison to ..." and "Amended Excerpts ..." documents are outside the diff lineage, so they get no
  transition and nothing rewrites their changelogs; they remain `rejected` and never show publicly.
- **The EC2-broker host's ddp-sync cannot read artifact status.** Its `DDP_BROKER_API_TOKEN` is the
  placeholder `public-endpoint-no-auth` (`infrastructure/docker-compose.prod.yml`), so a status read
  there returns 401. That host relays LegBot to the Mac and does not generate; it is on `b6d5efa`
  (2026-10-28: SYNC-130's FL change and the OPEN-330 drift check). Do not run bill artifact generation on it without fixing that first.
- **Known quality gaps in the rewritten text** (SYNC-117, not part of the cleanup): the closing "Key
  Policy Implications" paragraph can contradict the diff; a change can land under the wrong heading;
  date-only changes read as "None added, none removed". Separate and not Utah-specific:
  `recover_stale_legbot_dispatches` retries a recovered answer forever when the broker has no such bill
  (SYNC-116, seen as three refused `POST /api/bill-artifacts/` every 30 minutes).

**Outcome of that run (2026-10-15; the review-status count has not been done yet).** It started 19:21 UTC
on 10-14 and ended itself at 12:11 UTC on 10-15 (16.8 h, all 1,016 bills considered). Utah needs 2,041
changelogs on 761 bills, not the 1,567 that were rejected: the run also writes for bills that never had
one (444 new rows, `created=True`). It wrote 2,020. **Six bills are still short (21 changelogs):** HB 475
(the answer came back as a string, not a dict) and HB 68, SB 38, HB 474, HB 361, SB 41 (each hit the
10,000 s inference timeout, holding a worker about 2.8 h for nothing). Redo only those six with
`bill_candidates`; the timeouts are the biggest bills (4 to 14 versions) and may repeat.
- **Count progress from the log, not by guessing.** Log times are local (EDT). In `logs/ddp-sync.log`,
  count `BillArtifact written ... artifact_type=bill_changelog` after the `scraper_triggered_legbot_start`
  line, and compare per bill with `get_archived_version_transitions` (what api-v3 says each bill needs).
  The run's own end line is `scraper_triggered_legbot_complete`.
- **A scheduled US 119 scan shares the workers and is mostly skipping.** It checks all 19,643 bills in
  about 3.5 h but generates almost nothing (already covered), so MLX looks idle. Bills with no archived
  text yet show as "failed" in its counts (`session_pipeline_no_version_identity`); that is not a failure.
- **`LEGBOT_POLL_RETRY_MAX_ATTEMPTS=60` is set in the Mac's `.env`** (code default 5, 2 s apart): about two
  minutes of CAMS downtime no longer fails a bill. It is host config, not code, and a longer reload still
  falls through to the queue-wait and dispatch deadlines.

## No CI

None of `ddp-open-states`, `openstates-core`, `openstates-scrapers`, or `ddp-sync` have CI
configured — a PR's "tests pass" claim (including CodeBot's own PRs) is self-reported only.
Before merging anything, check out the actual branch in `ddp-sync-dev` (with its real
cross-repo/cross-branch dependencies checked out too, if any) and run the test suite yourself
rather than trusting the PR description.
