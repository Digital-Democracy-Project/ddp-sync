"""SYNC-228: a state's own load time limit, the manifest's optional `scrape.load_timeout_s`, read at LOAD time.

One global `cloud_path.fargate.load_timeout_seconds` (7200) used to bound every load, and a resumed run replays the fargate_cfg it
persisted at launch, so a yaml change could never reach a run already in flight. The manifest is re-read by file time and the loader
reads the state's value when the load starts, so a value set while a collect is running applies to its load (after one restart onto
this code). A state with no value is byte for byte today's behaviour.
"""

from __future__ import annotations

import os
from unittest.mock import MagicMock, patch

import pytest

from ddp_sync.pipelines import cloud_scrape_trigger as cst
from ddp_sync.services import jurisdiction_enrollment as je
from tests import sync157_manifest


def _root(tmp_path, monkeypatch, **changes):
    return sync157_manifest.use(tmp_path, monkeypatch, **changes)


def test_the_manifest_value_is_read_per_state(tmp_path, monkeypatch):
    root = _root(tmp_path, monkeypatch, **{"al.scrape.load_timeout_s": 28800})
    assert cst.state_load_timeout_s("al", root) == 28800
    assert cst.state_load_timeout_s("az", root) is None  # a state with no value
    assert cst.state_load_timeout_s("zz", root) is None  # a state not in the manifest


@pytest.mark.parametrize("bad", [0, -5, "28800", True, 1.5, [], 7 * 24 * 3600 + 1, 10**30])
def test_a_value_that_is_not_a_positive_whole_number_is_ignored(tmp_path, monkeypatch, bad):
    root = _root(tmp_path, monkeypatch, **{"al.scrape.load_timeout_s": bad})
    assert cst.state_load_timeout_s("al", root) is None


def test_the_largest_accepted_limit_is_seven_days(tmp_path, monkeypatch):
    root = _root(tmp_path, monkeypatch, **{"al.scrape.load_timeout_s": 7 * 24 * 3600, "az.scrape.load_timeout_s": 1})
    assert cst.state_load_timeout_s("al", root) == 604800
    assert cst.state_load_timeout_s("az", root) == 1  # a short limit is the operator's choice (the validator accepts it too)


def test_an_out_of_range_value_falls_back_to_the_shared_limit_on_both_load_paths(tmp_path, monkeypatch):
    root = _root(tmp_path, monkeypatch, **{"al.scrape.load_timeout_s": 10**30})
    cfg = {"load_timeout_seconds": 7200, "memory_prefix": "prod"}
    assert cst._load_timeout_s("al", root, cfg) == 7200
    assert _local_load(root, "al", cfg) == [7200]


def test_the_limit_is_the_states_own_else_the_shared_else_two_hours(tmp_path, monkeypatch):
    root = _root(tmp_path, monkeypatch, **{"al.scrape.load_timeout_s": 28800})
    assert cst._load_timeout_s("al", root, {"load_timeout_seconds": 7200}) == 28800
    assert cst._load_timeout_s("az", root, {"load_timeout_seconds": 7200}) == 7200
    assert cst._load_timeout_s("az", root, {}) == cst._DEFAULT_LOAD_TIMEOUT_S == 7200
    assert cst._load_timeout_s("al", None, {"load_timeout_seconds": 600}) == 600  # no root to read: the shared one


class _Runner:
    def __init__(self):
        self.timeouts = []

    def factory(self, load_timeout_s):
        self.timeouts.append(load_timeout_s)
        return lambda cmd, env: MagicMock(returncode=0, stderr=b"")


def _local_load(root, code, fargate_cfg, **kw):
    spy = _Runner()
    with patch.object(cst, "_default_subprocess_runner", spy.factory), patch.object(
            cst, "resolve_rds_database_url", return_value=("postgresql://x", "")):
        ok, detail = cst._run_load(code, "session=2026", f"{code}-run1", root, fargate_cfg, None, **kw)
    assert ok, detail
    return spy.timeouts


def test_the_local_loader_child_gets_the_states_limit(tmp_path, monkeypatch):
    root = _root(tmp_path, monkeypatch, **{"al.scrape.load_timeout_s": 28800})
    cfg = {"load_timeout_seconds": 7200, "memory_prefix": "prod"}
    assert _local_load(root, "al", cfg) == [28800]
    assert _local_load(root, "az", cfg) == [7200]  # no value: today's behaviour exactly


def test_a_resumed_run_reads_the_limit_when_its_load_starts_not_the_persisted_launch_config(tmp_path, monkeypatch):
    """The persisted record carries the launch-time 7200; the value set in the manifest afterwards still applies."""
    root = _root(tmp_path, monkeypatch)
    persisted_at_launch = {"load_timeout_seconds": 7200, "memory_prefix": "prod"}
    # the manifest gains the state's value while the collect runs (a git pull of ddp-open-states)
    sync157_manifest.write(tmp_path, **{"al.scrape.load_timeout_s": 28800})
    st = os.stat(tmp_path / "jurisdictions.yaml")
    os.utime(tmp_path / "jurisdictions.yaml", (st.st_atime + 5, st.st_mtime + 5))  # file time moves, as after a pull
    with patch.object(cst, "_release_run_lock"):
        assert _local_load(root, "al", persisted_at_launch, resumed=True) == [28800]


def test_the_value_is_picked_up_without_clearing_any_cache(tmp_path, monkeypatch):
    root = _root(tmp_path, monkeypatch)
    assert cst.state_load_timeout_s("al", root) is None
    sync157_manifest.write(tmp_path, **{"al.scrape.load_timeout_s": 28800})
    st = os.stat(tmp_path / "jurisdictions.yaml")
    os.utime(tmp_path / "jurisdictions.yaml", (st.st_atime + 5, st.st_mtime + 5))
    assert cst.state_load_timeout_s("al", root) == 28800  # no restart, no je._cache.clear()
    assert je._cache  # the reader's own mtime cache did the work


def test_the_fargate_load_wait_uses_the_states_limit(tmp_path, monkeypatch):
    root = _root(tmp_path, monkeypatch, **{"al.scrape.load_timeout_s": 28800})
    seen = []

    def fake_wait(task_arn, cfg, ecs, **kw):
        seen.append(cfg["max_wait_seconds"])
        return 0, ""

    cfg = {"load_on_fargate": True, "load_timeout_seconds": 7200, "memory_prefix": "prod"}
    with patch.object(cst, "_wait_for_task_stop", fake_wait):
        for code in ("al", "az"):
            ok, detail = cst._run_load(code, None, f"{code}-run1", root, cfg, None, ecs_client=MagicMock(), load_task_arn="arn:load")
            assert ok, detail
    assert seen == [28800, 7200]
