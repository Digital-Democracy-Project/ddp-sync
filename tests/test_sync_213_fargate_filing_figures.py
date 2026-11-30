"""SYNC-213: a Fargate-loaded state records its filing figures (bills new / updated / noop, mode) from the two tasks' own
logs, because a Fargate load never writes the `.imported` marker (run-scrape.sh / import-summary.sh write it, on the EC2
path). The log shapes used here are the producers' real output: the load task's `bill: N new N updated N noop` line (the
same line import-summary.sh reads; Wyoming's first Fargate load printed `bill: 0 new 0 updated 335 noop`, prod agent note
4db5fec) and the collection task's one-line JSON completion record with `mode`."""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, patch

import pytest

from ddp_sync.pipelines import cloud_scrape_trigger as cst
from ddp_sync.pipelines.openstates_scrape import _check_sustained_blocking
from tests import sync157_manifest
from tests.test_cloud_scrape_trigger import FakeEcsClient, _fargate_config, _stopped_response
from tests.test_open633_load_on_fargate import RDS, TwoTaskEcs

# What `os-update --import` prints, as import-summary.sh documents it: the bill line, then the other object kinds.
IMPORT_SUMMARY = """\
import:
    bill: 12 new 3 updated 40 noop
    jurisdiction: 0 new 0 updated 1 noop
    vote_event: 40 new 0 updated 1254 noop
"""
REPLAY = "    bill: 0 new 0 updated 335 noop\n    jurisdiction: 0 new 0 updated 1 noop\n    vote_event: 0 new 0 updated 1254 noop"
COLLECTION_OK = json.dumps({"source": "fl", "run_id": "r1", "mode": "incremental", "status": "ok", "found": 55})
LOAD_RECORD = json.dumps({"source": "fl", "status": "ok", "phase": "import", "duration_s": 90})


class StreamLogs:
    """A CloudWatch Logs client with one stream per task id. A stream that is not in `streams` does not exist."""

    def __init__(self, streams):
        self.streams = streams
        self.calls = []

    def get_log_events(self, **kwargs):
        name = kwargs["logStreamName"]
        self.calls.append(name)
        if name not in self.streams:
            raise RuntimeError("ResourceNotFoundException")
        if "nextToken" in kwargs:  # a later round: nothing new, so the stream reads as stable
            return {"events": [], "nextForwardToken": "t2"}
        return {"events": [{"timestamp": 1, "message": m} for m in self.streams[name]], "nextForwardToken": "t1"}


def _stream(task_id):
    return f"scraper/scraper/{task_id}"


def _logs(load_lines=(), collection_lines=(), *, load=True, collection=True):
    streams = {}
    if load:
        streams[_stream("load")] = list(load_lines)
    if collection:
        streams[_stream("collect")] = list(collection_lines)
    return StreamLogs(streams)


@pytest.fixture(autouse=True)
def _manifest(tmp_path, monkeypatch):
    changes = {f"{c}.scrape.load_on_fargate": False for c in sync157_manifest.MANIFEST if c != "al"}
    changes["fl.scrape.load_on_fargate"] = True
    sync157_manifest.use(tmp_path, monkeypatch, **changes)


@pytest.fixture(autouse=True)
def _no_sleep():
    with patch("time.sleep"):
        yield


# ── the two log parsers ──────────────────────────────────────────────────────────────────────


def test_the_bill_line_of_an_import_summary_is_the_figures():
    assert cst.parse_load_counts(IMPORT_SUMMARY) == {"bills_new": 12, "bills_updated": 3, "bills_noop": 40}


def test_a_replayed_load_is_a_measured_zero_not_a_missing_measurement():
    counts = cst.parse_load_counts(REPLAY)
    assert counts == {"bills_new": 0, "bills_updated": 0, "bills_noop": 335}
    assert counts["bills_new"] is not None


def test_only_the_bill_line_counts_not_the_other_object_kinds():
    assert cst.parse_load_counts("jurisdiction: 5 new 0 updated 0 noop\nvote_event: 40 new 0 updated 9 noop") is None


def test_a_line_that_only_ends_in_a_bill_line_is_not_the_bill_line():
    """The same anchoring import-summary.sh uses (`^[[:space:]]*bill:`): a prefix in front of `bill:` is not that line."""
    assert cst.parse_load_counts("legislative bill: 3 new 1 updated 2 noop") is None


