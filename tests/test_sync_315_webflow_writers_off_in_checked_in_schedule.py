"""SYNC-315: the checked-in config/sync_schedule.yaml has every Webflow CMS writer off.

Webflow retires on 2027-01-01. Production's host settings already keep these writers off,
but a release over a hand-edited live file must not be able to switch one back on, so the
rule is pinned on the REAL file (not an inline yaml string). Flow 2 (the Pinecone version
check) stays on: it is not a Webflow write.
"""

from __future__ import annotations

from pathlib import Path

import yaml

_SCHEDULE = Path(__file__).resolve().parent.parent / "config" / "sync_schedule.yaml"


def _cfg() -> dict:
    return yaml.safe_load(_SCHEDULE.read_text())


def test_bill_status_writes_to_webflow_are_off_and_version_check_stays_on():
    bill_sync = _cfg()["bill_sync"]
    assert bill_sync["webflow_status"]["enabled"] is False
    assert bill_sync["version_check"]["enabled"] is True


def test_version_check_suppresses_its_webflow_update():
    assert _cfg()["bill_version_check"]["skip_webflow_update"] is True


def test_legislator_bio_sync_and_photo_upload_are_off():
    bio = _cfg()["legislator_bio_sync"]
    assert bio["enabled"] is False
    assert bio["upload_photos"] is False
