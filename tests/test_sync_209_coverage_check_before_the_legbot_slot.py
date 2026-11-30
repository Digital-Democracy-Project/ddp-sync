"""SYNC-209: a bill takes a LegBot slot only when it reaches model work, not before its coverage check. A bill that is already
covered, and every bill of a dry run, never takes one; the light phase stands in a small check line (a few at once); polled
bills, fairness between runs, SYNC-196's early stop, the activity register and the result counts are unchanged."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from ddp_sync.config import SyncSettings
from ddp_sync.pipelines import session_pipeline_runner as spr
from ddp_sync.pipelines.session_pipeline_runner import (
    PRIORITY_OTHER,
    LegBotLine,
    _BillSlot,
    _RunBreaker,
    _RunStopped,
    run_legbot_pipeline,
)

pytestmark = pytest.mark.usefixtures("legbot_stand_in_manifest")

_RUNNER = "ddp_sync.pipelines.session_pipeline_runner"
_VERSION = {"version_date": "2026-06-01", "version_note": "c1", "bill_title": "T", "chamber_classification": "lower",
            "jurisdiction_classification": "state"}
_COVERED = {"artifacts": {"bill_summary": {"status": "complete"}}}


@pytest.fixture(autouse=True)
def _fresh_lines():
    spr._legbot_line = None
    spr._check_line = None
    yield
    spr._legbot_line = None
    spr._check_line = None


def _settings(slots=2, checks=4):
    return SimpleNamespace(session_pipeline_concurrency=slots, session_pipeline_check_concurrency=checks,
                           replica_freshness_check_enabled=False, policy_statement_stop_after_failures=3)


def _candidates(prefix, n):
    return [{"gov_id": f"{prefix} {i}", "bill_openstates_id": f"{prefix}-{i}", "session_code": "2026"} for i in range(n)]


def _run(state, *, dry_run=False, polled=()):
    return run_legbot_pipeline(state, "2026", ["bill_summary"], False, None, include_concept_statements=False,
                               retry_failed=False, dry_run=dry_run)


class World:
    """Collaborators patched in the runner's namespace; records what the LegBot line looked like at each step."""

    def __init__(self, *, covered_prefixes=(), candidates_by_state=None, coverage_delay=0.0, generate_delay=0.01, polled=()):
        self.covered_prefixes = covered_prefixes
        self.by_state = candidates_by_state or {}
        self.coverage_delay, self.generate_delay = coverage_delay, generate_delay
        self.polled = set(polled)
        self.free_during_check: list[int] = []
        self.generate_order: list[str] = []
        self.generating = 0
        self.max_generating = 0
        self.checking = 0
        self.max_checking = 0

    async def coverage(self, *, jurisdiction, session_code, gov_id, broker_api_base=None, broker_api_token=None):
        self.checking += 1
        self.max_checking = max(self.max_checking, self.checking)
        self.free_during_check.append(spr.get_legbot_line()._free)
        await asyncio.sleep(self.coverage_delay)
        self.checking -= 1
        return _COVERED if gov_id.split(" ")[0] in self.covered_prefixes else None

    async def generate(self, *, bill_openstates_id, **kwargs):
        self.generate_order.append(bill_openstates_id)
        self.generating += 1
        self.max_generating = max(self.max_generating, self.generating)
        await asyncio.sleep(self.generate_delay)
        self.generating -= 1
        return {"id": 1, "status": "complete"}

    async def lister(self, jurisdiction, session_code, **kwargs):
        return self.by_state[jurisdiction.upper()]

    async def polled_ids(self, jurisdiction_iso2, **kwargs):
        return self.polled

    def __enter__(self):
        self._patches = [
            patch(f"{_RUNNER}.list_current_session_bill_candidates", new=self.lister),
            patch(f"{_RUNNER}.get_bill_artifacts", new=self.coverage),
            patch(f"{_RUNNER}.get_current_version_identity", new=AsyncMock(return_value=_VERSION)),
            patch(f"{_RUNNER}.get_archived_bill_text", new=AsyncMock(return_value=None)),
            patch(f"{_RUNNER}.generate_and_store_bill_artifact", new=self.generate),
            patch(f"{_RUNNER}.list_polled_bill_ids", new=self.polled_ids),
        ]
        for p in self._patches:
            p.start()
        return self

    def __exit__(self, *exc):
        for p in self._patches:
            p.stop()


