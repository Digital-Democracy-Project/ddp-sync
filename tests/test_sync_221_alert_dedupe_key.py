"""SYNC-221: every `dedupe_key` that leaves ddp-sync is one CAMS's alert route accepts.

CAMS answers 422 to a `dedupe_key` outside `^[A-Za-z0-9:._-]{1,120}$` (ddp-agents `cams.api.routes`); the alert is then lost (the Mac has no
direct Slack post). The paused-run alert's key was `legbot_run_paused:<paused_at>` with `paused_at` an ISO timestamp ending `+00:00`, so staff
never got it. The existing run_pause tests patch `post_alert` itself, so they never saw the key reach the route: these go through the real body.
"""

from __future__ import annotations

import ast
import re
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from ddp_sync.services import run_pause
from ddp_sync.slack_alerts import post_alert, safe_dedupe_key

CAMS_PATTERN = re.compile(r"^[A-Za-z0-9:._-]{1,120}$")  # copied from ddp-agents src/cams/api/routes.py (the route's own pattern)
REAL = "legbot_run_paused:2026-12-01T17:39:57.301850+00:00"  # the string the Mac log shows CAMS refusing


@pytest.fixture
def route(monkeypatch):
    monkeypatch.setenv("OPERATOR_ALERT_URL", "http://cams.test/api/v1/alerts")
    monkeypatch.setenv("OPERATOR_ALERT_TOKEN", "cams-test-token")


def _accepted():
    return MagicMock(status_code=202, ok=True, text="{}", json=lambda: {"status": "queued"})


def _sent_key(key):
    with patch("requests.post", return_value=_accepted()) as post:
        assert post_alert("x", source="t", dedupe_key=key) is True
    return post.call_args.kwargs["json"]["dedupe_key"]


def test_the_real_refused_string_reaches_the_route_in_a_form_cams_accepts(route):
    assert not CAMS_PATTERN.match(REAL)  # the old key: this is the 422
    sent = _sent_key(REAL)
    assert CAMS_PATTERN.match(sent) and sent == "legbot_run_paused:2026-12-01T17:39:57.301850-00:00"


def test_a_key_already_in_the_pattern_is_unchanged_and_the_same_input_gives_the_same_key(route):
    for key in ("fork:people", "ddp-sync-redis-unavailable", "policy_statement_run_stopped:FL:2026F", "legbot_session_resume_cap:at-cap",
                "wikipedia_descriptions:2026-12", "legbot-trigger-AL-2026rs"):
        assert safe_dedupe_key(key) == key and _sent_key(key) == key
    assert safe_dedupe_key(REAL) == safe_dedupe_key(REAL)
    assert safe_dedupe_key(REAL) != safe_dedupe_key(REAL.replace("57.301850", "58.301850"))  # a different pause is a different key


def test_any_character_outside_the_pattern_is_replaced_and_a_long_key_is_cut_to_120():
    nasty = "openstates_route:no-base:http://localhost:8002/api?x=1 #é中+"
    assert CAMS_PATTERN.match(safe_dedupe_key(nasty))
    assert safe_dedupe_key("a+b c/d") == "a-b-c-d"
    assert len(safe_dedupe_key("k" * 300)) == 120 and CAMS_PATTERN.match(safe_dedupe_key("k" * 300))
    assert CAMS_PATTERN.match(safe_dedupe_key("+++"))


def test_no_dedupe_key_still_sends_none(route):
    with patch("requests.post", return_value=_accepted()) as post:
        post_alert("x", source="t")
    assert "dedupe_key" not in post.call_args.kwargs["json"]


def test_an_explicitly_empty_key_is_omitted_like_none_so_the_route_never_sees_an_invalid_one(route):
    with patch("requests.post", return_value=_accepted()) as post:
        post_alert("x", source="t", dedupe_key="")
    assert "dedupe_key" not in post.call_args.kwargs["json"]  # _post_to_route sends a key only when it is truthy


def test_representative_distinct_caller_keys_stay_distinct():
    """The replacement is many-to-one in general, but the pieces the current callers vary (run ids, ISO and session codes, one URL per
    process, a pause time) do not collide on it: distinct inputs of each kind give distinct keys."""
    groups = [
        [f"legbot_no_progress:{r}" for r in ("run-1a2b", "run-1a2c", "9f8e7d6c5b4a")],
        [f"policy_statement_run_stopped:{iso}:{ses}" for iso, ses in (("FL", "2026F"), ("FL", "2026"), ("AL", "2026rs"), ("KY", "2026RS"))],
        [f"legbot-trigger-{iso}-{ses}" for iso, ses in (("AL", "2026rs"), ("AL", "2025E1"), ("MI", "2025-2026"))],
        [f"openstates_route:no-base:{b}" for b in ("http://localhost:8002", "http://api:80", "https://openstates.example.org/v3")],
        [f"legbot_run_paused:{t}" for t in ("2026-12-01T17:39:57.301850+00:00", "2026-12-01T17:39:58.301850+00:00", "2026-12-02T17:39:57.301850+00:00")],
    ]
    for group in groups:
        assert len({safe_dedupe_key(k) for k in group}) == len(group), group


@pytest.mark.asyncio
async def test_the_paused_run_alert_goes_through_the_real_route_with_an_accepted_key(route):
    """The alert as run_pause builds it, with a real `paused_at` (UTC isoformat, ending +00:00), through post_alert to the route's body."""
    await run_pause.pause("ramon", "rebuild api-v3")
    run_pause._state["paused_at"] = (datetime.now(UTC) - timedelta(hours=3)).isoformat()
    assert run_pause._state["paused_at"].endswith("+00:00")
    try:
        with patch("ddp_sync.config.get_settings", return_value=SimpleNamespace(run_pause_alert_after_seconds=7200)), \
                patch("requests.post", return_value=_accepted()) as post:
            await run_pause.alert_if_stale()
        assert post.call_count == 1
        body = post.call_args.kwargs["json"]
        assert body["source"] == "ddp-sync/legbot.run_paused" and CAMS_PATTERN.match(body["dedupe_key"])
        assert body["dedupe_key"].startswith("legbot_run_paused:") and "+" not in body["dedupe_key"]
        assert run_pause._alerted is True  # a delivered alert is not retried every beat
    finally:
        await run_pause.resume()


def test_every_literal_dedupe_key_in_the_code_is_safe_after_the_fix():
    """Every `dedupe_key=` a caller writes as a string (or an f-string with the pieces filled with the worst case) comes out in the pattern."""
    src = Path(__file__).parent.parent / "src"
    seen = []
    for path in src.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text())):
            if not isinstance(node, ast.keyword) or node.arg != "dedupe_key":
                continue
            value = node.value
            if isinstance(value, ast.Constant) and isinstance(value.value, str):
                text = value.value
            elif isinstance(value, ast.JoinedStr):
                text = "".join(p.value if isinstance(p, ast.Constant) else "http://x/y+z w" for p in value.values)
            else:
                continue
            seen.append((path.name, text))
            assert CAMS_PATTERN.match(safe_dedupe_key(text)), (path.name, text)
    assert len(seen) >= 8, seen
