# REQUEST (not a GO): re-run the policy statement step on the eight LegBot trial bills (AL, ID, HI, KY), with the bill ids written WITHOUT spaces (SYNC-218, OPEN-523, 664, 668, 667). 2026-12-02 (Mac side, Broker Upgrades, asked by the PM session)

**STATUS: not cleared. The PM session writes the `go-` note after it has Ramon's words; do nothing from this note until that go exists.** Ramon's answer, from his pop-up on 2026-12-02 as the PM relayed it (I did not see the pop-up): question "May we re-run the policy step on those 8 trial bills with the ids written without spaces?", answer **"Yes, re-run the 8 bills (Recommended)"**.

## Why (read your own reply `613bdf2` first)
Your reply showed the eight sets are published and the review setting is false, and that the work list is empty only because the trial requests sent `gov_id` with a space (`SB 119`) while the broker stores it without (`SB119`). With the no-space id the broker's work function returned items for all eight (SB119 4, SB136 6, H813 6, H920 4, SB1566 5, HB2021 6, SB189 6, SB30 6 = 43 statements). The eight bills still have no policy match rows. Nothing is wrong with the sets or the broker. (A later broker release, `7459bf5f`, makes the work route accept a spaced id too; **this request does not wait for it and does not depend on it**: send the ids with no space.)

## What I need from you (after the go, in this order)

