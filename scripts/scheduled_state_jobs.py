#!/usr/bin/env python3
"""SYNC-223: which scrape jobs ddp-sync's scheduler would register, and which enrolled states it holds back, from THIS checkout's
sync_schedule.yaml and the jurisdiction manifest at OPENSTATES_ROOT. Read-only: it builds an in-memory scheduler and starts nothing.

Use it before and after a deploy that changes the schedule. "Before" is what the RUNNING service has (`curl -s localhost:<port>/schedule`,
its `openstates_scrape_<state>` job ids); "after" is this script's `scheduled` lines run on the new checkout, and the two sets must
differ only by the states you meant to hold. Exit status 1 when a state is held that is not named with --allow-held.

    OPENSTATES_ROOT=~/Developer/repos/ddp-open-states PYTHONPATH=src python3 scripts/scheduled_state_jobs.py [--allow-held ar de oh tx]
"""

from __future__ import annotations

import argparse
import sys
from unittest.mock import MagicMock


def report(allow_held: tuple[str, ...] = ()) -> tuple[list[str], list[str]]:
    """(lines, unexpected held states). Lines: `scheduled <state> <day> <hh:mm>` and `held <state> <reason>`."""
    from ddp_sync.pipelines.openstates_scrape import (
        enrolled_scrape_states,
        scheduled_start_refusal,
    )
    from ddp_sync.scheduler import DEFAULT_CONFIG_PATH, UpdateScheduler

    settings = MagicMock()
    settings.sync_interval_minutes = 30
    sched = UpdateScheduler(settings=settings, config_path=DEFAULT_CONFIG_PATH)
    sched._register_openstates_scrape_jobs(None)
    config = sched._sync_config["openstates_scrape"]
    lines, unexpected = [], []
    for job in sorted(sched.scheduler.get_jobs(), key=lambda j: j.id):
        if job.id.startswith("openstates_scrape_"):
            f = {x.name: str(x) for x in job.trigger.fields}
            lines.append(f"scheduled {job.id.removeprefix('openstates_scrape_')} {f['day_of_week']} {int(f['hour']):02d}:{int(f['minute']):02d}")
    for state in sorted(enrolled_scrape_states(config) or []):
        why = scheduled_start_refusal(config, state)
        if why:
            lines.append(f"held {state} {why}")
            if state not in allow_held:
                unexpected.append(state)
    return lines, unexpected


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--allow-held", nargs="*", default=[], metavar="STATE", help="states that are meant to be held (no timing entry yet)")
    args = parser.parse_args(argv)
    lines, unexpected = report(tuple(args.allow_held))
    print("\n".join(lines))
    print(f"{sum(1 for x in lines if x.startswith('scheduled'))} scheduled, {sum(1 for x in lines if x.startswith('held'))} held")
    if unexpected:
        print(f"ERROR: held but not allowed: {unexpected}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
