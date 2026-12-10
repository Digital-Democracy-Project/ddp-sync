"""SYNC-258 (PLAN-municipal-pilot-dc.md, section 8 Phase 1(d); decision Q2 of 2026-12-08): a manifest key is opaque.

A city's key is lowercase state-plus-place (`dc` and the states unchanged). ddp-sync reads a key from the manifest and passes it
on; it never assumes two letters. The audit (the PR body) found three places that did: the bill-artifact-redo body (length 2),
the cookie-publish route (`^[a-z]{2}$`) and the backfill route (no check at all, and the key goes into a Fargate command
line). This file shows (1) the one shape check, (2) that a PLACEHOLDER place key (`zz-placeville`, not a real city) travels the
same code paths as a state: the manifest readers, the scheduler's job id, the timing rule, the LegBot allow list, the pipeline
lock, and the manual scrape, archive, backfill and redo routes, and (3) that every existing key answers as before.
"""

from __future__ import annotations

import copy
import tempfile
import textwrap
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from ddp_sync.api.auth import api_key_auth
from ddp_sync.api.routes.triggers import router
from ddp_sync.pipelines import openstates_scrape as scrape
from ddp_sync.scheduler import UpdateScheduler
from ddp_sync.services import jurisdiction_enrollment as je

from .sync157_manifest import MANIFEST, use

PLACE = "zz-placeville"  # a placeholder, not a real city: the shape the plan's Q2 names (<state>-<place>)


def _manifest_with_place(status="scraping"):
    data = copy.deepcopy(MANIFEST)
    entry = copy.deepcopy(data["fl"])
    entry["name"] = "Placeville"
    entry["status"] = status
    entry["archive"]["enabled"] = True
    for field in ("cloud_path", "embedding", "legbot_replica", "search_refresh", "broker_bill_event_signal"):
        entry["enrollment"][field] = True
    entry["scrape"]["sweep_import"] = True
    entry["scrape"]["timeout_s"] = 1234
    data[PLACE] = entry
    return data


@pytest.fixture
def with_place(tmp_path, monkeypatch):
    use(tmp_path, monkeypatch, _manifest_with_place())


# --- 1. the shape check --------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("key", sorted(MANIFEST) + ["dc", "usa", "US", PLACE, "ca-san-jose", "ny-new-york-city", "zz-a1"])
def test_every_existing_key_and_a_place_key_is_well_formed(key):
    assert je.is_valid_key(key)


@pytest.mark.parametrize("key", [
    "", " ", "-zz", "zz-", "zz--placeville", "zz/placeville", "zz:placeville", "zz placeville", "../fl", "1zz", "zz_placeville",
    "zz.placeville", "zz-placeville\n", " fl", "x" * 65, None, 5, ["fl"], "--rm",
])
def test_a_malformed_key_is_refused(key):
    assert not je.is_valid_key(key)


# --- 2. a place key through the same paths -------------------------------------------------------------------------------


def test_the_manifest_readers_answer_for_a_place_key_like_for_a_state(with_place):
    root = je.default_root()
    for feature in ("archive", "embedding", "search_refresh", "cloud_path", "legbot_replica", "scrape", "sweep_import"):
        assert PLACE in je.manifest_codes(feature, root), feature
        assert je.is_enrolled(feature, PLACE.upper(), root)
    assert PLACE not in je.manifest_codes("live", root)  # status scraping is not live
    assert je.manifest_value(PLACE, ("scrape", "timeout_s"), root) == 1234
    assert je.manifest_name(PLACE, root) == "Placeville"


def test_existing_keys_answer_exactly_as_before_when_a_place_key_is_added(tmp_path, monkeypatch):
    """Adding a place entry changes no state's answer: every feature's list, minus the place, is the list without it."""
    root = use(tmp_path, monkeypatch)
    features = [f for f in je._FEATURES if f != "people_refresh"]  # the stand-in manifest does not carry that field
    before = {f: je.manifest_codes(f, root) for f in features}
    values_before = {(c, p): je.manifest_value(c, p, root) for c in MANIFEST for p in (("status",), ("scrape", "timeout_s"))}
    root = use(tmp_path, monkeypatch, _manifest_with_place())
    for feature, codes in before.items():
        assert [c for c in je.manifest_codes(feature, root) if c != PLACE] == codes, feature
    assert values_before == {(c, p): je.manifest_value(c, p, root) for c in MANIFEST for p in (("status",), ("scrape", "timeout_s"))}


def test_the_scrape_rules_read_a_place_key_like_a_state(with_place):
    config = {"timing": {PLACE: {"floor": "nightly", "start_utc": "05:30"}}}
    assert PLACE in scrape.enrolled_scrape_states(config)
    t = scrape.state_timing(config, PLACE)
    assert (t["floor"], t["hour"], t["minute"]) == ("nightly", 5, 30)
    # status scraping with no timing entry is held back, with an entry it is not: the same rule as for a state
    assert PLACE in scrape.scheduled_start_refusal({}, PLACE)
    assert scrape.scheduled_start_refusal(config, PLACE) is None


def _scheduler(yaml_text: str) -> UpdateScheduler:
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        f.write(textwrap.dedent(yaml_text))
    settings = MagicMock()
    settings.sync_interval_minutes = 30
    return UpdateScheduler(settings=settings, config_path=Path(f.name))


