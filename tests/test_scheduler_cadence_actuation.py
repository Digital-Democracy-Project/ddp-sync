"""OPEN-140: making a cadence decision actually change the schedule.

The decision half already shipped and is pure — services/scrape_cadence.py, tested in
test_scrape_cadence.py. These cover the actuation half: resolving floors, applying a change
without a restart, and the failure directions that would be silent.

SYNC-152 (one pipeline per state) changed the structure these tests pin:

  1. Every scraped state has ONE job, `openstates_scrape_<state>`, whatever its tempo. There is
     no weekly batch any more, so escalating a state is a trigger edit on that job (it loses its
     weekday), not a move between jobs. WHO is scraped is the manifest (a temp one here); the floor
     comes from `openstates_scrape.timing.<state>` or `defaults`.
  2. The review covers EVERY scraped state (FL, WA, USA, PA included) and reads the history every
     pipeline now writes, `openstates_scrape:<state>`, falling back to the retired
     `openstates_secondary_scrapes:<state>` while the new one is empty.
  3. start() still registers from the floors and never reads Redis. Overrides arrive later, from
     the review job. That is what makes a Redis outage structurally safe.

These drive the real UpdateScheduler against a real APScheduler instance and a real temp
config file. Only Redis is faked, because it is the one thing that is genuinely external.
"""

from __future__ import annotations

import tempfile
import textwrap
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import yaml

from ddp_sync.scheduler import UpdateScheduler
from ddp_sync.services import jurisdiction_enrollment as je

_YAML = """
    bill_sync:
      sync_time_utc: "04:00"

    openstates_scrape:
      enabled: true
      openstates_root: "{root}"

      dynamic_cadence:
        enabled: {cadence_enabled}
        review_time_utc: "00:30"
        escalate_window: 2
        quiet_window: 4

      patch_refresh:
        enabled: false

      defaults:
        floor: weekly
        day: sunday
        start_utc: "02:00"
      timing:
        fl: {{floor: weekly, day: sunday, start_utc: "02:00"}}
        wa: {{floor: nightly, start_utc: "02:30"}}

      people_refresh:
        enabled: false
"""

# The scraped states, from the (temp) manifest: FL and WA have timing entries, the rest take `defaults`.
_STATES = ["fl", "wa", "va", "mi", "ma", "ut", "az"]
_ROOT = ""  # the temp manifest's folder, set per test by the fixture below


@pytest.fixture(autouse=True)
def _manifest_root(tmp_path, monkeypatch):
    global _ROOT
    je._cache.clear()
    je._logged.clear()
    monkeypatch.delenv("OPENSTATES_ROOT", raising=False)
    # SYNC-157: who may never be escalated is the manifest's scrape.cadence_escalation (false for mi in these tests)
    manifest = {j: {"status": "live", "scrape": {"cadence_escalation": j != "mi"}} for j in _STATES}
    manifest["al"] = {"status": "paused", "scrape": {"cadence_escalation": True}}
    (tmp_path / "jurisdictions.yaml").write_text(yaml.safe_dump(manifest))
    _ROOT = str(tmp_path)
    yield


def _scheduler(cadence_enabled: str = "false") -> UpdateScheduler:
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        f.write(textwrap.dedent(_YAML.format(cadence_enabled=cadence_enabled, root=_ROOT)))
        path = Path(f.name)
    settings = MagicMock()
    settings.sync_interval_minutes = 30
    return UpdateScheduler(settings=settings, config_path=path)


def _job_ids(sched) -> set[str]:
    return {j.id for j in sched.scheduler.get_jobs()}


def _trigger(sched, job_id: str) -> str:
    return str(next(j.trigger for j in sched.scheduler.get_jobs() if j.id == job_id))


