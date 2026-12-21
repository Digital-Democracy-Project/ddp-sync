# Watch-and-stop sheet: first LegBot walks of OH, NY and DC (NOT A GO, 2026-12-21)

For Ramon and the prod agent. This sheet starts nothing and asks for no production step. Ramon decided on 12-21 that `legbot_replica` goes true for OH, NY and DC now, with no wait for January and no spend line. The walks then start on their own, after the first archive of each state that follows the flip. Numbers below are estimates from the capacity note (read-only, 12-21): all three together about 226 h (342 h slow) of exclusive Mac model time; DC about 17-27 h, OH 26-40 h, NY 184-275 h; paid Claude about $165 likely, $545 worst. Each state's session ends 2026-12-31, so the sessions stay "open" (SYNC-243) until then.

Where: **Mac** = the Mac Studio, as `agentsmith` (Ramon or a session). **EC2** = the EC2 host (prod agent). The LegBot walks run on the Mac, so every command below runs on the Mac unless it says otherwise.

## 1. What to read while they walk

| What | Command or place | Where / who | What it tells you |
|---|---|---|---|
| ddp-sync's view | `ddp-sync status` (`--json` for fields) | Mac, anyone | First line `LegBot runs: not paused` / `PAUSING` / `PAUSED`; `Safe to restart: yes/no`; **Running now**: each run id (`legbot-session-...`), who started it, since when, `bills done/total: N generated, N skipped, N failed, N declined`, `on now:`; `HELD by ...` under a held run; locks; scheduled next; **Recently finished** (incl. `cancelled`, "stopped by a restart"); a background run shows `resumed N time(s) after a restart (counted C of 2; P while paused)` |
| CAMS view | `cams status` | Mac, anyone | `stage=ANALYZE (n of 3)` and how long it has been there; the **MLX workers** section (worker pids, any MLX call in flight, what held the workers last); who asked and which bill (AGENTS-268: `requested_by`, jurisdiction, `gov_id`, `run_id`); a queued task says how long it waited |
| Run totals | log lines `session_pipeline_run_end` (one per finished run) and `session_pipeline_bill_complete` (one per bill) | Mac log `logs/ddp-sync.log` today; after the next Mac ddp-sync restart, `logs/ddp-sync-app.log` (SYNC-283) | `run_end` fields: `bills_considered`, `bills_processed`, `bills_skipped_empty`, `artifacts_declined`, `artifacts_failed`, `bills_ensure_failed`, `truncated`, `duration_seconds` |
| MLX progress | CAMS log lines `mlx_artifact_started` / `mlx_artifact_complete` (AUDIT lines) | Mac `logs/cams-server.log` | A start with no complete for a long time is a stall (AGENTS-163: never say "progressing" from elapsed time; read this log) |
| Paid Claude, tokens | `logs/reasoning_audit.jsonl` in the CAMS checkout (one JSON line per LLM call: `timestamp`, `model_used`, `tokens_used`, `cache_creation_tokens`, `cache_read_tokens`, `model_variant`, `caller`, `question_type`) | Mac, read only | See the recipe below |
| Paid Claude, warning | CAMS log line `Cost limit approaching: $X / $5.00` | Mac `logs/cams-server.log` | A **warning only**, counts all Claude use (not just LegBot), stops nothing. Do not treat it as the walk's cost |
| Paid Claude, real bill | the Anthropic API-key usage page (cost is monitored at the API-key layer, not in code) | Ramon | The number that counts. Compare it with the figures below |

**Healthy:** 140-155 bills/h on the CAMS side (median 141 measured). Under about 100/h for 2 hours, or `artifacts_failed` rising, means look. Declines are normal (`bill_opposing_orgs` 66-69% decline).

**Spend recipe (an ESTIMATE, not an invoice).** The audit log stores one combined `tokens_used`, not input and output apart, so a dollar figure is a range: all tokens at $2/M (floor) to all at $10/M (ceiling); the capacity note used $2/M in and $10/M out. Set `START` to the UTC time the walk began (the `since` time in `ddp-sync status`):

