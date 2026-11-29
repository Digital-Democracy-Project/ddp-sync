"""Fetch each sitting legislator's Wikipedia opening paragraph and (only with --send) post it to the broker (SYNC-144).

The same `run_wikipedia_descriptions_job` the monthly job runs. **A dry run is the default**: it lists the sitting legislators from
this host's api-v3, fetches each Wikipedia paragraph (at most 4 requests a second, backing off on a 429) and prints the counts
(found, no_link, not_an_article, empty, name_missing, unreachable, skipped); it sends nothing and alerts nobody. `--send` posts each
result to the broker named by DDP_BROKER_API_BASE / DDP_BROKER_API_TOKEN, so point those at dev first.

Usage (from the ddp-sync checkout, its .venv):
    .venv/bin/python scripts/wikipedia_descriptions.py --limit 20
    .venv/bin/python scripts/wikipedia_descriptions.py --jurisdictions wa,ut
    .venv/bin/python scripts/wikipedia_descriptions.py --send
"""

from __future__ import annotations

import argparse
import asyncio
import json

from ddp_sync.pipelines.wikipedia_descriptions import run_wikipedia_descriptions_job


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--send", action="store_true", help="post the results to the broker (default: a dry run, nothing sent)")
    parser.add_argument("--jurisdictions", default="", help="comma-separated codes, e.g. wa,ut,us (default: every state the manifest scrapes, plus us)")
    parser.add_argument("--limit", type=int, default=None, help="look at the first N legislators only")
    args = parser.parse_args()
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be 1 or more")
    codes = [c.strip() for c in args.jurisdictions.split(",") if c.strip()] or None
    report = asyncio.run(run_wikipedia_descriptions_job(
        {}, dry_run=not args.send, jurisdictions=codes, limit=args.limit, trigger="script"))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
