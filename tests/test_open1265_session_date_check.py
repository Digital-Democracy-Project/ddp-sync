"""OPEN-1265: the daily upstream-vs-fork session-date check (pipelines/session_date_check.py) and its schedule row.

The script itself is ddp-open-states' read-only check-session-dates.py (its own tests live there). Here: what this job does with
the status file it writes (alert only NEW differences, a read failure is never "no change"), that an old status file is never
read as this run's answer, and that the row is checked in enabled (live, SYNC-313), needs the per-host flag AND the yaml row, and is picked up by a
running scheduler through the SYNC-232 reload.
"""

from __future__ import annotations

import json
import os
import stat
import textwrap
from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock, patch

import pytest
import yaml

from ddp_sync.pipelines import session_date_check as sdc
from ddp_sync.scheduler import DEFAULT_CONFIG_PATH, UpdateScheduler
from ddp_sync.services import jurisdiction_enrollment as je

pytestmark = pytest.mark.asyncio
NOW = datetime(2026, 12, 4, 13, 30, tzinfo=UTC)


def diff(state, session, kind="end_date_differs", fork="2026-12-31", up="2026-12-15"):
    return {"kind": kind, "session": session, "fork": fork, "upstream": up, "key": f"{state}|{session}|{kind}|{fork}|{up}"}


def status(diffs_by_state, failed=(), needs=0):
    return {"summary": {"states_failed": list(failed), "needs_candidate": needs, "alertable_differences": 0},
            "states": {s: {"status": "ok", "differences": d} for s, d in diffs_by_state.items()}}


# --- the alert rules -------------------------------------------------------------------------------------------------

def test_a_new_difference_alerts_once_and_is_not_repeated():
    st = status({"oh": [diff("oh", "136")]}, needs=2)
    alerts, memory = sdc.build_alerts(st, {}, NOW, 7, None)
    assert len(alerts) == 1 and "OH 136" in alerts[0] and "ours 2026-12-31, upstream 2026-12-15" in alerts[0] and "2 session(s) need a real source" in alerts[0]
    again, memory2 = sdc.build_alerts(st, memory, NOW, 7, None)
    assert again == [] and memory2["reported_keys"] == memory["reported_keys"]


def test_a_difference_that_goes_away_and_comes_back_is_reported_again():
    st = status({"oh": [diff("oh", "136")]})
    _, m1 = sdc.build_alerts(st, {}, NOW, 7, None)
    _, m2 = sdc.build_alerts(status({"oh": []}), m1, NOW, 7, None)
    assert m2["reported_keys"] == []
    alerts, _ = sdc.build_alerts(st, m2, NOW, 7, None)
    assert len(alerts) == 1


def test_a_changed_date_is_a_new_difference():
    _, m1 = sdc.build_alerts(status({"oh": [diff("oh", "136", up="2026-12-15")]}), {}, NOW, 7, None)
    alerts, _ = sdc.build_alerts(status({"oh": [diff("oh", "136", up="2026-12-20")]}), m1, NOW, 7, None)
    assert len(alerts) == 1


def test_our_own_additions_are_never_alerted():
    st = status({"oh": [{"kind": "missing_upstream", "session": "137", "fork": {}, "key": "oh|137|missing_upstream|None|None"}]})
    assert sdc.build_alerts(st, {}, NOW, 7, None)[0] == []


def test_a_state_that_could_not_be_read_alerts_on_the_first_third_and_weekly_runs_never_as_no_change():
    st = status({"oh": []}, failed=["tx"])
    mem: dict = {}
    sent = []
    for night in range(1, 12):
        alerts, mem = sdc.build_alerts(st, mem, NOW + timedelta(days=night), 7, None)
        sent.append(len(alerts))
    assert sent[:4] == [1, 0, 1, 0] and sum(sent) == 3  # runs 1 and 3, then once a week (run 10)
    assert "could not read: tx" in sdc.build_alerts(st, {}, NOW, 7, None)[0][0]