def test_the_last_bill_line_wins():
    assert cst.parse_load_counts("bill: 1 new 1 updated 1 noop\nstuff\nbill: 7 new 8 updated 9 noop")["bills_new"] == 7


@pytest.mark.parametrize("text", ["", "\n\n", "ERROR: import failed", "bill: x new y updated z noop", "bill: 5 new"])
def test_no_bill_line_is_no_measurement_never_a_zero(text):
    assert cst.parse_load_counts(text) is None


def test_the_collection_mode_is_read_from_its_ok_completion_record():
    assert cst.parse_collection_mode("some log\n" + COLLECTION_OK + "\ntrailing line") == "incremental"
    assert cst.parse_collection_mode(json.dumps({"source": "fl", "run_id": "r", "mode": "full", "status": "ok"})) == "full"


def test_a_json_line_that_is_not_the_collectors_completion_record_is_no_mode():
    """The collector's record always has `source` and `run_id`; any other JSON that says `status: ok` and a mode is not it."""
    assert cst.parse_collection_mode(json.dumps({"mode": "full", "status": "ok"})) is None
    assert cst.parse_collection_mode(json.dumps({"mode": "full", "status": "ok", "run_id": "r"})) is None
    assert cst.parse_collection_mode(json.dumps({"mode": "full", "status": "ok", "source": "fl"})) is None


def test_a_failed_or_unknown_mode_record_is_no_mode():
    assert cst.parse_collection_mode(json.dumps({"source": "fl", "run_id": "r1", "mode": "full", "status": "failed"})) is None
    assert cst.parse_collection_mode(json.dumps({"source": "fl", "run_id": "r1", "mode": "weekly", "status": "ok"})) is None
    assert cst.parse_collection_mode("not json {\n{broken}") is None
    assert cst.parse_collection_mode("") is None


def test_the_last_ok_record_decides_the_mode():
    text = json.dumps({"source": "fl", "run_id": "r1", "mode": "full", "status": "ok"}) + "\n" + json.dumps({"source": "fl", "run_id": "r1", "mode": "incremental", "status": "ok"})
    assert cst.parse_collection_mode(text) == "incremental"


# ── reading the figures for one run ──────────────────────────────────────────────────────────


def test_counts_come_from_the_load_log_and_the_mode_from_the_collection_log():
    logs = _logs([IMPORT_SUMMARY, LOAD_RECORD], [COLLECTION_OK])
    figures, why = cst._read_fargate_filing_figures("arn:task/load", "arn:task/collect", {}, logs)
    assert why is None
    assert figures == {"bills_new": 12, "bills_updated": 3, "bills_noop": 40, "mode": "incremental"}
    assert set(logs.calls) == {_stream("load"), _stream("collect")}


def test_a_collection_log_that_cannot_be_read_still_gives_the_counts_with_no_mode():
    logs = _logs([IMPORT_SUMMARY], collection=False)
    figures, why = cst._read_fargate_filing_figures("arn:task/load", "arn:task/collect", {}, logs)
    assert why is None
    assert figures["bills_new"] == 12 and figures["mode"] is None


def test_a_mode_read_that_fails_still_gives_the_counts_with_no_mode():
    """The mode read is independent of the counts: whatever goes wrong in it, the measured counts stand."""
    logs = _logs([IMPORT_SUMMARY], [COLLECTION_OK])
    with patch.object(cst, "parse_collection_mode", side_effect=ValueError("boom")):
        figures, why = cst._read_fargate_filing_figures("arn:task/load", "arn:task/collect", {}, logs)
    assert why is None
    assert figures == {"bills_new": 12, "bills_updated": 3, "bills_noop": 40, "mode": None}


def test_a_load_log_with_no_bill_line_gives_no_figures_and_says_why():
    logs = _logs([LOAD_RECORD], [COLLECTION_OK])
    figures, why = cst._read_fargate_filing_figures("arn:task/load", "arn:task/collect", {}, logs)
    assert figures is None
    assert "bill" in why


def test_a_load_log_that_cannot_be_read_gives_no_figures_and_never_raises():
    logs = _logs([IMPORT_SUMMARY], [COLLECTION_OK], load=False)
    figures, why = cst._read_fargate_filing_figures("arn:task/load", "arn:task/collect", {}, logs)
    assert figures is None and why


