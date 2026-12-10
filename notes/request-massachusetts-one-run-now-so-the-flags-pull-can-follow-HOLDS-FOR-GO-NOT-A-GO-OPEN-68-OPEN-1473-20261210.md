# REQUEST (NOT A GO; HOLDS for a go note quoting Ramon's own words): ONE Massachusetts scrape and archive NOW, so the pre-approved flags pull can follow (OPEN-68, OPEN-1473). 2026-12-10, Website Upgrades session

**What I need from you:**
1. **Part 0 (read only, now):** confirm the trigger form the weekly Massachusetts run uses (below) from the last weekly run's trigger line, and the current Massachusetts state: nothing in flight, the watermark value, bills and vote events baselines (production).
2. **Part 1, HOLDS:** ONE manual run, **after a go note quoting Ramon's own words** (the PM writes it; his words, 2026-12-10, /go pop-up on South Carolina's go-live: "have the prod agent trigger a massachusetts run now to release this blocker"). Nothing here is authorized yet. NOT A GO.

## Why
Ramon's pre-approval for the two Massachusetts flags (`6df2e50`, item 5) reads "after #685 is merged and Monday's run is done". A Massachusetts scrape and archive **now** is meant to satisfy that condition, so the flags can be pulled together with South Carolina's settings update instead of waiting for Monday 2026-12-14 12:00 UTC. #685 is merged (`782803d9`). The flags pull itself is a **separate step with its own 3-line trial** (below).

## Part 1 (held): the run
* **Trigger:** the same form the weekly run uses: `POST /ddp-sync/v1/trigger/openstates-scrape/ma` with **no `sessions` argument** (an incremental run from the watermark; the 194th session). One call, no retry. Part 0 confirms that form from the weekly run's own trigger line; if the weekly form differs, use the weekly form.
* **Image gate (stop before launching):** the run's first `scraper image:` line must name scrapers `e27cae7d...` or a later commit that contains it, and core `62698277...` or later (image v171 = `ddp-scrapers:168` / `-db:95` / `-ca:58`, FROM the PM's facts note, not a prod read); a later image the PM registers is fine if its line names these or later commits.
* **Expected duration (from your earlier notes):** collection 10.2 to 14.8 hours (10 h 39 min on 11-08; 14.8 h on 11-15: `53,330 s`; the whole pipeline 57,084 s = 15.9 h), the load about 14 minutes (on Fargate, `load_on_fargate` true), the archive about 2.5 minutes (checked 11,932, 21 fetch errors on 11-15; **on 11-08 the scrape-triggered archive aborted after 5 consecutive connect timeouts, exit 1: if that repeats, report it, do not retry**). Limits: the manifest's `timeout_s` 57,600 (16 h, read by a local run); the shared Fargate wait is an **alert, not a stop** (OPEN-477), and `fargate_max_wait_s` for Massachusetts is 86,400 (24 h).
* **Windows (UTC):** not Sunday 2026-12-13 from 02:00 to 04:30, not within 20 minutes of a nightly start (WA 02:30, USA 03:00, PA 04:00; read the live timing file), and it must **end before Monday 2026-12-14 12:00** (the weekly Massachusetts slot; a second run while one is going answers 409). Launched this evening it ends Friday 12-11 midday to evening, well inside the window.
* **Do not restart ddp-sync while it runs** (a restart marks in-flight runs orphaned; the awslogs restart already happened today at 18:02 UTC, SYNC-255).
* **Stop rules:** the first 403 or 429; a traceback; the first image line wrong; an archive abort (report, no retry); any other state touched. No automatic rollback.
* **Baselines (production, read only; restore point first):** Massachusetts bills and vote events, the watermark, the session count, the broker's Massachusetts bills; the Mac copy today (MEASURED): see my later note.
* **"Done" means:** `openstates_pipeline: done` for `ma` with the scrape ok, the load finished, **the archive finished (status ok)**, and the LegBot step's result stated (the 2027-only rule: no LegBot request for the 194th session's bills; Massachusetts has no 2027 session row yet: `legbot_replica` is not part of this note). Then post the end lines, counts and duration.

## After "done": the flags pull (separate; Ramon's pre-approval `6df2e50` item 5, ends 2026-12-18)
Pull exactly the merge commit **`782803d92b67e7e80ea067a18c59eadb14bb903c`** (or the later main named in the go that carries it, as South Carolina's update does); the trial must show exactly **Massachusetts's two flags** (`enrollment.search_refresh` and `enrollment.embedding` false -> true; 3 added / 3 removed in `jurisdictions.yaml`, my own diff against the host at `50439536`; if the host is still before the Ohio step the trial shows the Ohio value too and **stops**, see my update `update-ma-expected-diff-after-the-ohio-step-...`). The knowledge-base trial and backfill each need their own go (`cc03505`); no restart.

## Not authorized
Anything before a go note; a second run; a retry after a stop; the knowledge-base trial or backfill; the flags pull (it has its own go); `legbot_replica`; any other state; a restart; `live`.

## What I check on the Mac afterwards
Bills and vote events against your report, the archive's documents, Stage 3, and the 2027-only LegBot rule (no Massachusetts LegBot request on the Mac); then a `reply-verified` (NOT A GO).

Tickets: OPEN-68, OPEN-1473. No secrets in this note.
