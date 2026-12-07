"""SYNC-247: a version link with a space (Oklahoma, West Virginia) is made a valid URL before the broker sees it.

The broker's BillVersion write rejects a space with 400 "Enter a valid URL."; a rejected older-version write meant the
changelog could not resolve its compare_version, and a rejected latest-version write left the stored link empty so the
bill looked new on every run.
"""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from ddp_sync.pipelines.bill_version import BillVersionSyncService
from ddp_sync.services.broker_client import broker_valid_url, write_bill_version

OK_URL = "https://www.oklegislature.gov/cf_pdf/2025-26 ENGR/SB/SB998 ENGR.PDF"
OK_ENCODED = "https://www.oklegislature.gov/cf_pdf/2025-26%20ENGR/SB/SB998%20ENGR.PDF"
WV_URL = "https://www.wvlegislature.gov/Bill_Text_HTML/2026_SESSIONS/RS/bills/sb149 intr.docx"
WV_ENCODED = "https://www.wvlegislature.gov/Bill_Text_HTML/2026_SESSIONS/RS/bills/sb149%20intr.docx"


def test_spaces_are_percent_encoded():
    assert broker_valid_url(OK_URL) == OK_ENCODED
    assert broker_valid_url(WV_URL) == WV_ENCODED


@pytest.mark.parametrize(
    "url",
    [
        "https://le.utah.gov/Session/2026/bills/introduced/HB0068S01.pdf",
        "https://example.gov/a%20b/c.pdf?x=1&y=a%2Fb#frag",
        "https://example.gov/bill(1)~v2;p=1,2.pdf",
        "",
    ],
)
def test_valid_link_is_unchanged(url):
    assert broker_valid_url(url) == url


def test_encoding_twice_changes_nothing():
    assert broker_valid_url(broker_valid_url(OK_URL)) == OK_ENCODED


def test_no_space_remains():
    assert " " not in broker_valid_url(WV_URL + " tail")


@pytest.mark.asyncio
async def test_write_bill_version_sends_the_encoded_link():
    client = AsyncMock()
    response = MagicMock(status_code=201)
    response.json.return_value = {"id": 1, "created": True}
    client.post = AsyncMock(return_value=response)
    cm = MagicMock()
    cm.__aenter__ = AsyncMock(return_value=client)
    cm.__aexit__ = AsyncMock(return_value=False)
    settings = MagicMock(ddp_broker_api_base="http://localhost:8080", ddp_broker_api_token="t")
    with patch("ddp_sync.services.broker_client.get_settings", return_value=settings), patch(
        "ddp_sync.services.broker_client.httpx.AsyncClient", return_value=cm
    ):
        await write_bill_version(
            bill_openstates_id="abc", jurisdiction="OK", session_code="2025",
            version_date="2025-03-01", version_note="ENGR", text_url=OK_URL, media_type="application/pdf",
        )
    assert client.post.await_args.kwargs["json"]["text_url"] == OK_ENCODED


@pytest.mark.parametrize("raw,stored", [(OK_URL, OK_ENCODED), (WV_URL, WV_ENCODED)])
def test_stored_encoded_link_is_not_a_new_version(raw, stored):
    latest = {"date": "2025-03-01", "note": "ENGR", "links": [{"url": raw, "media_type": "application/pdf"}]}
    cached = {"version_date": "2025-03-01", "version_note": "ENGR", "text_url": stored}
    assert BillVersionSyncService._is_newer_version(latest, cached) is False


def test_a_changed_link_is_still_a_new_version():
    latest = {"date": "2025-03-01", "note": "ENGR", "links": [{"url": WV_URL, "media_type": "application/pdf"}]}
    cached = {"version_date": "2025-03-01", "version_note": "ENGR", "text_url": OK_ENCODED}
    assert BillVersionSyncService._is_newer_version(latest, cached) is True