class TestRegistrationFromFloors:
    def test_no_cadences_registers_one_job_per_scraped_state_on_its_floor(self):
        sched = _scheduler()
        sched._register_openstates_scrape_jobs()

        ids = _job_ids(sched)
        assert {i for i in ids if i.startswith("openstates_scrape_")} == {f"openstates_scrape_{j}" for j in _STATES}
        assert "openstates_scrape_al" not in ids  # paused
        assert "day_of_week='sun'" in _trigger(sched, "openstates_scrape_fl")
        assert "day_of_week='sun'" in _trigger(sched, "openstates_scrape_va")
        assert "day_of_week" not in _trigger(sched, "openstates_scrape_wa")

    def test_the_effective_cadence_is_recorded_for_every_jurisdiction(self):
        """The floor rule takes the live cadence out of git, so it has to be
        readable somewhere. /schedule reports this map."""
        sched = _scheduler()
        sched._register_openstates_scrape_jobs()

        assert sched._openstates_cadence == {
            "fl": "weekly", "wa": "nightly", "va": "weekly", "mi": "weekly",
            "ma": "weekly", "ut": "weekly", "az": "weekly",
        }


class TestEscalation:
    def test_an_escalated_state_keeps_its_job_and_loses_its_weekday(self):
        sched = _scheduler()
        sched._register_openstates_scrape_jobs({"va": "nightly"})

        assert "day_of_week" not in _trigger(sched, "openstates_scrape_va"), "an escalated state runs nightly"
        assert "day_of_week='sun'" in _trigger(sched, "openstates_scrape_ma"), "the others are untouched"
        assert sched._openstates_cadence["va"] == "nightly"

    def test_escalating_florida_drops_its_weekly_day(self):
        """The case OPEN-140 was filed for. FL's floor is weekly while out of session."""
        sched = _scheduler()
        sched._register_openstates_scrape_jobs({"fl": "nightly"})

        assert "day_of_week" not in _trigger(sched, "openstates_scrape_fl")
        assert sched._openstates_cadence["fl"] == "nightly"


class TestExcludedAtTheActuator:
    """Defence in depth, folded in from pm-review.

    cadence_review() already refuses to escalate MI, but that only covers decisions
    this process made. A value hand-written into Redis, or a future caller passing a
    map straight to the registration method, would otherwise reach APScheduler
    unchecked. OPEN-53: more traffic against a WAF worsens a block.
    """

    def test_an_excluded_jurisdiction_is_never_given_a_nightly_trigger(self):
        sched = _scheduler()
        sched._register_openstates_scrape_jobs({"mi": "nightly"})

        assert "day_of_week='sun'" in _trigger(sched, "openstates_scrape_mi")
        assert sched._openstates_cadence["mi"] == "weekly"

    def test_the_caller_s_map_is_not_mutated(self):
        sched = _scheduler()
        requested = {"mi": "nightly"}
        sched._register_openstates_scrape_jobs(requested)

        assert requested == {"mi": "nightly"}


class TestExactlyOneCronPerJob:
    def test_reverting_an_escalation_restores_the_weekday_on_the_same_job(self):
        sched = _scheduler()
        sched._register_openstates_scrape_jobs({"va": "nightly"})
        sched._register_openstates_scrape_jobs({})

        assert "day_of_week='sun'" in _trigger(sched, "openstates_scrape_va")

    def test_re_registering_never_duplicates_a_job(self):
        sched = _scheduler()
        for _ in range(3):
            sched._register_openstates_scrape_jobs({"va": "nightly"})

        ids = [j.id for j in sched.scheduler.get_jobs()]
        assert len(ids) == len(set(ids)), f"duplicate job ids: {ids}"


class TestReviewJobRegistration:
    def test_disabled_registers_no_review_job(self):
        sched = _scheduler(cadence_enabled="false")
        sched._register_openstates_scrape_jobs()
        assert "openstates_cadence_review" not in _job_ids(sched)

    def test_enabled_registers_the_review_job(self):
        sched = _scheduler(cadence_enabled="true")
        sched._register_openstates_scrape_jobs()
        assert "openstates_cadence_review" in _job_ids(sched)

    def test_the_review_runs_before_the_days_first_scrape(self):
        sched = _scheduler(cadence_enabled="true")
        sched._register_openstates_scrape_jobs()
        trig = _trigger(sched, "openstates_cadence_review")
        assert "hour='0'" in trig and "minute='30'" in trig

    def test_startup_schedules_a_catch_up_review_soon(self):
        before = datetime.now(timezone.utc)
        sched = _scheduler(cadence_enabled="true")
        sched._register_openstates_scrape_jobs()

        job = next(
            j for j in sched.scheduler.get_jobs() if j.id == "openstates_cadence_review"
        )
        assert job.next_run_time is not None
        assert job.next_run_time < before + timedelta(hours=1), (
            "the catch-up must not wait for the daily cron"
        )

    def test_a_review_does_not_schedule_another_catch_up(self):
        sched = _scheduler(cadence_enabled="true")
        sched._register_openstates_scrape_jobs()          # startup
        sched._register_openstates_scrape_jobs({})        # as a review would

        job = next(
            j for j in sched.scheduler.get_jobs() if j.id == "openstates_cadence_review"
        )
        assert getattr(job, "next_run_time", None) is None


