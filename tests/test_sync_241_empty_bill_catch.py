"""SYNC-241: an empty bill shell never goes to LegBot. One readable-text rule (`bill_text_is_readable`), applied at every read,
at the session run, at the on-demand route and at the dispatch itself, with no state and no label in it.

Fixtures are ids and sizes from the 2026-12-05 measurement of all 97,948 bills (no long bill text is kept here): Massachusetts
S 3254 (page markers only), HD 4307 (14 characters, "(no text)"), H 553 (a "draft being worked on" line, 33 after the markers,
passes at 25), H 1722 (a 48-character real repeal bill, must pass), Montana LC 1106 (a draft request with no version) and LC 858
(a bill with a version and no text), Nevada SB 1 (247 characters, must pass). The same table goes into the ddp-agents ticket
(AGENTS-314) so the two limits cannot drift."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from ddp_sync.api.auth import api_key_auth
from ddp_sync.api.routes.triggers import router
from ddp_sync.config import SyncSettings
from ddp_sync.pipelines import bill_artifact_generation as gen
from ddp_sync.pipelines import bill_artifact_redo as redo
from ddp_sync.pipelines import session_pipeline_runner as spr
from ddp_sync.services import legbot_client
from ddp_sync.services.legbot_client import EmptyBillTextError, dispatch_bill_changelog, dispatch_bill_question
from ddp_sync.services.local_openstates_client import (
    MIN_BILL_TEXT_CHARS,
    BillLightRead,
    _latest_raw_text,
    bill_text_is_readable,
    empty_bill_reason,
    get_archived_version_transitions,
    get_bill_version_document_text,
    get_empty_bill_reason,
)

LOCAL = "ddp_sync.services.local_openstates_client"
SPR = "ddp_sync.pipelines.session_pipeline_runner"
GEN = "ddp_sync.pipelines.bill_artifact_generation"


def _chars(n: int) -> str:
    """A text of exactly n non-whitespace characters, spread over words so it reads like text."""
    return " ".join(["abcde"] * (n // 5) + (["x" * (n % 5)] if n % 5 else []))


# The shared fixture table: (name, text, readable at the limit of 25)
TABLE = [
    ("empty", "", False),
    ("whitespace only", "   \n\t", False),
    ("page markers only", "1 of 3\n2 of 3", False),
    ("MA S 3254: markers 'of 2' only", "of 2\nof 2", False),
    ("MA HD 4307: '(no text)' between markers", "of 1\n(no text)\nof 1", False),
    ("24 characters", _chars(24), False),
    ("25 characters", _chars(25), True),
    ("MA H 553: 33 characters after the markers", "of 1\nDRAFT BEING WORKED ON BY HOUSE COUNSEL.\nof 1", True),
    ("MA H 1722: a real 48-character repeal bill", _chars(48), True),
    ("NV SB 1: 247 characters", _chars(247), True),
]


@pytest.mark.parametrize("name,text,readable", TABLE, ids=[row[0] for row in TABLE])
def test_the_shared_fixture_table(name, text, readable):
    assert bill_text_is_readable(text) is readable


def test_the_limit_is_25():
    assert MIN_BILL_TEXT_CHARS == 25


@pytest.mark.parametrize("not_text", [None, 0, b"abc", ["x" * 40]])
def test_a_value_that_is_not_a_string_is_not_readable(not_text):
    assert bill_text_is_readable(not_text) is False


def test_a_page_marker_inside_a_real_line_is_not_removed():
    """Only a line that is JUST a marker goes: "Section 1 of 3 is amended" keeps its words."""
    assert bill_text_is_readable("Section 1 of 3 is amended to read:") is True
    assert bill_text_is_readable("of 2\nSection 1 of 3 is amended to read as follows:\nof 2") is True
    assert bill_text_is_readable("12 of 40\n" * 10) is False


# --- the readers: one rule, every accessor -------------------------------------------------------------------------------


def _bill(*versions):
    return {"versions": list(versions)}


def _version(text, note="Introduced", **extra):
    link = {"url": f"https://x/{note}"}
    if text is not None:
        link["raw_text"] = text
    return {"note": note, "date": "", "current_document_id": f"doc:{note}", "links": [link], **extra}


REAL = _chars(300)


def test_latest_raw_text_returns_readable_text_and_none_for_the_rest():
    assert _latest_raw_text(_bill(_version(REAL))) == REAL
    assert _latest_raw_text(_bill(_version("of 2\nof 2"))) is None  # truthy, but not readable
    assert _latest_raw_text(_bill(_version(_chars(24)))) is None
    assert _latest_raw_text(_bill(_version(REAL, "A"), _version(None, "B"))) is None  # latest only, no fallback
    assert _latest_raw_text(_bill()) is None


def test_empty_bill_reason_names_which_rule_fired():
    assert empty_bill_reason(_bill()) == "no_version"  # Montana LC 1106
    assert empty_bill_reason(_bill(_version(None))) == "no_text"  # Montana LC 858
    assert empty_bill_reason(_bill(_version("of 1\n(no text)\nof 1"))) == "text_too_short"  # MA HD 4307
    assert empty_bill_reason(_bill(_version(REAL, "A"), _version(None, "B"))) == "newest_text_pending"  # SYNC-289 split the old "no_text"
    assert empty_bill_reason(_bill(_version(_chars(48)))) is None  # MA H 1722


class _Settings:
    local_openstates_api_base = "http://localhost:8002"
    cams_api_token = "cams"  # a host with CAMS access (the Mac): the route answers the local api-v3
    rds_openstates_api_base = ""
    rds_openstates_api_key = ""
    local_openstates_api_key = ""


def _client_returning(response=None, error=None):
    client = AsyncMock()
    client.get = AsyncMock(return_value=response, side_effect=error)
    context = MagicMock()
    context.__aenter__ = AsyncMock(return_value=client)
    context.__aexit__ = AsyncMock(return_value=False)
    return context


def _answer(status, body=None):
    response = MagicMock(status_code=status)
    response.json.return_value = body
    return response


async def _reason_for(context):
    with patch(f"{LOCAL}.get_settings", return_value=_Settings()), patch.object(httpx, "AsyncClient", return_value=context):
        return await get_empty_bill_reason("some-uuid")


@pytest.mark.asyncio
async def test_get_empty_bill_reason_reads_a_shell_and_stays_quiet_when_api_v3_cannot_answer():
    assert await _reason_for(_client_returning(_answer(200, _bill()))) == "no_version"
    assert await _reason_for(_client_returning(_answer(200, _bill(_version(REAL))))) is None
    # an outage or a missing bill is not "empty": the bill goes on exactly as before
    assert await _reason_for(_client_returning(_answer(404))) is None
    assert await _reason_for(_client_returning(_answer(500))) is None
    assert await _reason_for(_client_returning(error=httpx.ConnectError("down"))) is None
    bad_json = MagicMock(status_code=200)
    bad_json.json.side_effect = ValueError("not json")
    assert await _reason_for(_client_returning(bad_json)) is None


@pytest.mark.asyncio
async def test_get_empty_bill_reason_on_ec2_reads_the_rds_api_v3_not_localhost():
    """SYNC-244: the conftest stub hides this reader from every other test, so its route is proved here, with the real
    function (imported at the top of this file)."""
    ec2 = _Settings()
    ec2.cams_api_token = ""
    ec2.rds_openstates_api_base = "http://rds-api-v3.internal:8002"
    ec2.rds_openstates_api_key = "rds-key"
    context = _client_returning(_answer(200, _bill(_version(REAL))))
    with patch(f"{LOCAL}.get_settings", return_value=ec2), patch.object(httpx, "AsyncClient", return_value=context):
        await get_empty_bill_reason("some-uuid")
    call = context.__aenter__.return_value.get.call_args
    assert call.args[0] == "http://rds-api-v3.internal:8002/bills/ocd-bill/some-uuid"
    assert call.kwargs["headers"] == {"x-api-key": "rds-key"}


@pytest.mark.asyncio
async def test_the_version_document_reader_gives_none_for_unreadable_text():
    for text, expected in ((_chars(24), None), ("of 1\nof 1", None), (REAL, REAL)):
        body = _bill({"note": "N", "date": "D", "links": [{"url": "u", "raw_text": text}]})
        with patch(f"{LOCAL}.get_settings", return_value=_Settings()), \
                patch.object(httpx, "AsyncClient", return_value=_client_returning(_answer(200, body))):
            assert await get_bill_version_document_text("id", version_note="N", version_date="D", source_url="u") == expected


async def _transitions(*versions):
    with patch(f"{LOCAL}.get_settings", return_value=_Settings()), \
            patch.object(httpx, "AsyncClient", return_value=_client_returning(_answer(200, _bill(*versions)))):
        return await get_archived_version_transitions("some-uuid")


@pytest.mark.asyncio
async def test_sync_240_both_texts_readable_an_empty_comparison_is_still_a_hop():
    """The order of the two questions: readable texts first, only then the comparison. `""` between two readable texts is
    "no change to the law text" and keeps its row."""
    result = await _transitions(_version(REAL, "Introduced"), _version(REAL, "Chapter 55", diff_from_previous_version="",
                                                                     diff_baseline_id="doc:Introduced"))
    [transition] = result["transitions"]
    assert transition["diff_source"] == ""


@pytest.mark.asyncio
async def test_an_empty_comparison_beside_an_unreadable_text_is_an_empty_bill_not_a_hop():
    old_empty = await _transitions(_version("of 1\nof 1", "Introduced"),
                                   _version(REAL, "Chapter 55", diff_from_previous_version="", diff_baseline_id="doc:Introduced"))
    new_empty = await _transitions(_version(REAL, "Introduced"),
                                   _version(_chars(10), "Chapter 55", diff_from_previous_version="", diff_baseline_id="doc:Introduced"))
    assert old_empty is None and new_empty is None


@pytest.mark.asyncio
async def test_a_real_diff_with_an_unreadable_new_text_is_skipped_too():
    result = await _transitions(_version(REAL, "Introduced"),
                                _version(None, "Chapter 55", diff_from_previous_version="--- a\n+++ b\n", diff_baseline_id="doc:Introduced"))
    assert result is None


# --- the dispatch itself (layer 3) ---------------------------------------------------------------------------------------


@pytest.mark.asyncio
@pytest.mark.parametrize("text", ["", "   ", "of 2\nof 2", _chars(24)])
async def test_a_question_dispatch_refuses_unreadable_text_before_any_cams_task(text):
    with patch.object(legbot_client, "_dispatch_and_await", new=AsyncMock()) as send:
        with pytest.raises(EmptyBillTextError):
            await dispatch_bill_question(text, "bill_summary")
    send.assert_not_awaited()


@pytest.mark.asyncio
async def test_a_question_dispatch_sends_readable_text():
    with patch.object(legbot_client, "_dispatch_and_await", new=AsyncMock(return_value={"answer": {}})) as send:
        await dispatch_bill_question(_chars(25), "bill_summary")
    send.assert_awaited_once()


@pytest.mark.asyncio
async def test_a_changelog_dispatch_checks_the_old_text_and_never_the_diff():
    with patch.object(legbot_client, "_dispatch_and_await", new=AsyncMock(return_value={"answer": {}})) as send:
        with pytest.raises(EmptyBillTextError):
            await dispatch_bill_changelog(_chars(10), "--- a\n+++ b\n")
        send.assert_not_awaited()
        # SYNC-240: an empty diff (two readable, identical texts) is a real hop and is sent
        await dispatch_bill_changelog(REAL, "")
        await dispatch_bill_changelog(REAL, "x")  # a tiny diff is also fine
    assert send.await_count == 2


def test_the_refusal_is_a_dispatch_error_so_existing_handlers_still_catch_it():
    assert issubclass(EmptyBillTextError, legbot_client.LegBotDispatchError)


# --- a bill_text_empty decline (PR B, later) is not a failure ------------------------------------------------------------

EMPTY_DECLINE = {"answer": {"insufficient_information": True, "reason": "bill_text_empty"}, "backend": "mlx"}
KWARGS = {"bill_openstates_id": "8d71a94e-0000-0000-0000-000000000241", "jurisdiction": "MT", "session_code": "2027",
          "version_date": "2027-01-05", "version_note": "Introduced"}


@pytest.mark.asyncio
async def test_a_bill_text_empty_decline_writes_nothing_and_is_not_applicable():
    with patch(f"{GEN}.get_archived_bill_text", new=AsyncMock(return_value=REAL)), \
            patch(f"{GEN}.dispatch_bill_question", new=AsyncMock(return_value=EMPTY_DECLINE)), \
            patch(f"{GEN}.write_bill_artifact", new=AsyncMock()) as write:
        result = await gen.generate_and_store_bill_artifact(**KWARGS, artifact_type="bill_summary")
    assert result == {"status": "not_applicable"}
    write.assert_not_awaited()


@pytest.mark.asyncio
async def test_any_other_decline_is_still_a_failed_row():
    other = {"answer": {"insufficient_information": True, "reason": "something_else"}, "backend": "mlx"}
    with patch(f"{GEN}.get_archived_bill_text", new=AsyncMock(return_value=REAL)), \
            patch(f"{GEN}.dispatch_bill_question", new=AsyncMock(return_value=other)), \
            patch(f"{GEN}.write_bill_artifact", new=AsyncMock(return_value={"id": 1})) as write:
        result = await gen.generate_and_store_bill_artifact(**KWARGS, artifact_type="bill_summary")
    assert result["status"] == "failed"
    assert write.await_args.kwargs["status"] == "failed"


@pytest.mark.asyncio
async def test_a_bill_text_empty_changelog_decline_writes_nothing_even_for_a_real_diff():
    """Different reason from `diff_unavailable` (which the SYNC-240 branch only honours for an empty diff)."""
    class Store:
        async def set_legbot_task(self, *a, **k):
            pass

        async def delete_legbot_task(self, *a, **k):
            pass

    resolved = {"transitions": [{"old_bill_source": REAL, "diff_source": "--- a\n+++ b\n@@ -1 +1 @@\n-x\n+y\n",
                                 "old_version_date": "", "old_version_note": "Introduced",
                                 "new_version_date": KWARGS["version_date"], "new_version_note": KWARGS["version_note"]}],
                "versions": [{"date": "", "note": "Introduced"},
                             {"date": KWARGS["version_date"], "note": KWARGS["version_note"]}]}
    with patch(f"{GEN}.get_redis_store", return_value=Store()), \
            patch(f"{GEN}.get_archived_version_transitions", new=AsyncMock(return_value=resolved)), \
            patch(f"{GEN}.dispatch_bill_changelog", new=AsyncMock(return_value=EMPTY_DECLINE)), \
            patch(f"{GEN}.write_bill_artifact", new=AsyncMock()) as write:
        result = await gen.generate_and_store_bill_changelog(
            bill_openstates_id=KWARGS["bill_openstates_id"], jurisdiction="MT", session_code="2027",
            version_date=KWARGS["version_date"], version_note=KWARGS["version_note"])
    assert result["status"] == "not_applicable"
    write.assert_not_awaited()


@pytest.mark.asyncio
async def test_the_redo_route_counts_an_empty_text_decline_as_skipped_and_keeps_the_old_row():
    row = {"id": 9, "bill_openstates_id": KWARGS["bill_openstates_id"], "jurisdiction": "MT", "session": "2027",
           "version_date": KWARGS["version_date"], "version_note": KWARGS["version_note"]}
    with patch(f"{GEN}.get_archived_bill_text", new=AsyncMock(return_value=REAL)), \
            patch(f"{GEN}.dispatch_bill_question", new=AsyncMock(return_value=EMPTY_DECLINE)), \
            patch(f"{GEN}.write_bill_artifact", new=AsyncMock()) as write:
        outcome = await redo._redo_one(row, artifact_type="bill_summary", broker_api_base=None, broker_api_token=None)
    assert outcome == "skipped"
    write.assert_not_awaited()


# --- the session run (layer 2) -------------------------------------------------------------------------------------------

pytestmark_runner = pytest.mark.usefixtures("legbot_stand_in_manifest")

_VERSION = {"version_date": "2027-01-05", "version_note": "Introduced", "bill_title": "A bill",
            "chamber_classification": "lower", "jurisdiction_classification": "state"}


def _candidate(n: int) -> dict:
    return {"gov_id": f"LC {n}", "bill_openstates_id": f"a042e904-0000-0000-0000-{n:012d}", "session_code": "2027",
            "live_url_fallback": "u"}


class _Run:
    """One run_legbot_pipeline call with everything outside it stood in for, and a record of what was reached."""

    def __init__(self, reasons):
        self.reasons = reasons  # bill id -> reason or None
        self.coverage = AsyncMock(return_value=None)
        self.version = AsyncMock(return_value=_VERSION)
        self.generate = AsyncMock(return_value={"status": "complete"})
        self.write = AsyncMock()
        self.ensure = AsyncMock()

    async def __call__(self, jurisdiction="fl", candidates=(), dry_run=False):
        async def reason(bill_id):
            return BillLightRead(self.reasons.get(bill_id), None)  # SYNC-273: the run reads both from one call

        spr._legbot_line = None
        spr._check_line = None
        with patch(f"{SPR}.get_bill_light_read", new=reason), patch(f"{SPR}.get_bill_artifacts", new=self.coverage), \
                patch(f"{SPR}.get_current_version_identity", new=self.version), \
                patch(f"{SPR}.get_archived_bill_text", new=AsyncMock(return_value=REAL)), \
                patch(f"{SPR}.ensure_bill_exists", new=self.ensure), \
                patch(f"{SPR}.generate_and_store_bill_artifact", new=self.generate), \
                patch(f"{GEN}.write_bill_artifact", new=self.write), \
                patch(f"{SPR}.get_settings", return_value=SyncSettings(replica_freshness_check_enabled=False)):
            return await spr.run_legbot_pipeline(
                jurisdiction, "2027", ["bill_summary"], False, 10, include_concept_statements=False, dry_run=dry_run,
                retry_failed=False, bill_candidates=list(candidates))


@pytest.mark.asyncio
@pytest.mark.parametrize("reason", ["no_version", "no_text", "text_too_short"])
async def test_an_empty_shell_is_skipped_before_any_read_or_dispatch_and_nothing_is_written(reason, legbot_stand_in_manifest):
    run = _Run({_candidate(1)["bill_openstates_id"]: reason})
    summary = await run(candidates=[_candidate(1)])
    [bill] = summary["results"]
    assert bill["skipped_empty_bill"] == reason
    assert (bill["artifacts_failed"], bill["artifacts_generated"], bill["error"]) == ([], [], None)  # not a failed bill
    assert summary["bills_skipped_empty"] == 1
    assert spr._bill_outcome(bill) == "skipped"
    for untouched in (run.coverage, run.version, run.generate, run.write, run.ensure):
        untouched.assert_not_awaited()


@pytest.mark.asyncio
async def test_a_real_bill_beside_a_shell_still_goes_through_and_only_the_shell_is_counted(legbot_stand_in_manifest):
    run = _Run({_candidate(1)["bill_openstates_id"]: "no_version"})
    summary = await run(candidates=[_candidate(1), _candidate(2)])
    by_id = {r["gov_id"]: r for r in summary["results"]}
    assert by_id["LC 1"]["skipped_empty_bill"] == "no_version"
    assert by_id["LC 2"]["skipped_empty_bill"] is None and by_id["LC 2"]["artifacts_generated"] == ["bill_summary"]
    assert summary["bills_skipped_empty"] == 1
    run.generate.assert_awaited_once()


@pytest.mark.asyncio
async def test_the_skip_is_the_same_for_every_state_and_nothing_enrols_around_it(legbot_stand_in_manifest):
    """Content rule only: no state code and no label. Two different states, one shell each, both skipped."""
    for state in ("fl", "va"):
        run = _Run({_candidate(1)["bill_openstates_id"]: "no_text"})
        summary = await run(jurisdiction=state, candidates=[_candidate(1)])
        assert summary["bills_skipped_empty"] == 1, state
        run.generate.assert_not_awaited()


@pytest.mark.asyncio
async def test_a_text_that_arrives_later_is_generated_on_the_next_run(legbot_stand_in_manifest):
    """Nothing was written, so nothing needs resetting: the same bill, now readable, is simply processed."""
    bill = _candidate(1)
    first = _Run({bill["bill_openstates_id"]: "no_text"})
    assert (await first(candidates=[bill]))["bills_skipped_empty"] == 1
    second = _Run({})  # the archive stored the text meanwhile
    summary = await second(candidates=[bill])
    assert summary["bills_skipped_empty"] == 0 and summary["results"][0]["artifacts_generated"] == ["bill_summary"]
    second.generate.assert_awaited_once()


@pytest.mark.asyncio
async def test_a_dispatch_that_refuses_empty_text_counts_as_not_applicable_not_failed(legbot_stand_in_manifest):
    """Defence in depth: a caller that got past the read still never makes a failed bill."""
    run = _Run({})
    run.generate = AsyncMock(side_effect=EmptyBillTextError("bill_source is not readable"))
    summary = await run(candidates=[_candidate(1)])
    [bill] = summary["results"]
    assert bill["artifacts_not_applicable"] == ["bill_summary"] and bill["artifacts_failed"] == []
    assert spr._bill_outcome(bill) == "skipped"


def test_a_skipped_empty_bill_reads_as_skipped_in_ddp_sync_status_whatever_else_the_result_holds():
    assert spr._bill_outcome({"skipped_empty_bill": "no_version", "error": "x"}) == "skipped"
    assert spr._bill_outcome({"skipped_empty_bill": None, "error": "x"}) == "failed"


# --- the on-demand route -------------------------------------------------------------------------------------------------

_PAYLOAD = {"bill_openstates_id": "a042e904-0000-0000-0000-000000001106", "jurisdiction": "MT", "session_code": "2027",
            "bill_source": "https://example.test/x.pdf", "artifact_type": "bill_summary"}


def _client():
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[api_key_auth] = lambda: "test-token"
    return TestClient(app)


def _settings():
    return SyncSettings(cams_base_url="http://localhost:8000", cams_artifacts_dir="/tmp/artifacts",
                        ondemand_broker_api_base_dev="http://localhost:8080", ondemand_broker_api_token_dev="dev-token")


@pytest.mark.parametrize("reason", ["no_version", "no_text", "text_too_short"])
def test_the_on_demand_route_answers_409_before_a_placeholder_can_be_written(reason):
    with patch("ddp_sync.api.routes.triggers.get_settings", return_value=_settings()), \
            patch(f"{LOCAL}.get_empty_bill_reason", new=AsyncMock(return_value=reason)), \
            patch(f"{LOCAL}.get_current_version_identity", new=AsyncMock(return_value=_VERSION)) as identity, \
            patch(f"{GEN}.dispatch_and_record_bill_artifact", new=AsyncMock()) as record, \
            patch(f"{GEN}.write_bill_artifact", new=AsyncMock()) as write:
        response = _client().post("/trigger/legbot-analyze-bill", json=_PAYLOAD, headers={"X-DDP-Environment": "dev"})
    assert response.status_code == 409
    assert response.json()["detail"] == {"error": "empty_bill", "reason": reason, "bill_openstates_id": _PAYLOAD["bill_openstates_id"]}
    for untouched in (identity, record, write):
        untouched.assert_not_awaited()  # no placeholder, no pending row, no dispatch


def test_the_on_demand_route_still_accepts_a_bill_with_readable_text():
    with patch("ddp_sync.api.routes.triggers.get_settings", return_value=_settings()), \
            patch(f"{LOCAL}.get_empty_bill_reason", new=AsyncMock(return_value=None)), \
            patch(f"{LOCAL}.get_current_version_identity", new=AsyncMock(return_value=_VERSION)), \
            patch(f"{GEN}.dispatch_and_record_bill_artifact", new=AsyncMock()) as record:
        response = _client().post("/trigger/legbot-analyze-bill", json=_PAYLOAD, headers={"X-DDP-Environment": "dev"})
    assert response.status_code == 202 and response.json()["status"] == "pending"
    record.assert_awaited_once()


def test_when_api_v3_cannot_answer_the_route_writes_no_placeholder_either():
    """pm-review: "cannot tell" (None from the empty-bill read) is not "readable". The version read that follows fails the same
    way, so the route answers 404 and nothing is written; only a blip between the two reads could pass (a narrow race, below)."""
    with patch("ddp_sync.api.routes.triggers.get_settings", return_value=_settings()), \
            patch(f"{LOCAL}.get_empty_bill_reason", new=AsyncMock(return_value=None)), \
            patch(f"{LOCAL}.get_current_version_identity", new=AsyncMock(return_value=None)), \
            patch(f"{GEN}.dispatch_and_record_bill_artifact", new=AsyncMock()) as record:
        response = _client().post("/trigger/legbot-analyze-bill", json=_PAYLOAD, headers={"X-DDP-Environment": "dev"})
    assert response.status_code == 404
    record.assert_not_awaited()