def _holder_logs(mock_logger):
    return [c for c in mock_logger.info.call_args_list if c.args and c.args[0] == "session_pipeline_semaphore_acquired"]


# --- no slot for a skipped bill or a dry run ---------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_an_already_covered_bill_never_takes_a_legbot_slot():
    world = World(covered_prefixes=("HB",), candidates_by_state={"FL": _candidates("HB", 6)})
    with world, patch(f"{_RUNNER}.get_settings", return_value=_settings()), patch(f"{_RUNNER}.logger") as log:
        result = await _run("fl")
    assert [r["artifacts_skipped_present"] for r in result["results"]] == [["bill_summary"]] * 6
    assert _holder_logs(log) == []  # no bill ever held a LegBot slot
    assert world.free_during_check == [2] * 6  # both slots free during every check
    assert world.generate_order == []
    assert spr._session_pipeline_active_holders == 0
    assert (spr.get_legbot_line()._free, spr.get_check_line()._free) == (2, 4)  # both lines whole after the run


@pytest.mark.asyncio
async def test_a_dry_run_takes_no_legbot_slot_even_when_every_artifact_is_missing():
    world = World(candidates_by_state={"FL": _candidates("HB", 5)})  # nothing covered: a real run would dispatch all five
    with world, patch(f"{_RUNNER}.get_settings", return_value=_settings()), patch(f"{_RUNNER}.logger") as log:
        result = await _run("fl", dry_run=True)
    assert [r["artifacts_generated"] for r in result["results"]] == [["bill_summary"]] * 5  # the dry run still reports them
    assert _holder_logs(log) == []
    assert world.generate_order == []


@pytest.mark.asyncio
async def test_a_bill_with_model_work_takes_its_slot_only_when_it_reaches_the_dispatch():
    world = World(candidates_by_state={"FL": _candidates("HB", 3)})
    with world, patch(f"{_RUNNER}.get_settings", return_value=_settings()), patch(f"{_RUNNER}.logger") as log:
        result = await _run("fl")
    assert [r["artifacts_generated"] for r in result["results"]] == [["bill_summary"]] * 3
    assert len(_holder_logs(log)) == 3  # one LegBot slot per working bill, SYNC-79's log events kept
    assert world.max_generating == 2  # still capped by the LegBot line
    assert world.free_during_check[0] == 2  # the first bill's check ran with no slot held
    assert spr._session_pipeline_active_holders == 0
    assert (spr.get_legbot_line()._free, spr.get_check_line()._free) == (2, 4)  # nothing leaked: both lines whole


@pytest.mark.asyncio
async def test_a_run_of_skips_does_not_slow_a_real_runs_bills():
    """The acceptance: two runs, one all-skips, one real: the real run's bills get BOTH slots (before this, the two runs split
    the line and the real run got one at a time while the skips took turns)."""
    world = World(covered_prefixes=("US",), coverage_delay=0.02, generate_delay=0.03,
                  candidates_by_state={"US": _candidates("US", 40), "NE": _candidates("NE", 4)})
    with world, patch(f"{_RUNNER}.get_settings", return_value=_settings()), patch(f"{_RUNNER}.logger") as log:
        skips = asyncio.create_task(_run("us"))
        await asyncio.sleep(0)
        real = await _run("ne")
        assert not skips.done(), "the skip run must still be going while the real run works, or this proves nothing"
        await skips
    assert real["bills_processed"] == 4
    assert world.max_generating == 2, "the real run's bills should run two at a time while the skips go on"
    assert len(_holder_logs(log)) == 4  # only the four working bills ever held a slot


# --- the check line ----------------------------------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_the_light_phase_is_capped_by_the_check_concurrency_not_the_legbot_slots():
    world = World(covered_prefixes=("HB",), coverage_delay=0.01, candidates_by_state={"FL": _candidates("HB", 20)})
    with world, patch(f"{_RUNNER}.get_settings", return_value=_settings(slots=2, checks=3)):
        await _run("fl")
    assert world.max_checking == 3


