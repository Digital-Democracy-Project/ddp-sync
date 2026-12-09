"""OPEN-1478: every Fargate launcher logs the task definition revision (taskDefinitionArn) the response names,
so a run can be tied to its image. Fake ECS client; nothing stored, no return value changed."""
import pytest
from structlog.testing import capture_logs

from ddp_sync.pipelines import cloud_scrape_trigger as cst
from ddp_sync.pipelines import openstates_archive as oa
from ddp_sync.pipelines import openstates_backfill as ob

TASK_ARN = "arn:aws:ecs:us-east-1:1:task/ddp-scrapers/abc123"
DEF_ARN = "arn:aws:ecs:us-east-1:1:task-definition/ddp-scrapers-ms:42"
CFG = {
    "cluster": "c", "task_definition": "ddp-scrapers-ms", "task_definition_db": "ddp-scrapers-db",
    "subnets": ["s"], "security_groups": ["g"], "container_name": "scraper",
}


class FakeEcs:
    def __init__(self, task):
        self.task = task

    def run_task(self, **kw):
        return {"tasks": [self.task], "failures": []}


def _launchers():
    return {
        "cloud_scrape: Fargate task started": lambda ecs: cst._launch_fargate_task("ms", None, "run1", CFG, ecs),
        "openstates_archive: Fargate task started": lambda ecs: oa._launch_archive_fargate_task("ms", "run1", None, CFG, ecs),
        "openstates_backfill: Fargate task started": lambda ecs: ob._launch_backfill_fargate_task(
            "ms", "recompute-diff-order", "dry-run", None, "run1", "postgresql://x", CFG, ecs),
    }


@pytest.mark.parametrize("event", list(_launchers()))
def test_the_started_line_names_the_task_definition_revision(event):
    with capture_logs() as logs:
        result = _launchers()[event](FakeEcs({"taskArn": TASK_ARN, "taskDefinitionArn": DEF_ARN}))
    assert result == (True, TASK_ARN, "")  # the return value is unchanged
    line = [entry for entry in logs if entry["event"] == event]
    assert len(line) == 1
    assert line[0]["task_definition_arn"] == DEF_ARN and line[0]["run_id"] == "run1" and line[0]["task_arn"] == TASK_ARN


@pytest.mark.parametrize("event", list(_launchers()))
def test_a_response_without_the_field_logs_unknown_and_does_not_raise(event):
    with capture_logs() as logs:
        result = _launchers()[event](FakeEcs({"taskArn": TASK_ARN}))
    assert result == (True, TASK_ARN, "")
    assert [e["task_definition_arn"] for e in logs if e["event"] == event] == ["unknown"]


def test_the_helper_survives_a_malformed_response():
    with capture_logs() as logs:
        cst.log_task_launched("x", {"tasks": "not a list of dicts"}, run_id="r")
        cst.log_task_launched("x", None, run_id="r")
    assert logs == []  # nothing raised; nothing worth logging either