def test_a_failed_state_does_not_make_the_reported_differences_forgotten():
    _, m1 = sdc.build_alerts(status({"oh": [diff("oh", "136")]}), {}, NOW, 7, None)
    _, m2 = sdc.build_alerts(status({"oh": []}, failed=["oh"]), m1, NOW, 7, None)  # oh was not read: say nothing about it
    assert "oh|136|end_date_differs|2026-12-31|2026-12-15" in m2["reported_keys"]


def test_a_difference_is_not_re_alerted_as_new_when_its_state_failed_one_night_and_recovered():
    st = status({"oh": [diff("oh", "136")]})
    _, m1 = sdc.build_alerts(st, {}, NOW, 7, None)
    _, m2 = sdc.build_alerts(status({}, failed=["oh"]), m1, NOW, 7, None)  # a transient read failure
    alerts, _ = sdc.build_alerts(st, m2, NOW, 7, None)  # recovered, same difference
    assert alerts == []


def test_a_recovered_run_resets_the_failure_streak():
    _, m1 = sdc.build_alerts(status({}, failed=["tx"]), {}, NOW, 7, None)
    _, m2 = sdc.build_alerts(status({}), m1, NOW, 7, None)
    assert m2["failure_streak"] == 0


# --- the job ---------------------------------------------------------------------------------------------------------

def make_root(tmp_path, body):
    root = tmp_path / "root"
    (root / "logs").mkdir(parents=True)
    script = root / "check-session-dates.py"
    script.write_text(body)
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    return root


def writes_status(payload, rc=0):
    return textwrap.dedent(f"""
        import json, sys
        out = sys.argv[sys.argv.index("--out") + 1]
        json.dump({payload!r}, open(out, "w"))
        sys.exit({rc})
    """)


posted_keys: list = []


async def run_job(root):
    posted = []
    posted_keys.clear()
    with patch.object(sdc, "post_alert", lambda text, source=None, dedupe_key=None: posted.append(text) or posted_keys.append(dedupe_key)), \
            patch.object(sdc, "_write_flow_status", new=MagicMock(side_effect=lambda *a, **k: _noop())) as flow, \
            patch.object(sdc, "_get_root", return_value=str(root)):
        result = await sdc.run_session_date_check_job({"session_date_check": {}})
    return result, posted, flow


async def _noop():
    return None


async def test_the_job_runs_the_script_alerts_a_new_difference_and_stays_quiet_the_next_day(tmp_path):
    root = make_root(tmp_path, writes_status(status({"oh": [diff("oh", "136")]})))
    result, posted, _ = await run_job(root)
    assert result["success"] and len(posted) == 1 and "OH 136" in posted[0]
    assert os.path.exists(root / "logs" / sdc.ALERT_STATE_FILENAME)
    result, posted, _ = await run_job(root)
    assert result["success"] and posted == []


async def test_a_script_that_is_missing_is_a_failure_not_no_change(tmp_path):
    root = tmp_path / "root"
    (root / "logs").mkdir(parents=True)
    result, posted, _ = await run_job(root)
    assert not result["success"] and len(posted) == 1 and "is not in" in posted[0]


@pytest.mark.parametrize("rc", [1, 2, 9])
async def test_a_script_that_crashes_is_a_failure(tmp_path, rc):
    root = make_root(tmp_path, f"import sys\nsys.stderr.write('boom')\nsys.exit({rc})\n")
    result, posted, _ = await run_job(root)
    assert not result["success"] and len(posted) == 1 and "exited" in posted[0] and "boom" in posted[0]


async def test_exit_3_with_failed_states_is_reported_as_a_read_failure(tmp_path):
    root = make_root(tmp_path, writes_status(status({"oh": []}, failed=["tx"]), rc=3))
    result, posted, _ = await run_job(root)
    assert not result["success"] and "could not read: tx" in posted[0]


async def test_an_old_status_file_is_never_read_as_this_runs_answer(tmp_path):
    root = make_root(tmp_path, "import sys\nsys.exit(0)\n")  # exits 0 but writes nothing
    (root / "logs" / sdc.STATUS_FILENAME).write_text(json.dumps(status({"oh": []})))  # yesterday's clean file
    result, posted, _ = await run_job(root)
    assert not result["success"] and "wrote no new status file" in posted[0]