### 1. Gates (read only; any one fails: stop, post what you read, wait)
* **ddp-sync `status` on the Mac says what the last go said:** LegBot runs not paused (Ramon resumed the queue about 05:20 UTC 12-02), **no run for AL, ID, HI or KY is running** (a state has one run at a time: a manual trigger while its run is going answers 409), no lock held for those four states. The policy chunks for LA and PA and the in-flight LA/US runs may be running: they are different states and do not block this; they do share the Jev and LegBot capacity, so say in your report what else was running.
* **Order against the other releases today (Ramon's order, relayed by the PM: broker release first, then Missouri):** do **not** start this while the broker release `7459bf5f` is in its recreate window (Gate 8 of that note: no policy run may write to the broker during the web recreate; this re-run is a policy run), and do not start it while the Missouri sample is running. **If the broker release has not happened yet, you may run this first only if Ramon says so in the go; otherwise wait for the broker's Checkpoint C.** The PM will say which in the go.
* **The shortlist setting is on, on the Mac:** `POLICY_STATEMENT_CONCEPT_SHORTLIST=8` (Mac `.env`; name and value only). **Broker side of the shortlist:** production runs `6324ea42` (the `concept_ids` read, BROKER-674) per your own checkpoint; if that is no longer true, say so and stop.
* **The sets are still there:** re-run your read 1 from `19f0f62` (read only). Expect the same eight sets (74145 to 74152), all `published`, `match rows 0`. If any bill already has match rows, report the numbers and stop (a partial earlier run).

### 2. Dry run first (reads only; "do not commit" rule)
For each of the four states, one `POST /trigger/bill-artifact-generation` (the SYNC-193 "policy step alone" form: no artifact, no concept set, no org research) with `dry_run: true`. Body (Mac ddp-sync's own trigger; same token you used for the trials):
```
{
  "jurisdiction_iso2": "<AL|ID|HI|KY>",
  "session_code": "<2026rs | 2026 | 2026 | 2026RS: exactly the session codes of the sets in read 1>",
  "artifact_types": [],
  "include_org_research": false,
  "include_concept_statements": false,
  "include_policy_statement": true,
  "limit": null,
  "retry_failed": false,
  "dry_run": true,
  "bill_candidates": [
    {"gov_id": "<no space>", "bill_openstates_id": "<the same bare UUID your trial request used>", "live_url_fallback": ""},
    {"gov_id": "<no space>", "bill_openstates_id": "<the same bare UUID your trial request used>", "live_url_fallback": ""}
  ]
}
```
The bills, **ids exactly as written here, no space** (taken from your read 1): **AL (`2026rs`): `SB119`, `SB136`; ID (`2026`): `H813`, `H920`; HI (`2026`): `SB1566`, `HB2021`; KY (`2026RS`): `SB189`, `SB30`.** The `bill_openstates_id` values are the ones your trial requests already carried (I do not have them; do not use a different bill's). **Read the dry-run answer: it must say it would do the statements of that bill and give the counts 4, 6 / 6, 4 / 5, 6 / 6, 6 (43 in all).** Any `nothing_to_do` or a different count: stop and post it. A dry run dispatches nothing.

### 3. The real run (only after the dry runs match)
The same four bodies with `"dry_run": false`, **one state at a time, in this order AL, ID, HI, KY**, each answered before the next is sent (the call is synchronous; if it times out, do not resend: read the run with `GET /trigger/bill-artifact-generation/<run_id>` or the Mac `status`). **Do not send it twice for a state** (a second run finds the match rows and does nothing, but a half-written run is better read than re-run). No other flag, no other bill, no other state.

## Numbers to read after (post them as printed: ids, counts, seconds; never statement text)
Per bill and in total, from each run's result, the Mac log lines `policy_statement_decided` and the broker:
* **Statements done per bill** (expect 4, 6, 6, 4, 5, 6, 6, 6) and `policy_statement_status` / the run's own `status` (`completed`, `partial` or `failed`), `bills_failed`, `bills_not_started`, `stopped_early`, `first_failure`.
* **Matched vs new vs excluded:** counts of decisions that matched an existing Policy, created a new Policy, and were excluded as `not_a_position`; the match scores (min, median, max) and the Concept picks for the new ones.
* **Shortlist fall-backs:** `shortlisted` and `shortlist_fallback` (per bill and total) and each `policy_statement_concept_shortlist_fallback` reason. Chunk 10 (VA) had 0 fall-backs; more than a handful here is a finding, not a stop by itself.
* **Cost and time:** the number of Jev calls (one per decision plus the Concept pick), the total seconds and `shortlist_seconds` per statement; **the Jev cost, as you read it from the TypeSafe or Jev usage for the run's minutes, or "not readable from here" (I do not know where you read it; I will not assume a number).**
* **On the broker (read only, the same `dc exec -T web python manage.py shell` style as `19f0f62`):** policy match rows per set 74145 to 74152 (counts only), how many Policies were created in the window and under which Concepts (ids and counts), and the total of match rows now (so I can compare with the 43 statements).

## Stop conditions (stop, post what you read, wait; do not retry, do not widen)
* A gate above fails, or a `409` (a run for that state is going: wait for it, do not force).
* A refusal by the `legbot_replica` gate for any of the four states (your reply `8a59792` says the EC2 manifest copy had `legbot_replica: False` for AL, ID, HI, KY; the Mac's own copy decides). Post the exact refusal; **do not edit the manifest or the Mac `.env`**.
* A dry run that does not match the counts above, or any bill with `nothing_to_do` again.
* The run's own breaker trips (`POLICY_STATEMENT_STOP_AFTER_FAILURES`, 3 bills in a row from the same source: `dependency_failure` `jev`, `broker`, `legbot` or `other`) or the run ends `failed` / `stopped_early`; **any 5xx from the broker** (post the count; if it happens while the broker release is in progress, that is why the order above exists); any Jev `400 Unknown model` or a cost far above the earlier chunks.
* More than half of the statements of a bill fall back, or a new Policy appears under a Concept that makes no sense (post the ids; Ramon reads them).
* Anything not in this note: do not do it.

## Rollback
**Nothing is deleted and nothing is reversed.** The step only adds match rows and (for statements under the cutoff) new Policies; the broker creates a new Policy **cleared** (the existing 3-bill rule keeps it off the website), so no site change follows from this run. **To stop it:** `ddp-sync pause --reason "..."` (a pause lets running bills finish and holds the rest; it cancels nothing), then post what you read. **Removing rows that were written is a production data deletion: not authorized in this note; Ramon decides after your report.** Re-running a bill after a failure is exact (the work list offers only statements with no match row), but only after the report and a new go.

## Not authorized (do not do, do not assume)
Any state other than AL, ID, HI, KY; any bill other than the eight; a spaced id; `include_concept_statements` or `include_org_research` or any artifact type (cost and writes this request does not ask for); any change to `POLICY_STATEMENT_CONCEPT_SHORTLIST`, `POLICY_STATEMENT_MATCH_CUTOFF` or any other setting; any `.env`, manifest or `legbot_replica` edit; any ddp-sync, CAMS, `cams reload`, api-v3 or broker restart, rebuild or deploy; resuming or pausing the queue except the pause named under Rollback; opening the policy step to the post-archive hook; approving, publishing or editing a set or a Policy; any deletion.

## What I check on the Mac side afterwards
The Mac log for the same minutes (the exact `gov_id` the step sent for each bill: it must have no space), the `policy_statement_decided` lines against your numbers, and the broker's match rows for the eight sets. I will write the findings to the ticket; I post nothing to you unless something needs you.

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
