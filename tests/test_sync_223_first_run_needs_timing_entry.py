"""SYNC-223: a state at status `scraping` is started by the scheduler only with an explicit `openstates_scrape.timing` entry.

Before this, any enrolled state with no timing entry ran the weekly default (Sunday 02:00 UTC), so a state just moved to
`scraping` (Alaska) would start its first full run with nobody having chosen the time; the only guard was the no-legislators
refusal (SYNC-147). Live states without an entry keep running on the default, a manual trigger is never affected, and nothing that
runs today is removed. A temp manifest stands in for ddp-open-states; the REAL sync_schedule.yaml supplies the timing entries.
"""

from __future__ import annotations

import inspect
from unittest.mock import MagicMock

import pytest
import yaml

from ddp_sync.api.routes import triggers
from ddp_sync.pipelines import openstates_scrape as scrape
from ddp_sync.scheduler import DEFAULT_CONFIG_PATH, UpdateScheduler
from ddp_sync.services import jurisdiction_enrollment as je

REAL = yaml.safe_load(DEFAULT_CONFIG_PATH.read_text())["openstates_scrape"]


def _entry(status):
    return {"status": status, "archive": {"enabled": True, "scheduled": True}, "enrollment": {"cloud_path": True}}


def _manifest(tmp_path, monkeypatch, **statuses):
    je._cache.clear()
    je._logged.clear()
    monkeypatch.delenv(je.MODE_ENV, raising=False)
    (tmp_path / "jurisdictions.yaml").write_text(yaml.safe_dump({code: _entry(s) for code, s in statuses.items()}))
    monkeypatch.setenv("OPENSTATES_ROOT", str(tmp_path))


def _scheduler() -> UpdateScheduler:
    settings = MagicMock()
    settings.sync_interval_minutes = 30
    sched = UpdateScheduler(settings=settings, config_path=DEFAULT_CONFIG_PATH)
    sched._register_openstates_scrape_jobs(None)
    return sched


def _job_ids(sched):
    return {j.id for j in sched.scheduler.get_jobs() if j.id.startswith("openstates_scrape_")}


def test_a_scraping_state_with_no_timing_entry_is_not_scheduled(tmp_path, monkeypatch):
    _manifest(tmp_path, monkeypatch, zz="scraping")
    assert "zz" not in REAL["timing"]
    assert _job_ids(_scheduler()) == set()


# va, not ma: ma is held on purpose by `scheduled_skip` (test_sync_172_scheduled_skip.py)
def test_a_scraping_state_with_an_explicit_timing_entry_is_scheduled_on_it(tmp_path, monkeypatch):
    assert "va" in REAL["timing"]
    _manifest(tmp_path, monkeypatch, va="scraping")
    sched = _scheduler()
    assert _job_ids(sched) == {"openstates_scrape_va"}
    f = {x.name: str(x) for x in sched.scheduler.get_job("openstates_scrape_va").trigger.fields}
    assert (f["day_of_week"], f["hour"], f["minute"]) == ("tue", "12", "0")  # its own entry, not the default


def test_a_live_state_with_no_timing_entry_still_runs_on_the_default(tmp_path, monkeypatch):
    _manifest(tmp_path, monkeypatch, zz="live")
    sched = _scheduler()
    assert _job_ids(sched) == {"openstates_scrape_zz"}
    f = {x.name: str(x) for x in sched.scheduler.get_job("openstates_scrape_zz").trigger.fields}
    assert (f["day_of_week"], f["hour"], f["minute"]) == ("sun", "2", "0")  # Sunday 02:00 UTC, unchanged


@pytest.mark.parametrize("status, scheduled", [
    ("scraping", False),  # held until a timing entry exists
    ("live", True),
    ("validating", True),  # not judged here: only `scraping` is held, so nothing that runs today can be removed
    ("archived", True),
    ("probing", False),  # never scraped at all (SYNC-152's enrollment)
    ("paused", False),
])
def test_each_status_with_no_timing_entry(tmp_path, monkeypatch, status, scheduled):
    _manifest(tmp_path, monkeypatch, zz=status)
    assert ("openstates_scrape_zz" in _job_ids(_scheduler())) is scheduled


def test_an_empty_timing_entry_is_not_an_approval(tmp_path, monkeypatch):
    _manifest(tmp_path, monkeypatch, zz="scraping")
    assert scrape.scheduled_start_refusal({**REAL, "timing": {**REAL["timing"], "zz": {}}}, "zz") is not None
    assert scrape.scheduled_start_refusal({**REAL, "timing": {**REAL["timing"], "zz": None}}, "zz") is not None
    assert scrape.scheduled_start_refusal({**REAL, "timing": {**REAL["timing"], "zz": {"floor": "weekly"}}}, "zz") is None


def test_the_refusal_says_why_in_one_line(tmp_path, monkeypatch):
    _manifest(tmp_path, monkeypatch, zz="scraping")
    why = scrape.scheduled_start_refusal(REAL, "zz")
    assert "\n" not in why and "zz" in why and "scraping" in why and "timing entry" in why and "SYNC-223" in why


def test_a_job_the_state_already_had_is_removed_when_its_entry_is_gone(tmp_path, monkeypatch):
    """Re-registration (cadence review) drops a held state's old job, as for a state that left the scrape list."""
    _manifest(tmp_path, monkeypatch, va="scraping")
    sched = _scheduler()
    assert "openstates_scrape_va" in _job_ids(sched)
    sched._sync_config["openstates_scrape"]["timing"].pop("va")
    sched._register_openstates_scrape_jobs(None)
    assert "openstates_scrape_va" not in _job_ids(sched)


def test_the_federal_state_is_read_by_its_manifest_code(tmp_path, monkeypatch):
    """`usa` in sync_schedule.yaml is `us` in the manifest."""
    _manifest(tmp_path, monkeypatch, us="scraping")
    assert "usa" in REAL["timing"] and scrape.scheduled_start_refusal(REAL, "usa") is None
    assert scrape.scheduled_start_refusal({**REAL, "timing": {}}, "usa") is not None


def test_an_unreadable_manifest_or_an_unknown_state_is_never_held(tmp_path, monkeypatch):
    je._cache.clear()
    je._logged.clear()
    monkeypatch.setenv("OPENSTATES_ROOT", str(tmp_path))  # no jurisdictions.yaml at all
    assert scrape.scheduled_start_refusal(REAL, "zz") is None
    _manifest(tmp_path, monkeypatch, other="scraping")
    assert scrape.scheduled_start_refusal(REAL, "zz") is None  # not in the manifest


def test_every_state_the_real_file_times_is_unchanged_when_it_is_scraping_or_live(tmp_path, monkeypatch):
    """The real timing entries are approvals: none of them is held, whichever of the two statuses it is at."""
    for status in ("scraping", "live"):
        _manifest(tmp_path, monkeypatch, **{("us" if j == "usa" else j): status for j in REAL["timing"]})
        # except a state a person holds on purpose with `scheduled_skip` (test_sync_172_scheduled_skip.py)
        assert _job_ids(_scheduler()) == {f"openstates_scrape_{j}" for j in REAL["timing"] if not scrape.scheduled_skip_reason(REAL, j)}


def test_the_manual_trigger_and_the_run_funnel_do_not_use_this_gate():
    """A person choosing to run a state is the approval: only the scheduler's registration reads scheduled_start_refusal."""
    assert "scheduled_start_refusal" not in inspect.getsource(triggers)
    assert "scheduled_start_refusal" not in inspect.getsource(scrape.run_state_pipeline)
    assert "scheduled_start_refusal" not in inspect.getsource(scrape._run_scrape_impl)