# --- the schedule row ------------------------------------------------------------------------------------------------

@pytest.fixture
def env(tmp_path, monkeypatch):
    je._cache.clear()
    je._logged.clear()
    monkeypatch.delenv(je.MODE_ENV, raising=False)
    entry = {"status": "live", "archive": {"enabled": True, "scheduled": True}, "enrollment": {"cloud_path": True}}
    (tmp_path / "jurisdictions.yaml").write_text(yaml.safe_dump({"aa": entry}))
    monkeypatch.setenv("OPENSTATES_ROOT", str(tmp_path))
    return tmp_path / "sync_schedule.yaml"


def write_cfg(path, row):
    cfg = {"openstates_scrape": {"enabled": True, "timing": {}, **({"session_date_check": row} if row is not None else {})}}
    path.write_text(yaml.safe_dump(cfg))
    st = path.stat()
    os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns + write_cfg.n * 1_000_000))
    write_cfg.n += 1


write_cfg.n = 1


def _host(host_flag):
    settings = MagicMock()
    settings.sync_interval_minutes = 30
    settings.session_date_check_enabled = host_flag
    return settings


def sched(cfg_path, host_flag):
    settings = _host(host_flag)
    s = UpdateScheduler(settings=settings, config_path=cfg_path)
    s._register_session_date_check_job()
    return s


def job_time(s):
    j = s.scheduler.get_job("session_date_check")
    return None if j is None else tuple(str(f) for f in j.trigger.fields if f.name in ("hour", "minute"))


def test_the_real_yaml_row_is_enabled_as_in_the_live_file():
    cfg = yaml.safe_load(DEFAULT_CONFIG_PATH.read_text())["openstates_scrape"]["session_date_check"]
    assert cfg["enabled"] is True and cfg["sync_time_utc"] == "13:30"


def test_the_real_yaml_row_registers_nothing_on_a_host_without_the_host_setting():
    s = UpdateScheduler(settings=_host(False), config_path=DEFAULT_CONFIG_PATH)
    s._register_session_date_check_job()
    assert job_time(s) is None
    s = UpdateScheduler(settings=_host(True), config_path=DEFAULT_CONFIG_PATH)
    s._register_session_date_check_job()
    assert job_time(s) == ("13", "30")


@pytest.mark.parametrize("host_flag, row, registered", [
    (True, {"enabled": True, "sync_time_utc": "09:15"}, True),
    (False, {"enabled": True}, False),   # the per-host flag is off: two hosts must not both alert
    (True, {"enabled": False}, False),   # the shared yaml row is off
    (True, None, False),                 # no row at all
])
async def test_the_job_needs_the_host_flag_and_the_yaml_row(env, host_flag, row, registered):
    write_cfg(env, row)
    s = sched(env, host_flag)
    assert (job_time(s) is not None) is registered
    if registered:
        assert job_time(s) == ("9", "15")


async def test_a_running_scheduler_picks_up_the_row_without_a_restart(env):
    write_cfg(env, {"enabled": False})
    s = sched(env, True)
    assert job_time(s) is None
    write_cfg(env, {"enabled": True, "sync_time_utc": "13:30"})
    await s._reload_sync_schedule()
    assert job_time(s) == ("13", "30")
    write_cfg(env, {"enabled": True, "sync_time_utc": "06:05"})  # retimed
    await s._reload_sync_schedule()
    assert job_time(s) == ("6", "5")
    write_cfg(env, {"enabled": False})  # and switched off again
    await s._reload_sync_schedule()
    assert job_time(s) is None


async def test_repeated_reloads_leave_exactly_one_job_with_the_latest_row(env):
    write_cfg(env, {"enabled": True, "sync_time_utc": "13:30"})
    s = sched(env, True)
    for hh in ("10:00", "11:00", "12:00", "13:00"):
        write_cfg(env, {"enabled": True, "sync_time_utc": hh})
        await s._reload_sync_schedule()
    assert [j.id for j in s.scheduler.get_jobs() if j.id == "session_date_check"] == ["session_date_check"]
    assert job_time(s) == ("13", "0")