def test_the_check_concurrency_setting_defaults_to_four_and_reads_the_environment(monkeypatch):
    from ddp_sync.config import _load_from_env

    assert SyncSettings().session_pipeline_check_concurrency == 4
    monkeypatch.delenv("SESSION_PIPELINE_CHECK_CONCURRENCY", raising=False)
    assert _load_from_env()["session_pipeline_check_concurrency"] == 4
    monkeypatch.setenv("SESSION_PIPELINE_CHECK_CONCURRENCY", "7")
    assert _load_from_env()["session_pipeline_check_concurrency"] == 7


def test_a_check_concurrency_below_one_still_builds_a_working_line():
    with patch(f"{_RUNNER}.get_settings", return_value=_settings(checks=0)):
        assert spr.get_check_line()._free == 1


# --- order, priority and fairness are kept -----------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_a_polled_bill_still_goes_to_the_legbot_slot_first():
    bills = _candidates("HB", 10)
    world = World(candidates_by_state={"FL": bills}, generate_delay=0.02, polled={"HB-9"})
    with world, patch(f"{_RUNNER}.get_settings", return_value=_settings(slots=1, checks=4)):
        await _run("fl")
    assert world.generate_order[:2] == ["HB-0", "HB-9"]  # the first bill was already running; the polled one is next


@pytest.mark.asyncio
async def test_two_working_runs_still_take_turns_for_the_legbot_slots():
    world = World(candidates_by_state={"LA": _candidates("LA", 20), "US": _candidates("US", 3)}, generate_delay=0.01)
    with world, patch(f"{_RUNNER}.get_settings", return_value=_settings(slots=1, checks=4)):
        large = asyncio.create_task(_run("la"))
        await asyncio.sleep(0)
        small = await _run("us")
        assert not large.done()
        await large
    assert small["bills_processed"] == 3
    assert world.generate_order.index("US-2") < world.generate_order.index("LA-19")


# --- the bill's slot object --------------------------------------------------------------------------------------------------


def _bill_slot(line, check_line, breaker=None, run="r"):
    return _BillSlot(line=line, check_line=check_line, run_id=run, priority=PRIORITY_OTHER, label="HB 1",
                     breaker=breaker or _RunBreaker(0))


@pytest.mark.asyncio
async def test_hold_gives_back_the_check_place_and_takes_one_legbot_slot_once_for_any_number_of_callers():
    line, check = LegBotLine(2), LegBotLine(2)
    slot = _bill_slot(line, check)
    await slot.begin()
    assert (line._free, check._free) == (2, 1)
    await asyncio.gather(slot.hold(), slot.hold(), slot.hold())  # an org task and the artifact loop can both ask
    assert (line._free, check._free) == (1, 2)  # one LegBot slot, the check place back
    slot.release()
    slot.release()  # a second release gives nothing back twice
    assert (line._free, check._free) == (2, 2)
    assert spr._session_pipeline_active_holders == 0


@pytest.mark.asyncio
async def test_a_bill_that_never_reaches_model_work_gives_its_check_place_back_without_taking_a_slot():
    line, check = LegBotLine(1), LegBotLine(1)
    slot = _bill_slot(line, check)
    await slot.begin()
    slot.release()
    assert (line._free, check._free) == (1, 1)


@pytest.mark.asyncio
async def test_a_bill_waiting_for_a_slot_when_the_run_stops_is_not_started_and_gives_everything_back():
    """SYNC-196: bills not yet started are not started. A bill now waits for its slot AFTER its checks, so the stop is read
    again when the slot comes."""
    line, check = LegBotLine(1), LegBotLine(1)
    breaker = _RunBreaker(3)
    await line.acquire("other", PRIORITY_OTHER)  # another bill holds the only slot
    slot = _bill_slot(line, check, breaker)
    await slot.begin()
    waiting = asyncio.create_task(slot.hold())
    await asyncio.sleep(0)
    assert check._free == 1  # it already gave the check place back while it waits
    breaker.reason = "jev failed 3 bills in a row"  # the run stops while it waits
    line.release()  # the other bill ends: the slot comes to the waiting bill
    with pytest.raises(_RunStopped):
        await waiting
    assert (line._free, check._free) == (1, 1)
    assert spr._session_pipeline_active_holders == 0


@pytest.mark.asyncio
async def test_a_bill_cancelled_while_waiting_for_its_slot_leaves_both_lines_whole():
    line, check = LegBotLine(1), LegBotLine(1)
    await line.acquire("other", PRIORITY_OTHER)
    slot = _bill_slot(line, check)
    await slot.begin()
    waiting = asyncio.create_task(slot.hold())
    await asyncio.sleep(0)
    waiting.cancel()
    with pytest.raises(asyncio.CancelledError):
        await waiting
    slot.release()
    line.release()
    assert (line._free, check._free) == (1, 1)


