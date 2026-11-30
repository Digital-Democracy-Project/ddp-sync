"""SYNC-217: a state's collection can run on its own ECS task family, named by the manifest's `scrape.task_family`.

Ramon, 2026-11-30 (/ask-me on SYNC-217, "In the state list"): ONE named exception to the no-state-varying-behaviour
rule in CLAUDE.md: one generic manifest value that the image build and ddp-sync's launcher both read and pass through
as the task definition. ddp-sync names no state and no family; a state with no value gets the shared
`cloud_path.fargate.task_definition` exactly as before. The load, the archive and every backfill keep
`task_definition_db` / their own launchers and are not touched.

Reuses test_open633/639's fakes. The families below are made-up names."""

from __future__ import annotations

from unittest.mock import patch

import pytest
import structlog

from ddp_sync.pipelines import cloud_scrape_trigger as cst
from tests import sync157_manifest
from tests.test_cloud_scrape_trigger import (
    FakeEcsClient,
    FakeRedisClient,
    FakeSubprocessResult,
    _fargate_config,
    _stopped_response,
)
from tests.test_open633_load_on_fargate import RDS, TwoTaskEcs, _overrides

SHARED = "ddp-scraper-prototype"  # _fargate_config()'s shared collection definition
DB = "ddp-scraper-prototype-db"
OWN = "ddp-scraper-prototype-own"


@pytest.fixture
def manifest(tmp_path, monkeypatch):
    def use(**changes):
        base = {f"{c}.scrape.load_on_fargate": False for c in sync157_manifest.MANIFEST}
        base["fl.scrape.load_on_fargate"] = True
        sync157_manifest.use(tmp_path, monkeypatch, **{**base, **changes})

    use()
    return use


def _scrape(state, ecs, alerts=None):
    with patch.object(cst.inflight_fargate_jobs, "_client", FakeRedisClient()), \
         patch("ddp_sync.pipelines.cloud_scrape_trigger.resolve_rds_database_url", return_value=RDS), \
         patch("ddp_sync.pipelines.openstates_scrape._alert_scrape_failure",
               side_effect=lambda label, error, duration: (alerts if alerts is not None else []).append(error)), \
         patch("time.sleep"):
        return cst.run_cloud_scrape(state, "session=2026", "/fake/root", _fargate_config(), ecs_client=ecs,
                                    subprocess_runner=lambda cmd, env: FakeSubprocessResult(0))


# ── the choice ───────────────────────────────────────────────────────────────────────────────


def test_a_state_with_a_family_in_the_manifest_collects_on_it_and_every_other_state_is_unchanged(manifest):
    manifest(**{"fl.scrape.task_family": OWN})
    config = _fargate_config()
    assert cst._fargate_config(config, "fl")["task_definition"] == OWN
    assert cst._fargate_config(config, "ut")["task_definition"] == SHARED
    assert cst._fargate_config(config, "al")["task_definition"] == SHARED
    assert cst._fargate_config(config)["task_definition"] == SHARED  # no state at all: the shared one
    assert config["cloud_path"]["fargate"]["task_definition"] == SHARED  # the shared dict is not changed


def test_with_no_family_anywhere_the_config_is_byte_for_byte_what_it_was(manifest):
    config = _fargate_config()
    for state in ("fl", "ut", "al"):
        assert cst._fargate_config(config, state)["task_definition"] == SHARED
        assert "task_family" not in cst._fargate_config(config, state)


def test_an_absent_family_is_not_reported_as_an_unusable_manifest(manifest):
    with structlog.testing.capture_logs() as logs:
        cst._fargate_config(_fargate_config(), "ut")
        cst._fargate_config(_fargate_config(), "al")
    assert not [e for e in logs if e.get("field") == "scrape.task_family"], logs


def test_a_revision_may_be_named(manifest):
    manifest(**{"fl.scrape.task_family": OWN + ":12"})
    assert cst._fargate_config(_fargate_config(), "fl")["task_definition"] == OWN + ":12"