def _redis(overrides=None, history=None, set_ok=True, legacy=None):
    """`history` is the new `openstates_scrape:<state>` key; `legacy` the retired `openstates_secondary_scrapes` one."""
    store = MagicMock()
    store.get_scrape_cadence = AsyncMock(side_effect=lambda j: (overrides or {}).get(j))

    async def _history(flow, j):
        source = history if flow == "openstates_scrape" else legacy if flow == "openstates_secondary_scrapes" else {}
        return list((source or {}).get(j, []))

    store.get_run_history = AsyncMock(side_effect=_history)
    store.set_scrape_cadence = AsyncMock(return_value=set_ok)
    return store


def _productive():
    return [{"bills_new": 12, "success": True}, {"bills_new": 4, "success": True}]


class TestReviewActuation:
    @pytest.mark.asyncio
    async def test_filing_activity_moves_a_state_to_nightly_without_a_restart(self):
        sched = _scheduler(cadence_enabled="true")
        sched._register_openstates_scrape_jobs()
        assert "day_of_week='sun'" in _trigger(sched, "openstates_scrape_va")

        with patch(
            "ddp_sync.services.redis_store.get_redis_store",
            return_value=_redis(history={"va": _productive()}),
        ):
            result = await sched._run_cadence_review()

        assert result["success"]
        assert "va" in result["changed"]
        # The same live scheduler object, the same job id, now nightly. No restart.
        assert "day_of_week" not in _trigger(sched, "openstates_scrape_va")

    @pytest.mark.asyncio
    async def test_florida_weekly_becomes_nightly_after_two_productive_runs_in_its_new_history(self):
        """The plan's named case: FL's review used to read a key nothing wrote, so it could never step up."""
        sched = _scheduler(cadence_enabled="true")
        sched._register_openstates_scrape_jobs()
        assert "day_of_week='sun'" in _trigger(sched, "openstates_scrape_fl")

        with patch(
            "ddp_sync.services.redis_store.get_redis_store",
            return_value=_redis(history={"fl": _productive()}),
        ):
            result = await sched._run_cadence_review()

        assert "fl" in result["changed"]
        assert "day_of_week" not in _trigger(sched, "openstates_scrape_fl")

    @pytest.mark.asyncio
    async def test_every_scraped_state_is_reviewed_from_its_own_history(self):
        """Acceptance 4: the review reads history for every scraped state (FL and WA here), under the new key."""
        sched = _scheduler(cadence_enabled="true")
        sched._register_openstates_scrape_jobs()
        store = _redis()

        with patch("ddp_sync.services.redis_store.get_redis_store", return_value=store):
            result = await sched._run_cadence_review()

        read = {(c.args[0], c.args[1]) for c in store.get_run_history.await_args_list}
        assert {("openstates_scrape", j) for j in _STATES} <= read
        assert {v["jurisdiction"] for v in result["verdicts"]} == set(_STATES)
        assert result["cadences"]["wa"] == "nightly"      # a nightly floor is reviewed, never changed
        assert "al" not in result["cadences"]              # paused: not scraped, not reviewed

    @pytest.mark.asyncio
    async def test_the_old_secondary_history_is_read_while_the_new_key_is_empty(self):
        sched = _scheduler(cadence_enabled="true")
        sched._register_openstates_scrape_jobs()

        with patch(
            "ddp_sync.services.redis_store.get_redis_store",
            return_value=_redis(history={}, legacy={"va": _productive()}),
        ):
            result = await sched._run_cadence_review()

        assert "va" in result["changed"]

    @pytest.mark.asyncio
    async def test_the_new_history_wins_over_the_old_one_once_it_exists(self):
        sched = _scheduler(cadence_enabled="true")
        sched._register_openstates_scrape_jobs()

        with patch(
            "ddp_sync.services.redis_store.get_redis_store",
            return_value=_redis(history={"va": [{"bills_new": 0, "success": True}]}, legacy={"va": _productive()}),
        ):
            result = await sched._run_cadence_review()

        assert result["changed"] == []

    @pytest.mark.asyncio
    async def test_the_escalation_is_persisted(self):
        sched = _scheduler(cadence_enabled="true")
        sched._register_openstates_scrape_jobs()
        store = _redis(history={"va": _productive()})

        with patch("ddp_sync.services.redis_store.get_redis_store", return_value=store):
            await sched._run_cadence_review()

        store.set_scrape_cadence.assert_awaited_with("va", "nightly")

    @pytest.mark.asyncio
    async def test_an_escalation_that_cannot_be_persisted_is_not_scheduled(self):
        sched = _scheduler(cadence_enabled="true")
        sched._register_openstates_scrape_jobs()

        with patch(
            "ddp_sync.services.redis_store.get_redis_store",
            return_value=_redis(history={"va": _productive()}, set_ok=False),
        ):
            await sched._run_cadence_review()

        assert "day_of_week='sun'" in _trigger(sched, "openstates_scrape_va")

    @pytest.mark.asyncio
    async def test_michigan_is_never_escalated(self):
        sched = _scheduler(cadence_enabled="true")
        sched._register_openstates_scrape_jobs()

        with patch(
            "ddp_sync.services.redis_store.get_redis_store",
            return_value=_redis(history={"mi": _productive()}),
        ):
            result = await sched._run_cadence_review()

        assert "mi" not in result["changed"]
        assert result["cadences"]["mi"] == "weekly"
        assert "day_of_week='sun'" in _trigger(sched, "openstates_scrape_mi")

    @pytest.mark.asyncio
    async def test_a_stored_override_is_applied_on_review(self):
        sched = _scheduler(cadence_enabled="true")
        sched._register_openstates_scrape_jobs()

        with patch(
            "ddp_sync.services.redis_store.get_redis_store",
            return_value=_redis(overrides={"va": "nightly"}),
        ):
            result = await sched._run_cadence_review()

        assert result["cadences"]["va"] == "nightly"

    @pytest.mark.asyncio
    async def test_a_review_that_changes_nothing_leaves_the_schedule_alone(self):
        sched = _scheduler(cadence_enabled="true")
        sched._register_openstates_scrape_jobs()
        before = {j.id: str(j.trigger) for j in sched.scheduler.get_jobs()}

        with patch(
            "ddp_sync.services.redis_store.get_redis_store",
            return_value=_redis(history={"va": [{"bills_new": 0, "success": True}]}),
        ):
            result = await sched._run_cadence_review()

        assert result["changed"] == []
        assert {j.id: str(j.trigger) for j in sched.scheduler.get_jobs()} == before

    @pytest.mark.asyncio
    async def test_the_review_is_a_no_op_when_disabled(self):
        sched = _scheduler(cadence_enabled="false")
        sched._register_openstates_scrape_jobs()
        result = await sched._run_cadence_review()
        assert result == {"success": True, "skipped": "disabled"}

    @pytest.mark.asyncio
    async def test_an_unreadable_manifest_leaves_the_schedule_alone(self, tmp_path):
        sched = _scheduler(cadence_enabled="true")
        sched._register_openstates_scrape_jobs()
        before = _job_ids(sched)
        sched._sync_config["openstates_scrape"]["openstates_root"] = str(tmp_path / "nowhere")

        with patch("ddp_sync.services.redis_store.get_redis_store", return_value=_redis()) as get_store:
            result = await sched._run_cadence_review()

        assert result["success"] is False
        get_store.return_value.set_scrape_cadence.assert_not_awaited()
        assert _job_ids(sched) == before