# --- activity register and results -------------------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_the_status_register_counts_skips_and_lists_only_bills_holding_a_slot_as_in_flight():
    from ddp_sync.services import activity

    started, finished = [], []
    world = World(covered_prefixes=("HB",), candidates_by_state={"FL": _candidates("HB", 4)})
    with world, patch(f"{_RUNNER}.get_settings", return_value=_settings()), \
            patch.object(activity, "bill_started", side_effect=lambda run, bill: started.append(bill)), \
            patch.object(activity, "bill_finished", side_effect=lambda run, bill, outcome: finished.append((bill, outcome))):
        await _run("fl")
    assert started == []  # nothing was "in flight": no bill had model work
    assert sorted(finished) == [(f"HB {i}", "skipped") for i in range(4)]  # every bill still counted, as skipped


# --- every model-work site takes the slot, once, right before its model call ---------------------------------------------------
# Review Tickets (11-29, comment 25160): the tests above only drove the artifact path. Three more sites (org research, concept
# statements, policy_statement) take the slot too, and removing any of them left every test green. These pin them, on the REAL
# lines: only the model calls and the broker reads are faked, and each fake records what the lines looked like when it ran.


class ModelWorld(World):
    """`World` plus the other three model-work sites, all faked. Each fake model call records the state of both real lines at the
    moment it runs, so a test fails when the hold is missing, taken before the skip checks, or taken twice."""

    def __init__(self, *, concept_statuses=(), org_has_rows=False, call_delay=0.01, **kwargs):
        super().__init__(**kwargs)
        self.concept_statuses = list(concept_statuses)
        self.org_has_rows = org_has_rows
        self.call_delay = call_delay
        self.calls: list[dict] = []  # one entry per model call, in the order they ran
        self.policy_dry_run_flags: list[bool] = []
        self.in_model = 0
        self.max_in_model = 0

    async def _model_call(self, site):
        self.calls.append({"site": site, "legbot_free": spr.get_legbot_line()._free,
                           "check_free": spr.get_check_line()._free, "holders": spr._session_pipeline_active_holders})
        self.in_model += 1
        self.max_in_model = max(self.max_in_model, self.in_model)
        await asyncio.sleep(self.call_delay)
        self.in_model -= 1

    async def generate(self, **kwargs):
        await self._model_call("artifact")
        return await super().generate(**kwargs)

    async def concept_status(self, **kwargs):
        return list(self.concept_statuses)

    async def concept(self, **kwargs):
        await self._model_call("concept")
        return {"id": 1}

    async def policy(self, **kwargs):
        self.policy_dry_run_flags.append(kwargs["dry_run"])
        await self._model_call("policy")
        return {"skipped_reason": None, "statements": 3}

    async def org_status(self, **kwargs):
        return {"has_rows": self.org_has_rows}

    async def org(self, **kwargs):
        await self._model_call("org")
        return {}

    def __enter__(self):
        super().__enter__()
        extra = [
            patch(f"{_RUNNER}.get_concept_statement_statuses", new=self.concept_status),
            patch(f"{_RUNNER}.dispatch_and_store_concept_statements", new=self.concept),
            patch(f"{_RUNNER}.dispatch_and_store_policy_statements", new=self.policy),
            patch(f"{_RUNNER}.get_bill_organization_positions_status", new=self.org_status),
            patch(f"{_RUNNER}.generate_and_store_bill_organization_positions", new=self.org),
        ]
        for p in extra:
            p.start()
        self._patches += extra  # World.__exit__ stops every patch in this list
        return self


_SITE_OPTIONS = {"policy": {"policy": True}, "concept": {"concept": True}, "org": {"org": True}}


async def _drive(world, *, dry_run=False, artifacts=("bill_summary",), org=False, concept=False, policy=False):
    """One run of state FL under 2 LegBot slots and 4 check places. The timeout turns a hold that never returns into a failure."""
    with world, patch(f"{_RUNNER}.get_settings", return_value=_settings(slots=2, checks=4)), patch(f"{_RUNNER}.logger") as log:
        result = await asyncio.wait_for(
            run_legbot_pipeline("fl", "2026", list(artifacts), org, None, include_concept_statements=concept,
                                include_policy_statement=policy, retry_failed=False, dry_run=dry_run),
            timeout=10)
    return result, log


