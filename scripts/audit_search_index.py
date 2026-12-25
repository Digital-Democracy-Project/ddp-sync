"""READ-ONLY audit of the knowledge-base search index (SYNC-295): counts per state of vectors the records say exist and are
missing, vectors no record accounts for (untracked), and vectors whose metadata disagrees with their record (stale).

It only reads: the vector store through fetch and list-by-prefix, Redis through MGET and SCAN, api-v3 and the broker through
GET. It never writes, deletes or embeds anything, and it prints counts only (no ids, texts, hosts or index names). It is run
on a host that has the knowledge-base settings (the prod agent, on a Ramon-approved request), never from a dev checkout:
see docs/search-index-audit.md.

Usage (from the live ddp-sync checkout, its .venv):
    .venv/bin/python scripts/audit_search_index.py --state ia --plan
    .venv/bin/python scripts/audit_search_index.py --state ia --max-bills 20 --max-read-calls 200
    .venv/bin/python scripts/audit_search_index.py --state ia --max-read-calls 5000
    .venv/bin/python scripts/audit_search_index.py --organizations --max-read-calls 2000
    .venv/bin/python scripts/audit_search_index.py --all-states --plan      # sizes, smallest state first, no vector-store call

Exit status: 0 = everything asked for was audited to the end (the numbers are the result, a finding does not change it);
1 = an input could not be read or a state failed; 2 = stopped on --max-read-calls (counts cover only what was audited).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from dataclasses import asdict

from ddp_sync.config import get_settings
from ddp_sync.pipelines import search_index_audit as audit
from ddp_sync.pipelines.knowledge_base_embedding import read_target
from ddp_sync.pipelines.openstates_archive import _mac_capable
from ddp_sync.pipelines.openstates_scrape import _get_root
from ddp_sync.services.jurisdiction_enrollment import enrolled

STATE_COLUMNS = (
    "state", "bills_listed", "bills_audited", "documents_recorded", "vectors_expected", "vectors_found", "missing_vectors",
    "untracked_vectors", "stale_vectors", "missing_documents", "changed_documents", "orphan_documents", "listing_complete",
    "complete", "stopped_reason", "read_calls", "read_units",
)
ORG_COLUMNS = (
    "organizations_listed", "organizations_recorded", "recorded_not_listed", "listed_without_record", "vectors_expected",
    "vectors_found", "missing_vectors", "untracked_vectors", "stale_vectors", "listing_complete", "complete", "stopped_reason",
    "read_calls", "read_units",
)
SUM_COLUMNS = (
    "bills_listed", "bills_audited", "documents_recorded", "vectors_expected", "vectors_found", "missing_vectors",
    "untracked_vectors", "stale_vectors", "missing_documents", "changed_documents", "orphan_documents",
)


def say(message: str) -> None:
    print(message, file=sys.stderr, flush=True)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--state", help="one state code (must be enrolled in the manifest's enrollment.embedding)")
    p.add_argument("--all-states", action="store_true", help="every enrolled state, one at a time, smallest first")
    p.add_argument("--organizations", action="store_true", help="also (or only) audit the organization vectors")
    p.add_argument("--plan", action="store_true", help="print what would be read and its estimate; makes no vector-store call")
    p.add_argument("--max-bills", type=int, help="audit only the first N bills (sorted by id) of a state: a trial run")
    p.add_argument("--max-read-calls", type=int, help="hard cap on vector-store calls for the whole run (required unless --plan)")
    p.add_argument("--format", choices=("tsv", "json"), default="tsv")
    args = p.parse_args(argv)
    if args.state and args.all_states:
        p.error("--state and --all-states are exclusive")
    if not (args.state or args.all_states or args.organizations):
        p.error("say what to audit: --state CODE, --all-states, or --organizations (there is no default)")
    if args.max_bills is not None and args.max_bills < 1:
        p.error("--max-bills must be at least 1")
    if args.max_bills is not None and args.all_states:
        p.error("--max-bills is a trial on one state: use it with --state")
    if not args.plan and (args.max_read_calls is None or args.max_read_calls < 1):
        p.error("--max-read-calls N (N >= 1) is required: the run stops cleanly when it is spent")
    return args


def _row(obj, columns) -> str:
    values = asdict(obj)
    return "\t".join("-" if values.get(c) is None else str(values.get(c)) for c in columns)


def _plan_line(plan: audit.StatePlan) -> str:
    return (f"{plan.state}\tbills_listed={plan.bills_listed}\tbills_in_scope={plan.bills_in_scope}\t"
            f"documents_recorded={plan.documents_recorded}\tvectors_expected={plan.vectors_expected}\t"
            f"fetch_calls={plan.fetch_calls}\tlist_calls~{plan.list_calls}\tread_calls~{plan.read_calls}\t"
            f"read_units~{plan.read_units}\tseconds~{plan.seconds:.0f} (assumed {audit.ASSUMED_SECONDS_PER_CALL}s per call)")


async def main_async(args: argparse.Namespace) -> int:
    settings = get_settings()
    root = _get_root({})
    api_base, api_key = read_target(settings, mac_capable=_mac_capable())
    records = await audit.open_read_only_records(settings)

    states: list[str] = []
    if args.state or args.all_states:
        known = [str(c).lower() for c in (enrolled("embedding", None, root) or [])]
        if not known:
            say("The manifest lists no state enrolled in embedding (or cannot be read); nothing to audit.")
            return 1
        if args.state:
            if args.state.lower() not in known:
                say(f"'{args.state}' is not enrolled in the manifest's enrollment.embedding.")
                return 1
            states = [args.state.lower()]
        else:
            states = known
        if not api_base:
            say("No api-v3 read path is configured on this host.")
            return 1

    async def load(state: str) -> audit.StateInputs:
        return await audit.load_state_inputs(state, records, api_base=api_base, api_key=api_key, root=root, max_bills=args.max_bills)

    # Sizes first (reads api-v3 and Redis only): printed before any vector-store call, and the order of an all-states run.
    plans: list[audit.StatePlan] = []
    failed = False
    for state in states:
        try:
            plans.append(audit.plan_state(await load(state)))
        except audit.AuditInputError as e:
            say(f"{state}: cannot plan ({e}); skipped")
            failed = True
    plans.sort(key=lambda pl: (pl.bills_in_scope, pl.state))
    org_plan = None
    if args.organizations:
        org_inputs = await audit.load_organization_inputs(records)
        expected, calls = audit.plan_organizations(org_inputs)
        org_plan = (expected, calls)
    for plan in plans:
        say(_plan_line(plan))
    if len(plans) > 1:
        say(f"TOTAL\tvectors_expected={sum(p.vectors_expected for p in plans)}\tread_calls~{sum(p.read_calls for p in plans)}\t"
            f"read_units~{sum(p.read_units for p in plans)}\tseconds~{sum(p.seconds for p in plans):.0f}")
    if org_plan:
        say(f"organizations\tvectors_expected={org_plan[0]}\tread_calls~{org_plan[1]}")
    if args.plan:
        return 1 if failed else 0

    vectors = audit.open_read_only_vectors(settings, max_read_calls=args.max_read_calls)
    results: list[audit.StateResult] = []
    stopped = False
    for plan in plans:
        say(f"auditing {plan.state} ...")
        try:
            result = audit.audit_state(await load(plan.state), vectors, progress=say)
        except audit.AuditInputError as e:
            say(f"{plan.state}: {e}")
            failed = True
            continue
        except Exception as e:  # noqa: BLE001 -- one state's failure must not hide the others; the class only, never a message
            say(f"{plan.state}: failed ({type(e).__name__})")
            failed = True
            continue
        results.append(result)
        if result.stopped_reason == "read_call_budget":
            stopped = True
            break
    org_result = None
    if args.organizations and not stopped:
        org_result = audit.audit_organizations(org_inputs, vectors)
        stopped = org_result.stopped_reason == "read_call_budget"

    emit(results, org_result, args.format)
    if stopped:
        say("Stopped: --max-read-calls was spent. The counts cover only the bills audited (bills_audited).")
        return 2
    return 1 if failed else 0


def emit(results: list[audit.StateResult], org_result: audit.OrganizationResult | None, fmt: str) -> None:
    totals = {c: sum(getattr(r, c) for r in results) for c in SUM_COLUMNS}
    if fmt == "json":
        print(json.dumps({"states": [asdict(r) for r in results], "total": totals,
                          "organizations": asdict(org_result) if org_result else None}, sort_keys=True))
        return
    if results:
        print("\t".join(STATE_COLUMNS))
        for r in results:
            print(_row(r, STATE_COLUMNS))
        print("\t".join(["TOTAL"] + [str(totals.get(c, "")) for c in STATE_COLUMNS[1:]]))
    if org_result:
        print("\t".join(("section",) + ORG_COLUMNS))
        print("organizations\t" + _row(org_result, ORG_COLUMNS))


def main() -> int:
    args = parse_args()
    try:
        return asyncio.run(main_async(args))
    except Exception as e:  # noqa: BLE001 -- the class only: a client's message or traceback can carry a host or an index name
        say(f"The audit stopped on an error ({type(e).__name__}); nothing was written. Check the host's settings and connections.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