class TestFailingSafe:
    @pytest.mark.asyncio
    async def test_redis_being_down_leaves_the_committed_schedule_in_force(self):
        sched = _scheduler(cadence_enabled="true")
        sched._register_openstates_scrape_jobs()
        before = _job_ids(sched)

        store = MagicMock()
        store.get_scrape_cadence = AsyncMock(side_effect=ConnectionError("redis down"))
        store.get_run_history = AsyncMock(return_value=[])
        with patch("ddp_sync.services.redis_store.get_redis_store", return_value=store):
            result = await sched._run_cadence_review()

        assert result["success"] is False
        assert _job_ids(sched) == before

    def test_startup_registration_never_consults_redis(self):
        with patch("ddp_sync.services.redis_store.get_redis_store") as get_store:
            sched = _scheduler(cadence_enabled="true")
            sched._register_openstates_scrape_jobs()

        get_store.assert_not_called()
        assert "openstates_scrape_va" in _job_ids(sched)

    @pytest.mark.asyncio
    async def test_a_jurisdiction_is_never_scheduled_below_its_floor(self):
        """A 'weekly' override on a nightly-floored state must not demote it."""
        sched = _scheduler(cadence_enabled="true")
        sched._register_openstates_scrape_jobs()

        with patch(
            "ddp_sync.services.redis_store.get_redis_store",
            return_value=_redis(overrides={"wa": "weekly"}),
        ):
            result = await sched._run_cadence_review()

        assert result["cadences"]["wa"] == "nightly"
        assert "day_of_week" not in _trigger(sched, "openstates_scrape_wa")

    @pytest.mark.asyncio
    async def test_a_read_failure_happens_before_any_write(self):
        sched = _scheduler(cadence_enabled="true")
        sched._register_openstates_scrape_jobs()

        store = _redis()
        calls = {"n": 0}

        async def _flaky_history(_flow, jurisdiction):
            calls["n"] += 1
            if calls["n"] > 3:
                raise ConnectionError("redis went away mid-review")
            return _productive() if jurisdiction in ("va", "ma", "fl") else []

        store.get_run_history = AsyncMock(side_effect=_flaky_history)

        with patch("ddp_sync.services.redis_store.get_redis_store", return_value=store):
            result = await sched._run_cadence_review()

        assert result["success"] is False
        store.set_scrape_cadence.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_a_failure_applying_the_schedule_is_caught(self):
        sched = _scheduler(cadence_enabled="true")
        sched._register_openstates_scrape_jobs()

        with patch(
            "ddp_sync.services.redis_store.get_redis_store",
            return_value=_redis(history={"va": _productive()}),
        ), patch.object(
            sched, "_register_openstates_scrape_jobs",
            side_effect=RuntimeError("apscheduler blew up"),
        ):
            result = await sched._run_cadence_review()  # must not raise

        assert result["success"] is False
        assert result["cadences"]["va"] == "nightly"

    @pytest.mark.asyncio
    async def test_junk_in_redis_falls_back_to_the_floor(self):
        sched = _scheduler(cadence_enabled="true")
        sched._register_openstates_scrape_jobs()

        with patch(
            "ddp_sync.services.redis_store.get_redis_store",
            return_value=_redis(overrides={"va": "hourly-ish"}),
        ):
            result = await sched._run_cadence_review()

        assert result["cadences"]["va"] == "weekly"
        assert "day_of_week='sun'" in _trigger(sched, "openstates_scrape_va")