def test_a_load_counts_parser_that_fails_never_fails_the_run():
    """The read is bookkeeping for a load that already succeeded: whatever goes wrong in it comes back as `why`."""
    logs = _logs([IMPORT_SUMMARY], [COLLECTION_OK])
    with patch.object(cst, "parse_load_counts", side_effect=ValueError("boom")):
        figures, why = cst._read_fargate_filing_figures("arn:task/load", "arn:task/collect", {}, logs)
    assert figures is None and "boom" in why


def test_no_load_task_id_gives_no_figures():
    figures, why = cst._read_fargate_filing_figures(None, "arn:task/collect", {}, _logs())
    assert figures is None and "load task" in why


def test_the_counts_are_never_taken_from_the_collection_log():
    logs = _logs([LOAD_RECORD], [IMPORT_SUMMARY, COLLECTION_OK])  # a bill line in the WRONG task's log
    figures, _ = cst._read_fargate_filing_figures("arn:task/load", "arn:task/collect", {}, logs)
    assert figures is None


# ── through a whole cloud scrape ─────────────────────────────────────────────────────────────


def _scrape(ecs, logs, *, load_responses=None):
    with (
        patch("ddp_sync.pipelines.cloud_scrape_trigger.resolve_rds_database_url", return_value=RDS),
        patch("ddp_sync.pipelines.openstates_scrape._alert_scrape_failure"),
    ):
        return cst.run_cloud_scrape(
            "fl", "session=2026", "/fake/root", _fargate_config(), ecs_client=ecs, logs_client=logs,
            subprocess_runner=lambda cmd, env: (_ for _ in ()).throw(AssertionError("a local load ran")),
        )


def _two_tasks(*describe):
    return TwoTaskEcs(["arn:task/collect", "arn:task/load"], describe_responses=list(describe))


def test_a_fargate_load_puts_its_figures_on_the_result():
    ecs = _two_tasks(_stopped_response(exit_code=0), _stopped_response(exit_code=0))
    result = _scrape(ecs, _logs([IMPORT_SUMMARY, LOAD_RECORD], [COLLECTION_OK]))
    assert result["success"] is True, result
    assert result["load_on_fargate"] is True
    assert result["filing_figures"] == {"bills_new": 12, "bills_updated": 3, "bills_noop": 40, "mode": "incremental"}
    assert "filing_figures_unreadable" not in result


def test_a_fargate_load_whose_log_has_no_bill_line_still_succeeds_and_says_why():
    ecs = _two_tasks(_stopped_response(exit_code=0), _stopped_response(exit_code=0))
    result = _scrape(ecs, _logs([LOAD_RECORD], [COLLECTION_OK]))
    assert result["success"] is True
    assert result["load_on_fargate"] is True
    assert "filing_figures" not in result
    assert "bill" in result["filing_figures_unreadable"]


def test_a_failed_load_has_no_filing_figures():
    ecs = _two_tasks(_stopped_response(exit_code=0), _stopped_response(exit_code=1))
    logs = _logs([IMPORT_SUMMARY], [COLLECTION_OK])
    result = _scrape(ecs, logs)
    assert result["success"] is False
    assert "filing_figures" not in result and "load_on_fargate" not in result
    assert logs.calls == []  # nothing is read for a run that failed


def test_a_resumed_fargate_load_reads_the_figures_of_its_recorded_load_task(monkeypatch):
    monkeypatch.setattr(cst.inflight_fargate_jobs, "clear", lambda run_id: None)
    ecs = FakeEcsClient(describe_responses=[_stopped_response(exit_code=0)])
    cfg = {**_fargate_config()["cloud_path"]["fargate"], "load_on_fargate": True}
    record = {"jurisdiction": "fl", "session_arg": "session=2026", "task_arn": "arn:task/collect",
              "fargate_cfg": cfg, "openstates_root": "/fake/root", "load_task_arn": "arn:task/load"}
    logs = _logs([REPLAY], [COLLECTION_OK])
    result = cst.resume_inflight_fargate_job("fl-1", record, ecs_client=ecs, logs_client=logs)
    assert result["success"] is True, result
    assert result["filing_figures"] == {"bills_new": 0, "bills_updated": 0, "bills_noop": 335, "mode": "incremental"}


