"""SYNC-255 / BROKER-760: the production ddp-sync container ships its log to CloudWatch, and does it the safe way.

The container's json-file log died with every recreate. The compose file now names Docker's awslogs driver. These guards read the
real compose file (no Docker, no AWS call) and fail if the options that make it safe go missing: NON-BLOCKING mode with a buffer
(so a CloudWatch problem never stalls the scheduler), a group of its own, a stream name that holds the container name, groups not
created by the driver unless asked, and no ARN or account id in the file.
"""

from __future__ import annotations

import pathlib
import re

import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]
TEXT = (ROOT / "infrastructure" / "docker-compose.prod.yml").read_text()
LOGGING = yaml.safe_load(TEXT)["services"]["ddp-sync"]["logging"]
OPTIONS = LOGGING["options"]


def test_uses_awslogs_non_blocking_with_a_buffer():
    assert LOGGING["driver"] == "awslogs"
    assert OPTIONS["mode"] == "non-blocking"
    assert OPTIONS["max-buffer-size"] == "4m"  # the plan's value (PLAN-cyberbot 4.2)


def test_own_group_and_stream_named_after_the_container():
    assert OPTIONS["awslogs-group"] == "/ddp/broker/ddp-sync"  # the plan's scheme /ddp/<host>/<service>; ddp-sync runs on the broker host
    assert OPTIONS["tag"] == "{{.Name}}/{{.ID}}"


def test_groups_are_not_created_by_the_driver_and_region_is_fixed():
    assert OPTIONS["awslogs-create-group"] == "false"
    assert OPTIONS["awslogs-region"] == "us-east-1"
    assert "DDP_LOG_" not in TEXT


def test_no_arn_or_account_id_in_the_file():
    assert "arn:aws" not in TEXT
    for match in re.finditer(r"(?<![0-9])[0-9]{12}(?![0-9])", TEXT):
        assert False, f"a 12-digit number (account id shape) at offset {match.start()}"
