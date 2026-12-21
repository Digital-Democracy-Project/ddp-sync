"""SYNC-223 deploy prerequisite: every state at `scraping` today has its explicit timing entry, and the before/after report works.

The entries are the approval the new scheduler gate asks for; each is kept on Sunday 02:00 UTC, the day and hour the default gave them,
so nothing moves. The guard reads the REAL manifest checkout (OPENSTATES_ROOT or ddp-sync's default root) and skips without one.
"""

from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

import pytest
import yaml

from ddp_sync.pipelines import openstates_scrape as scrape
from ddp_sync.scheduler import DEFAULT_CONFIG_PATH
from ddp_sync.services import jurisdiction_enrollment as je

REAL = yaml.safe_load(DEFAULT_CONFIG_PATH.read_text())["openstates_scrape"]
SCRAPING_ON_2026_12_03 = ["ak", "ga", "ia", "md", "mn", "mt", "nv", "ok", "sd"]
NEWLY_APPROVED = ["ak", "ia", "md", "mn", "mt", "ok", "sd"]  # ga and nv already had theirs
RUNNING_ON_2026_12_03 = ["fl", "wa", "usa", "pa", "ma", "va", "ut", "az", "nc", "la", "ne", "al", "ga", "nv", "or", "mi", *NEWLY_APPROVED]

_SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "scheduled_state_jobs.py"
_spec = importlib.util.spec_from_file_location("scheduled_state_jobs", _SCRIPT)
job_report = importlib.util.module_from_spec(_spec)
sys.modules["scheduled_state_jobs"] = job_report
_spec.loader.exec_module(job_report)


def test_every_state_at_scraping_on_2026_12_03_has_an_explicit_entry():
    assert [s for s in SCRAPING_ON_2026_12_03 if not REAL["timing"].get(s)] == []


def test_the_new_entries_are_explicit_weekly_approvals():
    """SYNC-223 kept them on Sunday 02:00. The SYNC-172 follow-up (2026-12-15) moved all but the ending-2026 LegBot states
    off Sunday; each is still an explicit weekly entry (the approval the gate asks for). Which day is test_sync_172's."""
    for state in NEWLY_APPROVED:
        assert REAL["timing"][state]["floor"] == "weekly", state
        if not scrape.scheduled_skip_reason(REAL, state):  # an on-purpose hold is not a missing approval
            assert scrape.scheduled_start_refusal(REAL, state) is None, state
    assert REAL["timing"]["dc"] == {"floor": "weekly", "day": "sunday", "start_utc": "02:00"}  # kept on Sunday: LegBot, ends 2026-12-31


def test_a_state_with_an_entry_that_is_still_probing_is_not_scheduled(tmp_path, monkeypatch):
    """SYNC-231: a timing entry alone schedules nothing; the manifest's `scraping` status does (WHO is the manifest's)."""
    not_yet = [s for s in REAL["timing"] if s not in RUNNING_ON_2026_12_03]
    _manifest(tmp_path, monkeypatch, **{s: "probing" for s in not_yet})
    lines, unexpected = job_report.report()
    assert not any(x.startswith("scheduled ") and x.split()[1] in not_yet for x in lines)
    assert unexpected == []


def test_the_real_manifest_checkout_has_no_scraping_state_without_an_entry():
    root = os.environ.get("OPENSTATES_ROOT") or je.default_root()
    if not os.path.exists(os.path.join(root, "jurisdictions.yaml")):
        pytest.skip("set OPENSTATES_ROOT to a ddp-open-states checkout to run this")
    je._cache.clear()
    manifest = yaml.safe_load(Path(root, "jurisdictions.yaml").read_text())
    held = [c for c, e in manifest.items() if isinstance(e, dict) and e.get("status") == "scraping"
            and scrape.scheduled_start_refusal(REAL, "usa" if c == "us" else c)]
    assert held == [], f"these states are at scraping with no timing entry and would stop being scheduled: {held}"


def _manifest(tmp_path, monkeypatch, **statuses):
    je._cache.clear()
    je._logged.clear()
    monkeypatch.delenv(je.MODE_ENV, raising=False)
    entry = lambda s: {"status": s, "archive": {"enabled": True}, "enrollment": {"cloud_path": True}}
    (tmp_path / "jurisdictions.yaml").write_text(yaml.safe_dump({c: entry(s) for c, s in statuses.items()}))
    monkeypatch.setenv("OPENSTATES_ROOT", str(tmp_path))


def test_the_report_lists_scheduled_states_and_names_a_held_one(tmp_path, monkeypatch):
    _manifest(tmp_path, monkeypatch, dc="scraping", zz="scraping", wa="live")
    lines, unexpected = job_report.report()
    assert "scheduled dc sun 02:00" in lines and "scheduled wa * 02:30" in lines
    assert any(x.startswith("held zz ") and "SYNC-223" in x for x in lines)
    assert unexpected == ["zz"]
    assert not any(x.startswith("scheduled zz") for x in lines)


def test_the_report_exits_non_zero_for_an_unexpected_held_state_and_zero_when_it_is_allowed(tmp_path, monkeypatch, capsys):
    _manifest(tmp_path, monkeypatch, dc="scraping", zz="scraping")
    assert job_report.main([]) == 1
    assert job_report.main(["--allow-held", "zz"]) == 0
    assert "held zz" in capsys.readouterr().out
