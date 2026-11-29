"""AGENTS-268: every LegBot task ddp-sync creates tells CAMS who asked and for which bill (shown by `cams status`)."""
from __future__ import annotations

import asyncio
import json
from unittest.mock import AsyncMock, patch

import httpx
import pytest

from ddp_sync.config import SyncSettings
from ddp_sync.pipelines import session_pipeline_runner
from ddp_sync.pipelines.session_pipeline_runner import run_legbot_pipeline, run_single_bill_full
from ddp_sync.services import legbot_client
from ddp_sync.services.legbot_client import _with_requester, legbot_requester

_RUNNER = "ddp_sync.pipelines.session_pipeline_runner"


def _settings(**kw):
    base = dict(cams_base_url="http://cams.test", cams_api_token="t", cams_artifacts_dir="/tmp/a")
    base.update(kw)
    return SyncSettings(**base)


def _fields(settings, payload=None):
    base = {"question_type": "bill_summary"}
    merged = _with_requester({**base, **(payload or {})}, settings)
    return {k: v for k, v in merged.items() if k != "question_type"}


def test_the_instance_label_is_always_sent_and_a_run_adds_its_bill():
    s = _settings(legbot_requester_label="dev sample, Onboard New States")
    assert _fields(s) == {"requested_by": "dev sample, Onboard New States"}
    with legbot_requester(requested_via="staff single-bill run", jurisdiction="US", gov_id="HR2347", run_id="r1"):
        assert _fields(s) == {"requested_by": "dev sample, Onboard New States", "requested_via": "staff single-bill run",
                              "jurisdiction": "US", "gov_id": "HR2347", "run_id": "r1"}
    assert _fields(s) == {"requested_by": "dev sample, Onboard New States"}  # and it is gone after the block


def test_a_value_longer_than_cams_accepts_is_cut_and_empty_values_are_left_out():
    s = _settings()
    with legbot_requester(gov_id="X" * 500, run_id=None, jurisdiction=""):
        f = _fields(s)
    assert len(f["gov_id"]) == 200 and "run_id" not in f and "jurisdiction" not in f


def test_a_value_the_builder_set_itself_is_cut_cleaned_or_dropped_the_same_way():
    """pm-review: the 200-character limit and no-control-characters rule hold after the builder's own fields are merged."""
    s = _settings()
    f = _fields(s, {"requested_by": "B" * 300, "run_id": "", "gov_id": "line one\nline two\x1b[31m", "jurisdiction": 5})
    assert len(f["requested_by"]) == 200 and "run_id" not in f
    assert f["gov_id"] == "line one line two [31m" and f["jurisdiction"] == "5"


def test_the_instance_label_with_a_line_break_is_cleaned_and_a_blank_one_is_not_sent():
    assert _fields(_settings(legbot_requester_label="a\nb"))["requested_by"] == "a b"
    assert "requested_by" not in _fields(_settings(legbot_requester_label="   "))


@pytest.mark.asyncio
async def test_two_bills_running_at_once_each_keep_their_own_labels():
    """pm-review: the context is per task; two bills interleaved on the one event loop must not mix their labels."""
    gate = asyncio.Event()
    seen = {}

    async def _inner(candidate, **kwargs):
        before = _with_requester({"question_type": "q"}, _settings())
        if candidate["gov_id"] == "FIRST":
            await gate.wait()          # the first bill is still in flight when the second one runs and finishes
        else:
            gate.set()
            await asyncio.sleep(0)
        after = _with_requester({"question_type": "q"}, _settings())
        seen[candidate["gov_id"]] = (before, after)
        return {"gov_id": candidate["gov_id"], "error": None}

    with patch(f"{_RUNNER}._process_bill_inner", new=_inner):
        await asyncio.gather(
            session_pipeline_runner._process_bill({"gov_id": "FIRST"}, jurisdiction_iso2="fl", run_id="run-A",
                                                  requested_via="session run (trigger)"),
            session_pipeline_runner._process_bill({"gov_id": "SECOND"}, jurisdiction_iso2="us", run_id="run-B",
                                                  requested_via="staff single-bill run"),
        )
    for gov, jur, run, via in (("FIRST", "FL", "run-A", "session run (trigger)"), ("SECOND", "US", "run-B", "staff single-bill run")):
        for snapshot in seen[gov]:
            assert (snapshot["gov_id"], snapshot["jurisdiction"], snapshot["run_id"], snapshot["requested_via"]) == (gov, jur, run, via)


@pytest.mark.asyncio
async def test_the_task_payload_sent_to_cams_carries_the_labels_and_a_builders_own_field_wins():
    sent = {}

    async def _post(self, url, **kw):
        sent["body"] = kw["json"]
        raise RuntimeError("stop after the create call")

    with patch("ddp_sync.services.legbot_client.get_settings", return_value=_settings()), \
         patch.object(httpx.AsyncClient, "post", new=_post), \
         legbot_requester(requested_via="session run (trigger)", jurisdiction="FL", gov_id="SB1", run_id="r9"):
        with pytest.raises(RuntimeError):
            await legbot_client._dispatch_and_await(
                {"bill_source": "text", "question_type": "bill_summary", "caller": "ddp_sync", "requested_by": "builder"},
                question_type="bill_summary", timeout_seconds=5)
    payload = sent["body"]["payload"]
    assert payload["requested_by"] == "builder"  # explicit beats the instance label
    assert (payload["requested_via"], payload["jurisdiction"], payload["gov_id"], payload["run_id"]) == (
        "session run (trigger)", "FL", "SB1", "r9")
    assert payload["caller"] == "ddp_sync" and payload["question_type"] == "bill_summary"


def _capture_fields():
    seen = []

    async def _inner(candidate, **kwargs):
        seen.append(_fields(_settings()))
        return {"gov_id": candidate["gov_id"], "error": None}
    return seen, _inner


@pytest.mark.asyncio
async def test_a_staff_single_bill_run_labels_its_tasks_with_the_bill_and_the_run():
    seen, inner = _capture_fields()
    with patch(f"{_RUNNER}._process_bill_inner", new=inner):
        result = await run_single_bill_full(
            bill_openstates_id="a" * 36, jurisdiction_iso2="us", session_code="119", gov_id="HR2347",
            bill_source="x", artifact_types=["bill_summary"], include_org_research=False,
            include_concept_statements=False, retry_failed=False)
    (fields,) = seen
    assert fields["requested_via"] == "staff single-bill run" and fields["jurisdiction"] == "US"
    assert fields["gov_id"] == "HR2347" and fields["run_id"] == result["run_id"]


@pytest.mark.asyncio
async def test_a_session_run_labels_its_tasks_with_how_it_started():
    seen, inner = _capture_fields()
    candidate = {"gov_id": "SJR 2F", "bill_openstates_id": "b" * 36, "session_code": "2026F", "live_url_fallback": "x"}
    with patch(f"{_RUNNER}.list_current_session_bill_candidates", new=AsyncMock(return_value=[candidate])), \
         patch(f"{_RUNNER}._process_bill_inner", new=inner):
        await run_legbot_pipeline("fl", "2026F", ["bill_summary"], False, limit=10, include_concept_statements=False,
                                  retry_failed=False, started_by="schedule")
    (fields,) = seen
    assert fields["requested_via"] == "session run (schedule)" and fields["jurisdiction"] == "FL" and fields["gov_id"] == "SJR 2F"
