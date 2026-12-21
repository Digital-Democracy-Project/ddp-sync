"""SYNC-277: `ddp-sync restart` runs the installed safe-restart script through sudo.

A fake `sudo` (a shell script that records its argv and prints a line) stands in for the real one; the real sudo, the real script and
the real launchd are never touched. `--yes` (accept what the script's checks refuse) is Ramon's alone: only the real user
`ramonperez` at a terminal gets it."""

from __future__ import annotations

import os
import stat
import sys

import pytest

from ddp_sync import cli


@pytest.fixture
def fake(tmp_path, monkeypatch):
    record = tmp_path / "argv.txt"
    sudo = tmp_path / "fake-sudo"
    sudo.write_text(f'#!/bin/sh\nfor a in "$@"; do printf "%s\\n" "$a" >> "{record}"; done\n'
                    'echo "fake-sudo-out"; echo "fake-sudo-err" >&2; exit "${FAKE_SUDO_RC:-0}"\n')
    sudo.chmod(sudo.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setattr(cli, "SUDO", str(sudo))
    monkeypatch.setattr(cli, "SAFE_RESTART_SCRIPT", "/fake/ddp-sync-safe-restart")
    monkeypatch.setattr(cli, "RAMON", "ramonperez")

    def as_user(user: str, tty: bool):
        monkeypatch.setattr(cli, "_real_user", lambda: user)
        monkeypatch.setattr(cli, "_on_terminal", lambda: tty)

    def argv():
        return record.read_text().split("\n")[:-1] if record.exists() else None

    return as_user, argv


def test_production_constants_are_the_exact_absolute_paths():
    assert cli.SAFE_RESTART_SCRIPT == "/usr/local/libexec/ddp-sync-safe-restart"
    assert cli.SUDO == "/usr/bin/sudo"
    assert cli.RAMON == "ramonperez"


def test_ramon_on_a_terminal_runs_sudo_script_yes(fake, capfd):
    as_user, argv = fake
    as_user("ramonperez", True)
    assert cli.main(["restart"]) == 0
    assert argv() == ["/fake/ddp-sync-safe-restart", "--yes"]
    out = capfd.readouterr()
    assert "fake-sudo-out" in out.out and "fake-sudo-err" in out.err  # shown as is


def test_ramon_extra_args_follow_yes_and_a_repeated_yes_is_not_doubled(fake):
    as_user, argv = fake
    as_user("ramonperez", True)
    assert cli.main(["restart", "--yes"]) == 0
    assert argv() == ["/fake/ddp-sync-safe-restart", "--yes"]


@pytest.mark.parametrize("user,tty", [("agentsmith", False), ("agentsmith", True), ("ramonperez", False), ("root", True)])
def test_anyone_but_ramon_at_a_terminal_is_refused_and_sudo_never_runs(fake, capfd, user, tty):
    as_user, argv = fake
    as_user(user, tty)
    assert cli.main(["restart"]) == 1
    assert argv() is None
    assert "This is Ramon's to run: sudo /fake/ddp-sync-safe-restart --yes" in capfd.readouterr().err


def test_a_caller_supplied_yes_is_refused_for_a_session(fake):
    as_user, argv = fake
    as_user("agentsmith", False)
    assert cli.main(["restart", "--yes"]) == 1
    assert argv() is None


def test_no_account_check_means_the_user_name_comes_from_the_os_not_the_environment(monkeypatch):
    import pwd
    monkeypatch.setenv("USER", "ramonperez")
    monkeypatch.setenv("LOGNAME", "ramonperez")
    assert cli._real_user() == pwd.getpwuid(os.getuid()).pw_name


def test_dry_run_is_open_to_a_session_and_never_gets_yes(fake):
    as_user, argv = fake
    as_user("agentsmith", False)
    assert cli.main(["restart", "--dry-run"]) == 0
    assert argv() == ["/fake/ddp-sync-safe-restart", "--dry-run"]


def test_dry_run_for_ramon_does_not_get_yes_either(fake):
    as_user, argv = fake
    as_user("ramonperez", True)
    assert cli.main(["restart", "--dry-run"]) == 0
    assert argv() == ["/fake/ddp-sync-safe-restart", "--dry-run"]


ODD_DRY_RUN_SHAPES = [["--dry-run", "--yes"], ["--yes", "--dry-run"], ["--dry-run", "--dry-run"], ["--dry-run", "--unknown"],
                      ["--dry-run", "extra"], ["x", "--dry-run"]]


@pytest.mark.parametrize("shape", ODD_DRY_RUN_SHAPES)
@pytest.mark.parametrize("user,tty", [("agentsmith", False), ("agentsmith", True), ("ramonperez", False), ("ramonperez", True)])
def test_a_dry_run_is_exactly_one_word_any_other_shape_never_reaches_sudo(fake, user, tty, shape):
    as_user, argv = fake
    as_user(user, tty)
    assert cli.main(["restart", *shape]) == 2
    assert argv() is None


def test_the_scripts_exit_code_is_passed_through(fake, monkeypatch):
    as_user, _ = fake
    as_user("ramonperez", True)
    monkeypatch.setenv("FAKE_SUDO_RC", "7")
    assert cli.main(["restart"]) == 7


def test_extra_args_are_separate_argv_items_never_shell_text(fake):
    as_user, argv = fake
    as_user("ramonperez", True)
    assert cli.main(["restart", "; touch /tmp/x $(id)"]) == 0
    assert argv() == ["/fake/ddp-sync-safe-restart", "--yes", "; touch /tmp/x $(id)"]


def test_a_missing_sudo_is_reported_once_not_retried(fake, monkeypatch, capfd):
    as_user, _ = fake
    as_user("agentsmith", False)
    monkeypatch.setattr(cli, "SUDO", "/nonexistent/sudo")
    assert cli.main(["restart", "--dry-run"]) == 127
    assert "could not start" in capfd.readouterr().err


def test_the_command_is_wired_through_the_real_entry_point_argv(fake, monkeypatch):
    """`ddp-sync restart --dry-run` as the wrapper runs it: main() with no argument reads sys.argv (fake sudo, never the real one)."""
    as_user, argv = fake
    as_user("agentsmith", False)
    monkeypatch.setattr(sys, "argv", ["ddp-sync", "restart", "--dry-run"])
    assert cli.main() == 0
    assert argv() == ["/fake/ddp-sync-safe-restart", "--dry-run"]