```
cd <the CAMS checkout> && START=2026-12-22T00:00:00 python3 -c "import json,sys; t=0;n=0
for l in open('logs/reasoning_audit.jsonl'):
    try: r=json.loads(l)
    except ValueError: continue
    if r['timestamp']>=sys.argv[1] and r['model_used'].startswith('claude') and r.get('success'): t+=r['tokens_used']; n+=1
print(n,'claude calls',t,'tokens','floor \$%.0f'%(t*2e-6),'ceiling \$%.0f'%(t*10e-6))" "$START"
```

The log does not name the bill or state, so spend per state can only be read from a time window when one state runs alone; when two run together it is the sum. Compare the Anthropic usage page with the same window, and trust that page over this recipe.

**Figures to compare against (capacity-note estimates, latest-change changelogs only):** DC about $24 likely / $62 worst; OH $34 / $134; NY $104 / $348. **Trigger: if the accrued Claude spend for a state passes its worst-case figure, stop that state's walk (section 3) and tell Ramon.**

**Starvation of other LegBot work (Michigan and the weekly states).** The Mac's LegBot slots are one fair line (SYNC-185, `SESSION_PIPELINE_CONCURRENCY=2`): each running state gets an equal share and the total stays about 141 bills/h. So a run's rate is about 141 divided by the number of running states (three walks plus Michigan: about 35/h each). Another state's run is starved when its `done` count in `ddp-sync status` barely moves or its bills/h is under half of what the same state did before. Most weekly hand-offs are mostly skipped bills (thousands per hour) and are light; a state with real new bills shares the line.

## 2. The commands to pause or stop

| Command | Where / who | What it does | What it does not do |
|---|---|---|---|
| `ddp-sync pause --reason "<why>"` | Mac, Ramon or a session | Global: no new LegBot bill starts, in-flight bills finish, nothing is cancelled. Read `ddp-sync status` until it says PAUSED | Does not touch scrapes, scheduled jobs, the post-archive embedding hook or a staff single-bill run. Stays on across a ddp-sync restart (kept in Redis). One alert after `RUN_PAUSE_ALERT_AFTER_SECONDS` (7200) |
| `ddp-sync resume` | Mac, Ramon or a session | Lifts the global pause; waiting bills go on in the same process, same order | Does NOT release a run held with `--run` |
| `ddp-sync pause --run <run_id> --reason "<why>"` | Mac, Ramon or a session | SYNC-272: holds ONE run (the `legbot-session-...` id from `status`); its running bills finish, other runs go on, freed places go to the others. Use it to hold NY while DC, OH and Michigan go on | The plain `pause` still stops everything. A held run for days leaves the archive hook's follow-ups to re-run after it ends (the hook stops waiting after 6 h and alerts: harmless) |
| `ddp-sync resume --run <run_id>` | Mac | Lets that run go on in its normal turn | Needs the plain `resume` too if the global pause is on |
| `ddp-sync kill <run_id> --reason "<why>"` | Mac, Ramon (a session only when Ramon says so) | SYNC-268: ends that ONE run, with the pause on or off. Bills already finished keep their results, nothing is deleted. The run is `cancelled` (who, when, why), final: a restart does not start it again | A bill in flight is stopped with the run and its CAMS task goes on unattended. A later archive of a still-open session (until 12-31) can start a NEW run; to prevent that, use the manifest change below |
| `cams kill <id>` | Mac, Ramon or a session | Stops ONE stuck CAMS task (the 8-character stub from `cams status`); a LegBot task's MLX worker is retired (about 20 s to reload) | Not the same thing: it does not stop the run, which sends the next bill. Does not touch Jira |
| `legbot_replica: false` for the state in the manifest | Ramon decides; a production change | Stops NEW walks and hand-offs for that state | Does NOT stop a walk already running. Combine with `pause --run` or `kill` |
| `ddp-sync no-resume` (`--clear` to withdraw) | Mac, Ramon | Only when stopping on purpose: the next restart does not start the runs again | Not needed for a plain pause |

