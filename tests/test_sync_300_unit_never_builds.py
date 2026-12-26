"""SYNC-300: the production unit never builds; the build is scripts/ddp-sync-build, which refuses an empty pin.

On 2026-12-26 `systemctl restart ddp-sync` ran ExecStop (compose stop), then `up -d --build`, whose build needs
DDP_CORE_SHA and DDP_SCRAPERS_SHA (empty fails by design, SYNC-180/188) that the unit never supplied: the old container was
stopped and the build failed (down about 9 minutes). A systemd unit cannot run here, so these read the unit's text and run
the build script against a stub docker that records its calls.
"""

from __future__ import annotations

import os
import re
import stat
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UNIT = (ROOT / "infrastructure" / "ddp-sync.service").read_text()
COMPOSE = (ROOT / "infrastructure" / "docker-compose.prod.yml").read_text()
SCRIPT_PATH = ROOT / "scripts" / "ddp-sync-build"
SCRIPT = SCRIPT_PATH.read_text()
SAMPLE = (ROOT / "infrastructure" / "build-pins.env.sample").read_text()

CORE = "a" * 40
SCRAPERS = "b" * 40
TOKEN = "tok-not-a-real-secret"


def _directives(name: str) -> list[str]:
    return [ln for ln in UNIT.splitlines() if ln.startswith(name + "=")]


def test_unit_starts_the_existing_image_and_never_builds():
    (start,) = _directives("ExecStart")
    assert " up -d --no-build" in start
    assert "--build" not in start.replace("--no-build", "")


def test_unit_refuses_with_a_plain_message_when_the_image_is_missing():
    pre = _directives("ExecStartPre")
    assert pre[0].endswith("render-env.sh"), "render-env.sh stays the first ExecStartPre"
    (check,) = [p for p in pre if "image inspect ddp-sync:prod" in p]
    assert "exit 1" in check and "ddp-sync-build" in check and "||" in check
    assert pre.index(check) > 0
    assert _directives("ExecStop") and "stop" in _directives("ExecStop")[0]


def test_compose_build_args_still_fail_on_empty():
    assert re.search(r"^\s+DDP_CORE_SHA: \$\{DDP_CORE_SHA:-\}$", COMPOSE, re.MULTILINE)
    assert re.search(r"^\s+DDP_SCRAPERS_SHA: \$\{DDP_SCRAPERS_SHA:-\}$", COMPOSE, re.MULTILINE)
    image = re.search(r"^    image: (\S+)$", COMPOSE[COMPOSE.index("  ddp-sync:"):], re.MULTILINE).group(1)
    assert image == "ddp-sync:prod"
    assert f"image inspect {image} " in UNIT, "the unit's image check must name the compose service's image"


def test_sample_pins_file_has_placeholders_only():
    lines = [ln for ln in SAMPLE.splitlines() if ln and not ln.startswith("#")]
    assert sorted(ln.split("=")[0] for ln in lines) == ["DDP_CORE_SHA", "DDP_SCRAPERS_SHA"]
    assert all(set(ln.split("=")[1]) == {"0"} for ln in lines), "placeholders only, never a real commit"


def test_script_text_never_stops_or_removes_anything():
    code = [ln.strip() for ln in SCRIPT.splitlines() if not ln.lstrip().startswith("#")]
    docker_lines = [ln for ln in code if "$DOCKER" in ln and not ln.startswith("DOCKER=")]
    assert docker_lines == ['"$DOCKER" compose -p ddp-sync -f "$COMPOSE_FILE" build ddp-sync'], docker_lines
    assert not [ln for ln in code if re.search(r"\b(systemctl|pkill|killall|kill)\b", ln) and "echo" not in ln]


def _run(tmp_path: Path, pins: str | None, token: str | None = TOKEN):
    stub = tmp_path / "docker"
    calls = tmp_path / "calls"
    stub.write_text(f'#!/bin/sh\necho "$@" >> {calls}\necho "core=$DDP_CORE_SHA scrapers=$DDP_SCRAPERS_SHA" >> {calls}.env\n')
    stub.chmod(stub.stat().st_mode | stat.S_IEXEC)
    env = {"PATH": os.environ["PATH"], "DOCKER_BIN": str(stub), "DDP_SYNC_ENV_FILE": str(tmp_path / "none.env"),
           "DDP_SYNC_COMPOSE_FILE": "/c/docker-compose.prod.yml", "DDP_SYNC_PINS_FILE": str(tmp_path / "pins.env")}
    if pins is not None:
        (tmp_path / "pins.env").write_text(pins)
    if token:
        env["GITHUB_PERSONAL_ACCESS_TOKEN"] = token
    r = subprocess.run(["bash", str(SCRIPT_PATH)], env=env, capture_output=True, text=True, check=False)
    return r, (calls.read_text() if calls.exists() else ""), (Path(str(calls) + ".env").read_text()
                                                              if Path(str(calls) + ".env").exists() else "")


def test_script_builds_only_with_both_pins_and_prints_no_values(tmp_path):
    r, calls, seen = _run(tmp_path, f"DDP_CORE_SHA={CORE}\nDDP_SCRAPERS_SHA={SCRAPERS}\n")
    assert r.returncode == 0, r.stderr
    assert calls.strip() == "compose -p ddp-sync -f /c/docker-compose.prod.yml build ddp-sync"
    assert seen.strip() == f"core={CORE} scrapers={SCRAPERS}"
    assert CORE not in r.stdout + r.stderr and SCRAPERS not in r.stdout + r.stderr and TOKEN not in r.stdout + r.stderr


def test_script_refuses_an_empty_missing_or_malformed_pin_before_docker(tmp_path):
    cases = {
        "empty core": f"DDP_CORE_SHA=\nDDP_SCRAPERS_SHA={SCRAPERS}\n",
        "missing scrapers": f"DDP_CORE_SHA={CORE}\n",
        "short sha": f"DDP_CORE_SHA=abc123\nDDP_SCRAPERS_SHA={SCRAPERS}\n",
        "a branch name": f"DDP_CORE_SHA={CORE}\nDDP_SCRAPERS_SHA=main\n",
        "no file": None,
    }
    for name, pins in cases.items():
        d = tmp_path / name.replace(" ", "_")
        d.mkdir()
        r, calls, _ = _run(d, pins)
        assert r.returncode != 0, name
        assert calls == "", f"{name}: docker must not be called"
        assert "[ddp-sync-build]" in r.stderr, name


def test_script_refuses_without_the_github_token_before_docker(tmp_path):
    r, calls, _ = _run(tmp_path, f"DDP_CORE_SHA={CORE}\nDDP_SCRAPERS_SHA={SCRAPERS}\n", token=None)
    assert r.returncode != 0 and calls == "" and "GITHUB_PERSONAL_ACCESS_TOKEN" in r.stderr