# ── the launch ───────────────────────────────────────────────────────────────────────────────


def test_the_collection_launches_the_states_family_and_the_load_still_runs_on_the_db_definition(manifest):
    manifest(**{"fl.scrape.task_family": OWN})
    ecs = TwoTaskEcs(["arn:task/collect", "arn:task/load"],
                     describe_responses=[_stopped_response(exit_code=0), _stopped_response(exit_code=0)])
    assert _scrape("fl", ecs)["success"] is True
    collect, load = ecs.run_task_calls
    assert collect["taskDefinition"] == OWN
    assert load["taskDefinition"] == DB  # OPEN-639: only the db definition may carry the login
    _, env = _overrides(collect)
    assert not [k for k in env if k == "DATABASE_URL" or k.startswith("RDS_")]  # the collection never gets the login


def test_a_state_without_a_family_still_launches_the_shared_definition(manifest):
    manifest(**{"fl.scrape.task_family": OWN})
    ecs = TwoTaskEcs(["arn:task/collect"], describe_responses=[_stopped_response(exit_code=0)])
    assert _scrape("ut", ecs)["success"] is True
    assert [c["taskDefinition"] for c in ecs.run_task_calls] == [SHARED]


# ── a bad value fails loudly before any launch ───────────────────────────────────────────────


@pytest.mark.parametrize("bad", [42, "", "has space", "../escape", "arn:aws:ecs:r:1:task-definition/x:1", ["a"], "x" * 256])
def test_a_value_that_is_not_a_family_name_refuses_before_any_aws_call(manifest, bad):
    manifest(**{"fl.scrape.task_family": bad})
    ecs, alerts = FakeEcsClient(), []
    result = _scrape("fl", ecs, alerts)
    assert result["success"] is False
    assert result["failure_reason"] == "config_error"
    assert "task_family" in result["error"]
    assert ecs.run_task_calls == [] and ecs.describe_calls == []
    assert len(alerts) == 1


def test_the_database_definition_is_never_a_collection_family(manifest):
    manifest(**{"fl.scrape.task_family": DB})
    ecs = FakeEcsClient()
    result = _scrape("fl", ecs)
    assert result["success"] is False and result["failure_reason"] == "config_error"
    assert "database task definition" in result["error"]
    assert ecs.run_task_calls == []


@pytest.mark.parametrize("family", [DB + ":7", DB + ":123456"])
def test_a_revision_of_the_database_definition_is_refused_too(manifest, family):
    manifest(**{"fl.scrape.task_family": family})
    ecs = FakeEcsClient()
    result = _scrape("fl", ecs)
    assert result["success"] is False and result["failure_reason"] == "config_error"
    assert "database task definition" in result["error"] and family in result["error"]
    assert ecs.run_task_calls == []


def test_the_database_definition_is_recognised_in_any_spelling_the_config_may_use():
    arn = "arn:aws:ecs:us-east-1:123456789012:task-definition/" + DB + ":9"
    for configured in (DB, DB + ":9", arn):
        config = _fargate_config(task_definition_db=configured)
        with patch.object(cst, "state_task_family", return_value=DB + ":3"), \
                patch("ddp_sync.pipelines.openstates_scrape._get_root", return_value="/x"), \
                patch.object(cst, "state_loads_on_fargate", return_value=False), \
                patch.object(cst, "state_max_wait_s", return_value=None):
            with pytest.raises(ValueError, match="database task definition"):
                cst._fargate_config(config, "fl")


def test_a_family_ecs_does_not_know_fails_at_the_launch_and_nothing_starts(manifest):
    manifest(**{"fl.scrape.task_family": OWN})
    ecs = FakeEcsClient(run_task_error=RuntimeError("ClientException: TaskDefinition not found"))
    alerts = []
    result = _scrape("fl", ecs, alerts)
    assert result["success"] is False
    assert "TaskDefinition not found" in result["error"]
    assert [c["taskDefinition"] for c in ecs.run_task_calls] == [OWN]  # one refused launch; no fallback to the shared one
    assert len(alerts) == 1