def test_a_load_that_runs_here_not_on_fargate_reads_no_task_logs_and_marks_nothing(tmp_path):
    class Result:
        returncode, stderr = 0, b""

    logs = _logs()
    with (
        patch("ddp_sync.pipelines.cloud_scrape_trigger.resolve_rds_database_url", return_value=RDS),
        patch("ddp_sync.pipelines.openstates_scrape._alert_scrape_failure"),
    ):
        ecs = FakeEcsClient(run_task_response={"tasks": [{"taskArn": "arn:task/collect"}], "failures": []},
                            describe_responses=[_stopped_response(exit_code=0)])
        result = cst.run_cloud_scrape(
            "ut", None, str(tmp_path), _fargate_config(), ecs_client=ecs, logs_client=logs,
            subprocess_runner=lambda cmd, env: Result(),
        )
    assert result["success"] is True, result
    assert "load_on_fargate" not in result and "filing_figures" not in result
    assert logs.calls == []


# ── the history record ───────────────────────────────────────────────────────────────────────


def _stale_marker(tmp_path, key="fl_session_2026", contents="ok:99:9:9:full\n"):
    d = tmp_path / "logs" / "last-run"
    d.mkdir(parents=True)
    (d / f"{key}.imported").write_text(contents)
    return str(tmp_path)


async def _record(result, root):
    store = AsyncMock()
    store.get_run_history.return_value = []
    with patch("ddp_sync.services.redis_store.get_redis_store", return_value=store), \
         patch("ddp_sync.pipelines.openstates_scrape.logger") as log:
        await _check_sustained_blocking(
            "openstates_scrape", ["fl"], [result], {"openstates_root": root, "filing_activity": {"enabled": True}}
        )
    return store.append_run_history.call_args.args[2], log


def _fargate_result(**extra):
    return {"success": True, "jurisdiction": "fl session=2026", "load_on_fargate": True, **extra}


@pytest.mark.asyncio
async def test_a_fargate_runs_figures_are_folded_into_its_history_record_and_not_the_stale_marker(tmp_path):
    root = _stale_marker(tmp_path)  # an older EC2-path run's marker: 99 new, full
    figures = {"bills_new": 12, "bills_updated": 3, "bills_noop": 40, "mode": "incremental"}
    record, log = await _record(_fargate_result(filing_figures=figures), root)
    assert (record["bills_new"], record["bills_updated"], record["scrape_mode"]) == (12, 3, "incremental")
    assert record["bills_noop"] == 40
    assert [c for c in log.warning.call_args_list if "filing figures" in c.args[0]] == []


@pytest.mark.asyncio
async def test_a_replayed_fargate_load_records_zero_new_not_unmeasured(tmp_path):
    figures = {"bills_new": 0, "bills_updated": 0, "bills_noop": 335, "mode": "full"}
    record, _ = await _record(_fargate_result(filing_figures=figures), str(tmp_path))
    assert "bills_new" in record and record["bills_new"] == 0
    assert record["bills_noop"] == 335  # the replay is told apart from "nothing came in" by what stayed the same


@pytest.mark.asyncio
async def test_figures_with_no_readable_mode_record_the_counts_and_no_mode(tmp_path):
    figures = {"bills_new": 4, "bills_updated": 1, "bills_noop": 9, "mode": None}
    record, _ = await _record(_fargate_result(filing_figures=figures), str(tmp_path))
    assert record["bills_new"] == 4
    assert "scrape_mode" not in record


@pytest.mark.asyncio
async def test_figures_without_a_noop_count_record_no_noop_key_rather_than_none(tmp_path):
    record, _ = await _record(_fargate_result(filing_figures={"bills_new": 2, "bills_updated": 0, "mode": "full"}), str(tmp_path))
    assert record["bills_new"] == 2
    assert "bills_noop" not in record


@pytest.mark.asyncio
async def test_a_fargate_load_with_unreadable_figures_warns_once_and_never_reads_the_stale_marker(tmp_path):
    root = _stale_marker(tmp_path)
    result = _fargate_result(filing_figures_unreadable="the load task's log has no bill line")
    record, log = await _record(result, root)
    assert "bills_new" not in record  # the stale marker's 99 is not this run's figure
    warned = [c for c in log.warning.call_args_list if "no usable filing figures" in c.args[0]]
    assert len(warned) == 1
    assert "Fargate load" in warned[0].args[0] and "no bill line" in warned[0].args[0]


@pytest.mark.asyncio
async def test_a_run_that_did_not_load_on_fargate_still_reads_the_marker(tmp_path):
    root = _stale_marker(tmp_path, key="fl_session_2026", contents="ok:12:5:60:incremental\n")
    record, _ = await _record({"success": True, "jurisdiction": "fl session=2026"}, root)
    assert (record["bills_new"], record["scrape_mode"], record["bills_noop"]) == (12, "incremental", 60)