def _lines_whole():
    return (spr._session_pipeline_active_holders, spr.get_legbot_line()._free, spr.get_check_line()._free)


@pytest.mark.parametrize("site", ["policy", "concept", "org"])
@pytest.mark.asyncio
async def test_each_model_work_site_takes_one_legbot_slot_per_bill_and_never_more_than_the_slots_run_at_once(site):
    """Six bills whose artifacts are all covered, so the ONLY model work is this site. With 2 slots and 4 check places, no slot
    taken means up to 4 model calls at once; the slot is what holds it at 2."""
    world = ModelWorld(covered_prefixes=("HB",), candidates_by_state={"FL": _candidates("HB", 6)}, call_delay=0.02)
    result, log = await _drive(world, **_SITE_OPTIONS[site])
    assert [c["site"] for c in world.calls] == [site] * 6  # the site ran for every bill, and nothing else did
    assert len(_holder_logs(log)) == 6  # one LegBot slot per working bill (SYNC-79's log event kept)
    assert world.max_in_model == 2  # the LegBot slots (2), not the check line (4)
    assert _lines_whole() == (0, 2, 4)


@pytest.mark.parametrize("site", ["policy", "concept", "org"])
@pytest.mark.asyncio
async def test_when_the_model_call_runs_the_bill_holds_one_slot_and_has_given_its_check_place_back(site):
    world = ModelWorld(covered_prefixes=("HB",), candidates_by_state={"FL": _candidates("HB", 1)})
    await _drive(world, **_SITE_OPTIONS[site])
    assert world.calls == [{"site": site, "legbot_free": 1, "check_free": 4, "holders": 1}]
    assert _lines_whole() == (0, 2, 4)


@pytest.mark.parametrize("site", ["policy", "concept", "org"])
@pytest.mark.asyncio
async def test_a_dry_run_takes_no_legbot_slot_at_any_model_work_site(site):
    world = ModelWorld(covered_prefixes=("HB",), candidates_by_state={"FL": _candidates("HB", 3)})
    result, log = await _drive(world, dry_run=True, **_SITE_OPTIONS[site])
    assert _holder_logs(log) == []
    if site == "policy":
        # a policy_statement dry run still reads the work list (the dispatcher is called with dry_run) but holds nothing
        assert world.policy_dry_run_flags == [True] * 3
        assert [(c["legbot_free"], c["holders"]) for c in world.calls] == [(2, 0)] * 3
    else:
        assert world.calls == []  # a concept or org dry run makes no model call at all
    assert _lines_whole() == (0, 2, 4)


@pytest.mark.parametrize(
    "world_kwargs,options",
    [
        ({"concept_statuses": ["published"]}, {"concept": True}),
        ({"concept_statuses": ["pending"]}, {"concept": True}),
        ({"org_has_rows": True}, {"org": True}),
    ],
    ids=["concept-already-published", "concept-already-pending", "org-already-researched"],
)
@pytest.mark.asyncio
async def test_a_bill_whose_model_work_is_skipped_takes_no_slot(world_kwargs, options):
    """The slot comes after the skip decision, not before it."""
    world = ModelWorld(covered_prefixes=("HB",), candidates_by_state={"FL": _candidates("HB", 3)}, **world_kwargs)
    result, log = await _drive(world, **options)
    assert world.calls == []
    assert _holder_logs(log) == []
    assert _lines_whole() == (0, 2, 4)


@pytest.mark.asyncio
async def test_a_bill_with_work_at_every_site_takes_one_slot_in_total():
    """Artifact, org research, concept statements and policy_statement for one bill: the slot is taken once and kept to the end."""
    world = ModelWorld(candidates_by_state={"FL": _candidates("HB", 1)})  # nothing covered: the artifact is dispatched too
    result, log = await _drive(world, org=True, concept=True, policy=True)
    assert sorted(c["site"] for c in world.calls) == ["artifact", "concept", "org", "policy"]
    assert len(_holder_logs(log)) == 1
    assert all(c["holders"] == 1 and c["legbot_free"] == 1 and c["check_free"] == 4 for c in world.calls)
    assert _lines_whole() == (0, 2, 4)
