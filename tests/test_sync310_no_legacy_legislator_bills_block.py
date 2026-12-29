"""SYNC-310 (HOUSE-RULES rule 22): the dead legacy `legislator_bills` schedule block is gone.

It was `enabled: false`, "superseded by legislator_sync". scheduler.py still reads `legislator_bills` as a fallback, but only
when `legislator_sync` is empty (it is not), so deleting the block changes nothing; the scheduler code is not touched here.
`legislator_sync` itself is untouched.
"""
import yaml

from ddp_sync.scheduler import DEFAULT_CONFIG_PATH


def _cfg():
    return yaml.safe_load(DEFAULT_CONFIG_PATH.read_text())


def test_the_legacy_block_is_not_in_the_shared_schedule_file():
    assert "legislator_bills" not in _cfg()


def test_legislator_sync_is_unchanged_and_still_the_one_that_runs():
    leg = _cfg()["legislator_sync"]
    assert leg["enabled"] is True and leg["sync_time_utc"] == "06:00"
    assert leg["frequency"] == "weekly" and leg["sync_day"] == "sunday"
    assert leg["delay_between_legislators_ms"] == 500 and leg["max_legislators_per_run"] == 200