def test_the_scheduler_registers_one_job_for_a_place_key_and_removes_it_when_paused(tmp_path, monkeypatch):
    root = use(tmp_path, monkeypatch, _manifest_with_place())
    sched = _scheduler(f"""
        openstates_scrape:
          enabled: true
          patch_refresh: {{enabled: false}}
          people_refresh: {{enabled: false}}
          defaults: {{floor: weekly, day: sunday, start_utc: "02:00"}}
          timing:
            {PLACE}: {{floor: nightly, start_utc: "05:30"}}
    """)
    sched._register_openstates_scrape_jobs()
    job = sched.scheduler.get_job(f"openstates_scrape_{PLACE}")
    assert job is not None
    assert {f.name: str(f) for f in job.trigger.fields}["hour"] == "5"

    use(tmp_path, monkeypatch, _manifest_with_place("paused"))
    sched._register_openstates_scrape_jobs({})
    assert sched.scheduler.get_job(f"openstates_scrape_{PLACE}") is None
    assert sched.scheduler.get_job("openstates_scrape_fl") is not None  # a state's job is untouched
    assert root


def test_the_legbot_allow_list_and_the_pipeline_lock_carry_a_place_key_whole(with_place):
    from ddp_sync.pipelines.session_pipeline_runner import _legbot_allowed_codes
    from ddp_sync.services.redis_store import state_lock_key

    allowed = _legbot_allowed_codes(None)
    assert PLACE.upper() in allowed and "FL" in allowed
    assert state_lock_key(PLACE) == f"ddp:pipeline_lock:{PLACE}"
    assert state_lock_key("dc") == "ddp:pipeline_lock:dc" and state_lock_key("usa") == "ddp:pipeline_lock:us"


# --- the routes ---------------------------------------------------------------------------------------------------------


@pytest.fixture
def client():
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[api_key_auth] = lambda: "t"
    return TestClient(app)


@pytest.fixture
def scheduler_config():
    scheduler = SimpleNamespace(_sync_config={"openstates_scrape": {}, "openstates_archive": {"enabled": True}})
    with patch("ddp_sync.scheduler.get_scheduler", return_value=scheduler):
        yield


def test_the_manual_scrape_and_archive_routes_accept_a_place_key(with_place, scheduler_config, client):
    with (
        patch("ddp_sync.api.routes.triggers._run_state_pipeline_in_background", new=AsyncMock()) as pipeline,
        patch("ddp_sync.pipelines.openstates_scrape.people_check_refusal", new=AsyncMock(return_value=None)),
        patch("ddp_sync.services.redis_store.acquire_state_lock", new=AsyncMock(return_value="tok")),
    ):
        resp = client.post(f"/trigger/openstates-scrape/{PLACE}")
    assert resp.status_code == 202 and resp.json() == {"status": "started", "target": PLACE}
    pipeline.assert_awaited_once()
    assert pipeline.await_args.args[0] == PLACE

    with (
        patch("ddp_sync.api.routes.triggers._run_archive_only_in_background", new=AsyncMock()) as archive,
        patch("ddp_sync.api.routes.triggers._take_state_lock", new=AsyncMock(return_value="tok")),
    ):
        resp = client.post(f"/trigger/openstates-archive/{PLACE}")
    assert resp.status_code == 202 and resp.json() == {"status": "started", "target": PLACE}
    assert archive.await_args.args[0] == PLACE


@pytest.mark.parametrize("key", [PLACE, "fl", "dc"])
def test_the_backfill_route_runs_a_well_formed_key(scheduler_config, client, key):
    with patch("ddp_sync.pipelines.openstates_backfill.run_backfill_job", new=AsyncMock()) as run:
        resp = client.post(f"/trigger/openstates-backfill/{key}?subcommand=recompute-diff-order&mode=dry-run")
    assert resp.status_code == 202 and resp.json()["jurisdiction"] == key
    assert run.await_args.args[0] == key


@pytest.mark.parametrize("key", ["-rm", "zz--x", "zz_x", "Z%20Z", "zz.x"])
def test_the_backfill_route_refuses_a_malformed_key_and_runs_nothing(scheduler_config, client, key):
    with patch("ddp_sync.pipelines.openstates_backfill.run_backfill_job", new=AsyncMock()) as run:
        resp = client.post(f"/trigger/openstates-backfill/{key}?subcommand=recompute-diff-order&mode=dry-run")
    assert resp.status_code == 422
    run.assert_not_awaited()


@pytest.mark.parametrize("key,ok", [("va", True), ("VA", True), ("dc", True), (PLACE, True), ("-va", False), ("va--x", False),
                                    ("", False), ("v/a", False)])
def test_the_redo_body_accepts_state_and_place_keys_and_refuses_malformed_ones(client, key, ok):
    from ddp_sync.pipelines import bill_artifact_redo as redo

    with patch.object(redo, "run_bill_artifact_redo", new=AsyncMock(return_value={})):
        resp = client.post("/trigger/bill-artifact-redo", json={"jurisdiction_iso2": key, "artifact_type": "bill_summary", "dry_run": True})
    assert (resp.status_code == 202) is ok, resp.text


def test_the_cookie_publish_route_accepts_a_place_key(client):
    run = AsyncMock(return_value={"success": True})
    with patch("ddp_sync.pipelines.mi_cookie_publish.run_cookie_publish_job", run):
        resp = client.post(f"/trigger/cookie-publish/{PLACE.upper()}?prefix=dev-probe-zz-1")
    assert resp.status_code == 202 and resp.json()["jurisdiction"] == PLACE
    run.assert_awaited_once_with(PLACE, prefix="dev-probe-zz-1")