def _set_status(code: str, status: str) -> None:
    """Edit the temp manifest the way rollout-manifest.sh does (a new file, a new mtime), with no restart."""
    import os

    path = Path(_ROOT) / "jurisdictions.yaml"
    manifest = yaml.safe_load(path.read_text())
    manifest[code]["status"] = status
    path.write_text(yaml.safe_dump(manifest))
    st = os.stat(path)
    os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns + 1_000_000_000))  # never the same mtime as the cached read


class TestManifestChangeWithoutRestart:
    """SYNC-156: the review job re-registers when the manifest's scraped set changes (Alabama, 2026-11-10)."""

    @pytest.mark.asyncio
    async def test_a_resumed_state_gets_its_job_at_the_next_review(self):
        sched = _scheduler(cadence_enabled="true")
        sched._register_openstates_scrape_jobs()
        before = {j.id: str(j.trigger) for j in sched.scheduler.get_jobs()}
        assert "openstates_scrape_al" not in before

        _set_status("al", "live")
        with patch("ddp_sync.services.redis_store.get_redis_store", return_value=_redis()):
            result = await sched._run_cadence_review()

        assert result["jobs_synced"] == ["openstates_scrape_al"]
        after = {j.id: str(j.trigger) for j in sched.scheduler.get_jobs()}
        assert "day_of_week='sun'" in after["openstates_scrape_al"] and "hour='2'" in after["openstates_scrape_al"]
        # Acceptance 2: every job that was there keeps its id and its timing.
        assert {k: v for k, v in after.items() if k != "openstates_scrape_al"} == before
        assert result["cadences"]["al"] == "weekly"

    @pytest.mark.asyncio
    async def test_a_paused_state_loses_its_job_at_the_next_review(self):
        sched = _scheduler(cadence_enabled="true")
        sched._register_openstates_scrape_jobs()
        before = {j.id: str(j.trigger) for j in sched.scheduler.get_jobs()}

        _set_status("va", "paused")
        with patch("ddp_sync.services.redis_store.get_redis_store", return_value=_redis()):
            result = await sched._run_cadence_review()

        assert result["jobs_synced"] == ["openstates_scrape_va"]
        after = {j.id: str(j.trigger) for j in sched.scheduler.get_jobs()}
        assert "openstates_scrape_va" not in after
        assert after == {k: v for k, v in before.items() if k != "openstates_scrape_va"}
        assert "va" not in result["cadences"]

    @pytest.mark.asyncio
    async def test_redis_being_down_does_not_hold_back_a_resumed_state(self):
        sched = _scheduler(cadence_enabled="true")
        sched._register_openstates_scrape_jobs()

        _set_status("al", "live")
        store = MagicMock()
        store.get_scrape_cadence = AsyncMock(side_effect=ConnectionError("redis down"))
        store.get_run_history = AsyncMock(return_value=[])
        with patch("ddp_sync.services.redis_store.get_redis_store", return_value=store):
            result = await sched._run_cadence_review()

        assert result["success"] is False
        assert "openstates_scrape_al" in _job_ids(sched)

    def test_an_escalated_state_stays_nightly_when_another_state_is_added(self):
        sched = _scheduler(cadence_enabled="true")
        sched._register_openstates_scrape_jobs({"va": "nightly"})

        _set_status("al", "live")
        synced = sched._sync_state_jobs_with_manifest(sched._sync_config["openstates_scrape"])

        assert synced == ["openstates_scrape_al"]
        assert "day_of_week" not in _trigger(sched, "openstates_scrape_va")
        assert sched._openstates_cadence["va"] == "nightly"

    def test_nothing_is_re_registered_when_the_sets_agree(self):
        sched = _scheduler(cadence_enabled="true")
        sched._register_openstates_scrape_jobs()
        with patch.object(sched, "_register_openstates_scrape_jobs") as reg:
            assert sched._sync_state_jobs_with_manifest(sched._sync_config["openstates_scrape"]) == []
        reg.assert_not_called()

    def test_an_unreadable_manifest_changes_nothing(self, tmp_path):
        sched = _scheduler(cadence_enabled="true")
        sched._register_openstates_scrape_jobs()
        before = _job_ids(sched)
        sched._sync_config["openstates_scrape"]["openstates_root"] = str(tmp_path / "nowhere")
        assert sched._sync_state_jobs_with_manifest(sched._sync_config["openstates_scrape"]) == []
        assert _job_ids(sched) == before

    def test_a_manifest_read_that_raises_changes_nothing_and_does_not_raise(self):
        sched = _scheduler(cadence_enabled="true")
        sched._register_openstates_scrape_jobs()
        before = _job_ids(sched)
        with patch("ddp_sync.pipelines.openstates_scrape.enrolled_scrape_states", side_effect=RuntimeError("boom")):
            assert sched._sync_state_jobs_with_manifest(sched._sync_config["openstates_scrape"]) == []
        assert _job_ids(sched) == before

    def test_only_what_was_applied_is_reported(self):
        """Registration reads the manifest again; if it changed nothing, nothing is reported (pm-review)."""
        sched = _scheduler(cadence_enabled="true")
        sched._register_openstates_scrape_jobs()
        _set_status("al", "live")
        with patch.object(sched, "_register_openstates_scrape_jobs"):
            assert sched._sync_state_jobs_with_manifest(sched._sync_config["openstates_scrape"]) == []
        assert "openstates_scrape_al" not in _job_ids(sched)

    @pytest.mark.asyncio
    async def test_a_registration_that_raises_does_not_stop_the_review(self):
        sched = _scheduler(cadence_enabled="true")
        sched._register_openstates_scrape_jobs()
        _set_status("al", "live")
        with patch.object(sched, "_register_openstates_scrape_jobs", side_effect=RuntimeError("apscheduler blew up")), \
             patch("ddp_sync.services.redis_store.get_redis_store", return_value=_redis()):
            result = await sched._run_cadence_review()  # must not raise
        assert result["success"] and result["jobs_synced"] == []


