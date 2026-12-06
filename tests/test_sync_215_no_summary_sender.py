"""SYNC-215: SYNC-200's sender of the legislature's own summary is gone. Guard: with the manifest key present (Oregon
still carries it) or absent, every artifact type dispatches to LegBot exactly what it did before SYNC-200 existed, the
payload has no `legislature_summary`, and the manifest reader ignores the extra key without failing. Fakes only."""

from __future__ import annotations

import contextlib
import copy
from unittest.mock import AsyncMock, patch

import pytest

from ddp_sync.pipelines import bill_artifact_generation as gen
from ddp_sync.services import jurisdiction_enrollment as je
from ddp_sync.services.legbot_client import dispatch_bill_question
from tests import sync157_manifest

TEXT = "THE FULL TEXT OF THE BILL, LONG ENOUGH TO READ"
KWARGS = {
    "bill_openstates_id": "8d71a94e-0000-0000-0000-000000000001",
    "jurisdiction": "OR",
    "session_code": "2026R1",
    "version_date": "2026-01-05",
    "version_note": "Introduced",
}


def _manifest_with_key():
    manifest = copy.deepcopy(sync157_manifest.MANIFEST)
    manifest.setdefault("or", copy.deepcopy(manifest["fl"]))
    manifest["or"]["enrollment"]["legbot_send_abstract"] = True  # as the real manifest still has it
    return manifest


@pytest.mark.asyncio
async def test_payload_is_exactly_the_pre_sync_200_payload():
    with patch("ddp_sync.services.legbot_client._dispatch_and_await", new=AsyncMock(return_value={})) as send:
        await dispatch_bill_question(TEXT, "summary_500char")
    assert send.await_args.args[0] == {"bill_source": TEXT, "question_type": "summary_500char", "caller": "ddp_sync"}


@pytest.mark.asyncio
async def test_dispatch_bill_question_no_longer_takes_a_summary():
    with pytest.raises(TypeError):
        await dispatch_bill_question(TEXT, "summary_500char", legislature_summary="x")


@pytest.mark.asyncio
@pytest.mark.parametrize("with_key", [False, True])
@pytest.mark.parametrize("artifact_type", sorted(gen._ARTIFACT_TYPE_TO_QUESTION_TYPE))
async def test_every_artifact_type_dispatches_the_plain_text_only(tmp_path, monkeypatch, artifact_type, with_key):
    if with_key:
        sync157_manifest.use(tmp_path, monkeypatch, manifest=_manifest_with_key())
    answer = {"answer": {"text": "ok", "insufficient_information": False, "org_types": [], "frame": "x"},
              "backend": "mlx"}
    with patch.object(gen, "get_archived_bill_text", new=AsyncMock(return_value=TEXT)) as plain, \
            patch.object(gen, "_bill_topics_taxonomy",
                         new=AsyncMock(return_value={"version": "v", "max_topics": 3, "topics": ["A"]})), \
            patch.object(gen, "dispatch_bill_question", new=AsyncMock(return_value=answer)) as dispatch, \
            patch.object(gen, "write_bill_artifact", new=AsyncMock(return_value={"id": 1})), \
            contextlib.suppress(Exception):  # the content step after dispatch is not under test; the dispatch call is
        await gen.generate_and_store_bill_artifact(**KWARGS, artifact_type=artifact_type)
    plain.assert_awaited_once()
    dispatch.assert_awaited_once()
    assert dispatch.await_args.args == (TEXT, gen._ARTIFACT_TYPE_TO_QUESTION_TYPE[artifact_type])
    assert set(dispatch.await_args.kwargs) == {"topic_list"}


def test_the_manifest_reader_ignores_the_extra_key(tmp_path, monkeypatch):
    root = sync157_manifest.use(tmp_path, monkeypatch, manifest=_manifest_with_key())
    assert je.is_enrolled("cloud_path", "or", root) in (True, False)  # still answers, no KeyError
    assert je.manifest_codes("embedding", root) is not None
    assert "legbot_send_abstract" not in je._FEATURES  # the reader does not know the key, so it never reads it
