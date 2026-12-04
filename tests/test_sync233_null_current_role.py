"""SYNC-233: a person whose `current_role` is null (a member elected but not started, a retired person) must not crash.

api-v3 publishes `"current_role": null` for such a person. `person.get("current_role", {})` only defaults a MISSING key, so
the None reached `.get("org_classification")` and raised: uncaught in fetch_legislator_by_id, and a "Failed to process
legislator" skip in fetch_legislators.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from ddp_sync.config import SyncSettings
from ddp_sync.ingestion.sources.openstates import OpenStatesSource

LOCAL = "http://localhost:8002"
MODULE = "ddp_sync.ingestion.sources.openstates"


def _source():
    return OpenStatesSource(SyncSettings(cams_api_token="x", local_openstates_api_base=LOCAL, local_openstates_api_key=""))


def _client(results):
    client = AsyncMock()
    resp = MagicMock(status_code=200)
    resp.json.return_value = {"results": results}
    resp.raise_for_status = MagicMock()
    client.get.return_value = resp
    cm = MagicMock()
    cm.__aenter__ = AsyncMock(return_value=client)
    cm.__aexit__ = AsyncMock(return_value=False)
    return patch(f"{MODULE}.httpx.AsyncClient", return_value=cm)


def _person(**role):
    person = {
        "id": "ocd-person/1",
        "name": "Pending Member",
        "party": "Democratic",
        "jurisdiction": {"id": "ocd-jurisdiction/country:us/state:fl/government", "classification": "state"},
    }
    if role.get("missing"):
        return person
    person["current_role"] = role.get("value")
    return person


@pytest.mark.asyncio
@pytest.mark.parametrize("person", [_person(value=None), _person(missing=True)], ids=["null", "missing"])
async def test_by_id_fetch_of_a_person_with_no_current_role_returns_a_document(person):
    with _client([person]):
        doc = await _source().fetch_legislator_by_id("ocd-person/1")
    assert doc is not None
    assert not doc.metadata.extra.get("chamber") and not doc.metadata.extra.get("district")


@pytest.mark.asyncio
@pytest.mark.parametrize("person", [_person(value=None), _person(missing=True)], ids=["null", "missing"])
async def test_by_jurisdiction_loop_keeps_a_person_with_no_current_role(person):
    with _client([person]):
        docs = [d async for d in _source().fetch_legislators("fl")]
    assert len(docs) == 1


@pytest.mark.asyncio
async def test_a_person_with_a_current_role_keeps_chamber_and_district():
    person = _person(value={"org_classification": "upper", "district": "7", "title": "Senator"})
    with _client([person]):
        by_id = await _source().fetch_legislator_by_id("ocd-person/1")
    with _client([person]):
        loop = [d async for d in _source().fetch_legislators("fl")]
    for doc in (by_id, *loop):
        assert doc.metadata.extra["chamber"] == "upper" and doc.metadata.extra["district"] == "7"