class TestCatchUpReviewAfterRestart:
    """SYNC-266: a restart registers the yaml floors; the catch-up review must bring a stored override back."""

    @pytest.mark.asyncio
    async def test_a_stored_nightly_override_is_re_registered_when_the_verdict_says_none(self):
        sched = _scheduler(cadence_enabled="true")
        sched._register_openstates_scrape_jobs()  # what start() does: floors only
        assert "day_of_week='sun'" in _trigger(sched, "openstates_scrape_va")

        with patch(
            "ddp_sync.services.redis_store.get_redis_store",
            return_value=_redis(overrides={"va": "nightly"}),
        ):
            result = await sched._run_cadence_review()

        assert result["changed"] == []  # the verdict is "none": nothing to escalate
        assert "day_of_week" not in _trigger(sched, "openstates_scrape_va")
        assert sched._openstates_cadence["va"] == "nightly"

    @pytest.mark.asyncio
    async def test_no_override_means_no_re_registration(self):
        sched = _scheduler(cadence_enabled="true")
        sched._register_openstates_scrape_jobs()

        with patch(
            "ddp_sync.services.redis_store.get_redis_store",
            return_value=_redis(),
        ), patch.object(sched, "_register_openstates_scrape_jobs") as register:
            await sched._run_cadence_review()

        register.assert_not_called()

    @pytest.mark.asyncio
    async def test_a_second_review_with_the_same_override_does_not_re_register_again(self):
        sched = _scheduler(cadence_enabled="true")
        sched._register_openstates_scrape_jobs()
        redis = _redis(overrides={"va": "nightly"})

        with patch("ddp_sync.services.redis_store.get_redis_store", return_value=redis):
            await sched._run_cadence_review()
            with patch.object(sched, "_register_openstates_scrape_jobs") as register:
                await sched._run_cadence_review()

        register.assert_not_called()

    @pytest.mark.asyncio
    async def test_an_escalation_still_re_registers(self):
        sched = _scheduler(cadence_enabled="true")
        sched._register_openstates_scrape_jobs()

        with patch(
            "ddp_sync.services.redis_store.get_redis_store",
            return_value=_redis(history={"va": _productive()}),
        ):
            result = await sched._run_cadence_review()

        assert result["changed"] == ["va"]
        assert "day_of_week" not in _trigger(sched, "openstates_scrape_va")

    @pytest.mark.asyncio
    async def test_a_redis_read_failure_leaves_the_floors_in_force(self):
        sched = _scheduler(cadence_enabled="true")
        sched._register_openstates_scrape_jobs()
        store = _redis(overrides={"va": "nightly"})
        store.get_run_history = AsyncMock(side_effect=ConnectionError("redis down"))

        with patch("ddp_sync.services.redis_store.get_redis_store", return_value=store), patch.object(
            sched, "_register_openstates_scrape_jobs"
        ) as register:
            result = await sched._run_cadence_review()

        assert result["success"] is False
        register.assert_not_called()
        assert "day_of_week='sun'" in _trigger(sched, "openstates_scrape_va")
        assert sched._openstates_cadence["va"] == "weekly"

    @pytest.mark.asyncio
    async def test_an_excluded_state_with_a_hand_written_nightly_is_not_drift(self):
        sched = _scheduler(cadence_enabled="true")
        sched._register_openstates_scrape_jobs()

        with patch(
            "ddp_sync.services.redis_store.get_redis_store",
            return_value=_redis(overrides={"mi": "nightly"}),
        ), patch.object(sched, "_register_openstates_scrape_jobs") as register:
            await sched._run_cadence_review()

        register.assert_not_called()
        assert "day_of_week='sun'" in _trigger(sched, "openstates_scrape_mi")

    @pytest.mark.asyncio
    async def test_a_state_held_for_want_of_a_timing_entry_is_not_drift(self):
        sched = _scheduler(cadence_enabled="true")
        sched._register_openstates_scrape_jobs()
        # `before` lacks the held state; the review's map has it
        sched._openstates_cadence.pop("ut")

        with patch(
            "ddp_sync.services.redis_store.get_redis_store", return_value=_redis(),
        ), patch.object(sched, "_register_openstates_scrape_jobs") as register:
            await sched._run_cadence_review()

        register.assert_not_called()

    @pytest.mark.asyncio
    async def test_a_failed_re_registration_is_tried_again_at_the_next_review(self):
        sched = _scheduler(cadence_enabled="true")
        sched._register_openstates_scrape_jobs()
        redis = _redis(overrides={"va": "nightly"})

        with patch("ddp_sync.services.redis_store.get_redis_store", return_value=redis):
            with patch.object(sched, "_register_openstates_scrape_jobs", side_effect=RuntimeError("boom")):
                first = await sched._run_cadence_review()
            second = await sched._run_cadence_review()

        assert first["success"] is False
        assert second["success"] is True
        assert "day_of_week" not in _trigger(sched, "openstates_scrape_va")