def test_the_scrapers_repos_come_from_the_fork_upstream_check_list():
    assert sdc.scrapers_repos({}) == ("Digital-Democracy-Project/openstates-scrapers", "openstates/openstates-scrapers")
    custom = {"fork_upstream_check": {"repos": [
        {"name": "people", "fork": "https://github.com/a/people.git", "upstream": "https://github.com/b/people.git"},
        {"name": "openstates-scrapers", "fork": "https://github.com/a/scrapers.git", "upstream": "https://github.com/b/scrapers.git"}]}}
    assert sdc.scrapers_repos(custom) == ("a/scrapers", "b/scrapers")


async def test_the_script_is_told_which_repos_and_every_alert_goes_with_a_cams_safe_dedupe_key(tmp_path):
    root = make_root(tmp_path, "import json, sys\nout = sys.argv[sys.argv.index('--out') + 1]\n"
                              "args = ' '.join(sys.argv)\n"
                              f"d = {status({'oh': [diff('oh', '136')]})!r}\n"
                              "d['argv'] = args\njson.dump(d, open(out, 'w'))\n")
    _, posted, _ = await run_job(root)
    argv = json.loads((root / "logs" / sdc.STATUS_FILENAME).read_text())["argv"]
    assert "--fork-repo Digital-Democracy-Project/openstates-scrapers" in argv and "--upstream-repo openstates/openstates-scrapers" in argv
    assert len(posted) == 1 and len(posted_keys) == 1
    assert posted_keys[0].startswith("session_date_check:") and sdc.safe_dedupe_key(posted_keys[0]) == posted_keys[0]


@pytest.mark.parametrize("repos, why", [
    ([{"name": "people", "fork": "https://github.com/a/p.git", "upstream": "https://github.com/b/p.git"}], "has 0"),
    ([{"name": "openstates-scrapers", "fork": "https://github.com/a/s.git", "upstream": "https://github.com/b/s.git"}] * 2, "has 2"),
    ([{"name": "openstates-scrapers", "fork": "https://github.com/a/s.git"}], "needs both"),
])
def test_a_fork_check_list_without_exactly_one_usable_scrapers_entry_is_refused(repos, why):
    with pytest.raises(ValueError, match=why):
        sdc.scrapers_repos({"fork_upstream_check": {"repos": repos}})


def test_a_reordered_list_still_finds_the_scrapers_entry():
    repos = [{"name": "api-v3", "fork": "https://github.com/a/api.git", "upstream": "https://github.com/b/api.git"},
             {"name": "openstates-scrapers", "fork": "https://github.com/a/s.git", "upstream": "https://github.com/b/s.git"}]
    assert sdc.scrapers_repos({"fork_upstream_check": {"repos": repos}}) == ("a/s", "b/s")


async def test_a_bad_fork_check_list_is_a_reported_failure_and_the_script_is_not_run(tmp_path):
    root = make_root(tmp_path, "raise SystemExit('must not run')\n")
    posted = []
    with patch.object(sdc, "post_alert", lambda text, source=None, dedupe_key=None: posted.append(text)), \
            patch.object(sdc, "_write_flow_status", new=MagicMock(side_effect=lambda *a, **k: _noop())), \
            patch.object(sdc, "_get_root", return_value=str(root)):
        result = await sdc.run_session_date_check_job({"fork_upstream_check": {"repos": [{"name": "people"}]}})
    assert not result["success"] and len(posted) == 1 and "exactly one openstates-scrapers entry" in posted[0]
    assert not (root / "logs" / sdc.STATUS_FILENAME).exists()  # the script never ran


async def test_the_dedupe_key_is_stable_for_a_retry_and_changes_with_a_new_difference(tmp_path):
    keys = []
    for diffs in ([diff("oh", "136")], [diff("oh", "136")], [diff("oh", "136"), diff("tx", "90", up="2027-05-31")]):
        root = make_root(tmp_path / str(len(keys)), writes_status(status({"oh": diffs[:1], "tx": diffs[1:]})))
        await run_job(root)
        keys.append(posted_keys[0])
    assert keys[0] == keys[1] and keys[1] != keys[2]  # a retry of the same state coalesces; a new difference is a new alert