Pause and restart: a restart that happens while ddp-sync is paused does not count against a run's resume limit (SYNC-276; the limit `LEGBOT_SESSION_RESUME_MAX` stays 2); an unpaused restart counts.

**NEVER:**
- `cams reload`, or a ddp-sync restart, mid-walk. A reload cancels in-flight tasks with no status cleanup. The safe restart (`ddp-sync restart`) refuses while a walk is running; `--yes` only covers a run one resume short of its limit, never one already at it, and is Ramon's call.
- `pkill`, `killall` or `kill $(pgrep ...)` (binding rule AGENTS-278). `pgrep -lf` to look only.
- Kill an MLX worker by hand, or stop `limactl`, `colima` or the ssh masters. The MLX pool is shared with production LegBot; a worker is retired only by `cams kill <id>` or the supervisor's own timeout.
- Pause or restart from a guess. Read `ddp-sync status` first.

## 3. Stop rules for Ramon and the prod agent

1. **A different state's run is starved** (Michigan or a weekly state: its bills/h under half of normal for 2 hours, per the starvation note above). Hold the biggest walk: `ddp-sync pause --run <NY run id>`. Others speed up. Release with `ddp-sync resume --run <id>` when they finish.
2. **`artifacts_failed` rising** (in `status`'s `failed` count, or in a finished run's `run_end`). Read the CAMS log before acting. If it is one state's bills, `pause --run` that run; if it is across all, `ddp-sync pause` (global). Resume after the cause is fixed.
3. **Accrued Claude spend over a state's worst-case figure** (DC $62, OH $134, NY $348, from the Anthropic usage page for the window). Stop that state: `ddp-sync kill <run_id> --reason "spend over line"` and tell Ramon. If the same session must not restart, Ramon also sets `legbot_replica: false` for it.
4. **A CAMS or MLX stall:** `mlx_artifact_started` with no `mlx_artifact_complete` for a long time, or `cams status` showing the same call in flight for many minutes. Read `logs/cams-server.log` (AGENTS-163), then `ddp-sync pause` so nothing new queues behind it, and tell Ramon. A single stuck task: `cams kill <id>`. Do not reload CAMS.
5. **Rate under about 100 bills/h for 2 hours with no other cause:** `ddp-sync pause`, report, wait.
6. **Anything not listed:** `ddp-sync pause` is the safe default (nothing is lost, `resume` undoes it); `kill` is final for that run.

What resumes what: `ddp-sync resume` for a global pause; `resume --run <id>` for a held run; a killed run is final (a new walk starts only from a later archive of the open session, or a manual trigger).

## 4. What to report back (on `notes/ops-handoff`, after each state finishes)
For each of DC, OH and NY: the run id, start and end time, `bills_considered`, `bills_processed`, `bills_skipped_empty`, `artifacts_declined`, `artifacts_failed`, `bills_ensure_failed`, `truncated`, `duration_seconds`; the tokens from the recipe (floor and ceiling) and the Anthropic usage figure for that window; and any pause, hold or kill done, with the reason. Counts and setting names only.

## 5. The manual route stays open
`POST /trigger/bill-artifact-generation` with `limit` and `bill_candidates` (and `dry_run`) exists for a NY run in smaller steps. This sheet only states that it exists; it changes nothing Ramon decided.

## 6. Not authorized by this note
No manifest change, no ddp-sync restart, no `cams reload`, no scrape or archive trigger by the prod agent. The prod agent does not start walks: they start on their own after the flip. The prod agent may read, report, and (stop rules above) pause or hold on the Mac only if Ramon has given it that access; otherwise it tells Ramon.

## Not verified here
The real field names on a live `ddp-sync status` (read from `status_report.py`, not run); the audit-log `caller` value for ddp-sync calls; whether the daemon's `LOG_FILE` is on yet; the Anthropic usage page layout; no command was run against a service.