class TestPendingCatchUpSurvivesReRegistration:
    """SYNC-266: a manifest rollout right after a restart re-registers the jobs; the waiting catch-up review must survive it."""

    def _review_job(self, sched):
        return next(j for j in sched.scheduler.get_jobs() if j.id == "openstates_cadence_review")

    @pytest.mark.asyncio
    async def test_a_re_registration_keeps_the_pending_catch_up(self):
        sched = _scheduler(cadence_enabled="true")
        sched._register_openstates_scrape_jobs()  # startup: catch-up 300 s from now
        sched.scheduler.start(paused=True)
        try:
            pending = self._review_job(sched).next_run_time
            assert pending - datetime.now(pending.tzinfo) < timedelta(minutes=6)

            sched._register_openstates_scrape_jobs({"va": "nightly"})  # what a rollout's reload does

            assert self._review_job(sched).next_run_time == pending
        finally:
            sched.scheduler.shutdown(wait=False)

    @pytest.mark.asyncio
    async def test_a_re_registration_with_no_pending_catch_up_leaves_the_daily_cron(self):
        sched = _scheduler(cadence_enabled="true")
        sched._register_openstates_scrape_jobs({})  # not a startup registration: no catch-up
        sched.scheduler.start(paused=True)
        try:
            before = self._review_job(sched).next_run_time
            assert before.hour == 0 and before.minute == 30
            sched._register_openstates_scrape_jobs({})
            assert self._review_job(sched).next_run_time == before
        finally:
            sched.scheduler.shutdown(wait=False)

    @pytest.mark.asyncio
    async def test_a_pending_run_later_than_the_cron_is_not_kept(self):
        sched = _scheduler(cadence_enabled="true")
        sched._register_openstates_scrape_jobs({})
        sched.scheduler.start(paused=True)
        try:
            cron = self._review_job(sched).next_run_time
            sched.scheduler.modify_job("openstates_cadence_review", next_run_time=cron + timedelta(days=3))
            assert self._review_job(sched).next_run_time == cron + timedelta(days=3)
            sched._register_openstates_scrape_jobs({})
            assert self._review_job(sched).next_run_time == cron
        finally:
            sched.scheduler.shutdown(wait=False)
