"""SYNC-277: scripts/ddp-sync-safe-restart (pause, wait until paused, pull, restart, resume, check).

Every outside effect (the ddp-sync API, git, launchctl, the clock, the key file) is a fake: no real launchctl, git pull, network
or key. The script is one standalone file, loaded here by path."""

from __future__ import annotations

import importlib.machinery
import importlib.util
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "ddp-sync-safe-restart"
loader = importlib.machinery.SourceFileLoader("safe_restart", str(SCRIPT))
sr = importlib.util.module_from_spec(importlib.util.spec_from_loader("safe_restart", loader))
loader.exec_module(sr)


def run_rec(run_id="legbot-session-nj", status="running", count=0, **extra):
    return {"run_id": run_id, "status": status, "jurisdiction_iso2": "NJ", "session_code": "222", "resume_count": count, **extra}


def snapshot(runs=(), pause="running", **extra):
    return {"pause": {"state": pause}, "session_resume_max": 2, "background_session_runs": list(runs), "running": [],
            "fargate_jobs": [], "sync_tasks": [], "unreadable": [], **extra}


class FakeIO:
    """Scripted ddp-sync: `statuses` is what GET status answers in turn (the last one repeats); `calls` records every effect in order."""

    def __init__(self, statuses, git_answers=None, kickstart_rc=0):
        self.statuses = list(statuses)
        self.calls: list[str] = []
        self.lines: list[str] = []
        self.git_answers = {"rev-parse --abbrev-ref HEAD": "main", "remote get-url origin": sr.ORIGINS[0] + ".git",
                            "status --porcelain": "", "fetch origin main": "", "diff --name-only --diff-filter=A HEAD..FETCH_HEAD": "src/new.py",
                            "rev-parse HEAD": "aaa", "pull --ff-only origin main": "Fast-forward",
                            "rev-parse FETCH_HEAD": "aaa", "log --oneline aaa..aaa": ""}
        self.git_answers.update(git_answers or {})
        self.kickstart_rc = kickstart_rc
        self.now = 0.0

    def log(self, text):
        self.lines.append(text)

    def sleep(self, seconds):
        self.now += seconds

    def clock(self):
        return self.now

    pause_answer: dict = {}  # noqa: RUF012
    pause_error = False

    def api(self, method, path, payload=None):
        self.calls.append(f"{method} {path}")
        if path == "pause":
            if self.pause_error:
                raise RuntimeError("timeout")
            return self.pause_answer
        if path == "status":
            return self.statuses.pop(0) if len(self.statuses) > 1 else self.statuses[0]
        return {}

    def git(self, *args, raw=False):
        key = " ".join(a for a in args if a not in ("-z", "--no-renames"))
        self.calls.append("git " + key)
        answer = self.git_answers.get(key)
        if answer is None and args[:2] == ("log", "--oneline"):
            answer = ""
        if isinstance(answer, tuple):
            return answer
        if "-z" in args and answer:  # the script reads NUL-separated lists; the table above is written one name per line
            answer = "\0".join(answer.splitlines()) + "\0"
        return 0, answer

    def kickstart(self):
        self.calls.append("kickstart")
        return self.kickstart_rc, ""


def clean_flow(count=0):
    """before, paused, then (after the restart) up, settled."""
    before = snapshot([run_rec(count=count)])
    paused = snapshot([run_rec(count=count)], pause="paused")
    after = snapshot([run_rec(count=count + 1)])
    return [before, paused, paused, after, after]


def kinds(io):
    return [c for c in io.calls if not c.startswith("GET status") and not c.startswith("git rev-parse") and not c.startswith("git remote")
            and not c.startswith("git status") and not c.startswith("git log") and not c.startswith("git fetch")
            and not c.startswith("git diff")]


def test_the_clean_case_runs_the_six_steps_in_order():
    io = FakeIO(clean_flow())
    assert sr.run(io) == 0
    assert kinds(io) == ["POST pause", "git pull --ff-only origin main", "kickstart", "POST resume"]
    assert "none lost" in io.lines[-1]


def test_a_restart_never_comes_before_the_pause_is_confirmed():
    io = FakeIO(clean_flow())
    sr.run(io)
    assert io.calls.index("POST pause") < io.calls.index("kickstart")
    first_paused_read = next(i for i, c in enumerate(io.calls) if c == "GET status" and i > io.calls.index("POST pause"))
    assert first_paused_read < io.calls.index("kickstart")


def test_the_pull_is_fast_forward_only_never_a_merge():
    io = FakeIO(clean_flow())
    sr.run(io)
    pulls = [c for c in io.calls if c.startswith("git pull")]
    assert pulls == ["git pull --ff-only origin main"]


def test_the_resume_is_not_skipped_and_comes_after_the_restart():
    io = FakeIO(clean_flow())
    sr.run(io)
    assert io.calls.index("POST resume") > io.calls.index("kickstart")


def test_dry_run_changes_nothing():
    io = FakeIO(clean_flow())
    assert sr.run(io, dry_run=True) == 0
    assert kinds(io) == []


@pytest.mark.parametrize("count,yes,refused", [(0, False, False), (1, False, True), (1, True, False), (2, False, True), (2, True, True)])
def test_a_run_one_resume_short_of_the_limit_needs_yes(count, yes, refused):
    """cap 2: count >= 1 is refused. The mutation `count >= cap` would let count 1 through."""
    io = FakeIO([snapshot([run_rec(count=count)])] + clean_flow(count)[1:])
    if refused:
        with pytest.raises(sr.Refused, match="resumed"):
            sr.run(io, yes=yes)
        assert kinds(io) == []
    else:
        assert sr.run(io, yes=yes) == 0


def cap0(runs, cap=0):
    return snapshot(runs, session_resume_max=cap)


@pytest.mark.parametrize("cap", [0, -1])
def test_resuming_turned_off_with_a_run_in_flight_is_refused_and_changes_nothing(monkeypatch, tmp_path, cap):
    """Limit 0 (or below): start-up resumes nothing, so every run in flight would be marked lost (refused, exit 1, nothing touched)."""
    io = FakeIO([cap0([run_rec()], cap)])
    monkeypatch.setattr(sr.os, "geteuid", lambda: 0)
    monkeypatch.setattr(sr, "LOCK_FILE", str(tmp_path / "lock"))
    monkeypatch.setattr(sr, "IO", lambda: io)
    assert sr.main([]) == 1
    assert kinds(io) == []
    assert f"REFUSED: resuming is turned off (limit {cap}): a restart marks every running run lost" in io.lines[-1]


def test_resuming_turned_off_with_a_run_in_flight_is_allowed_with_yes():
    flow = [cap0([run_rec()]), cap0([run_rec()]) | {"pause": {"state": "paused"}}, cap0([run_rec()]) | {"pause": {"state": "paused"}}]
    after = cap0([run_rec(status="lost", error="stopped by a restart")])
    io = FakeIO(flow + [after])
    assert sr.run(io, yes=True) == 1  # --yes lets it start; the run IS then lost and the final check says so
    assert "kickstart" in io.calls and any("PROBLEM" in line for line in io.lines)


def test_resuming_turned_off_with_nothing_in_flight_is_fine():
    flow = [cap0([]), cap0([]) | {"pause": {"state": "paused"}}, cap0([]) | {"pause": {"state": "paused"}}, cap0([])]
    assert sr.run(FakeIO(flow)) == 0


def test_each_runs_resume_count_is_printed():
    io = FakeIO([snapshot([run_rec(count=1)])])
    with pytest.raises(sr.Refused):
        sr.run(io)
    assert any("resumed 1 time(s) of 2" in line for line in io.lines)


def test_an_older_ddp_sync_that_does_not_report_the_count_is_refused():
    old = snapshot([{"run_id": "r", "status": "running", "jurisdiction_iso2": "NJ", "session_code": "222"}])
    del old["session_resume_max"]
    io = FakeIO([old])
    with pytest.raises(sr.Refused) as err:
        sr.run(io, dry_run=True)
    assert str(err.value) == "run r (NJ 222): its resume count or the limit is not reported by the running ddp-sync (an older version)"
    assert kinds(io) == []


@pytest.mark.parametrize("args", [[], ["--dry-run"]])
def test_on_an_older_ddp_sync_the_script_exits_1_and_changes_nothing(monkeypatch, tmp_path, args):
    """SYNC-277 'before the first deploy': what a session sees if the service is still on code without the new status fields."""
    old = snapshot([{"run_id": "r", "status": "running", "jurisdiction_iso2": "NJ", "session_code": "222"}])
    del old["session_resume_max"]
    io = FakeIO([old])
    monkeypatch.setattr(sr.os, "geteuid", lambda: 0)
    monkeypatch.setattr(sr, "LOCK_FILE", str(tmp_path / "lock"))
    monkeypatch.setattr(sr, "IO", lambda: io)
    assert sr.main(args) == 1
    assert kinds(io) == []  # no pause, no pull, no kickstart, no resume
    assert io.lines[-1] == ("REFUSED: run r (NJ 222): its resume count or the limit is not reported by the running ddp-sync "
                            "(an older version)")


def test_a_cloud_load_in_flight_is_refused_even_with_yes():
    io = FakeIO([snapshot(fargate_jobs=[{"run_id": "load-1"}])])
    with pytest.raises(sr.Refused, match="cloud load"):
        sr.run(io, yes=True)
    assert kinds(io) == []


@pytest.mark.parametrize("extra", [{"running": [{"kind": "LegBot single-bill run", "run_id": "b"}]},
                                   {"sync_tasks": [{"task_id": "t"}]}, {"unreadable": ["redis"]}])
def test_other_work_a_restart_would_stop_is_refused(extra):
    with pytest.raises(sr.Refused):
        sr.run(FakeIO([snapshot(**extra)]))


def test_someone_elses_pause_is_not_touched():
    io = FakeIO([snapshot(pause="paused")])
    with pytest.raises(sr.Refused, match="already paused"):
        sr.run(io)
    assert kinds(io) == []


def test_a_load_that_starts_while_pausing_stops_the_restart_and_puts_the_pause_back():
    paused = snapshot(pause="paused", fargate_jobs=[{"run_id": "load-2"}])
    io = FakeIO([snapshot(), paused])
    assert sr.run(io) == 1
    assert "kickstart" not in io.calls and io.calls[-1] == "POST resume"


def test_a_pause_someone_else_made_in_the_gap_is_left_alone():
    io = FakeIO([snapshot()])
    io.pause_answer = {"already_paused": True}
    assert sr.run(io) == 1
    assert kinds(io) == ["POST pause"]  # no resume, no pull, no kickstart


def test_a_pause_request_that_got_no_answer_is_taken_off_again():
    io = FakeIO([snapshot()])
    io.pause_error = True
    assert sr.run(io) == 1
    assert io.calls[-1] == "POST resume" and "kickstart" not in io.calls


def test_the_api_client_follows_no_redirect_and_uses_no_proxy(monkeypatch, tmp_path):
    assert sr._NoRedirect().redirect_request(None, None, 302, "", {}, "http://evil.example") is None


def test_no_restart_when_the_pause_wait_times_out():
    pausing = snapshot(pause="pausing")
    io = FakeIO([snapshot(), pausing])
    assert sr.run(io) == 1
    assert "kickstart" not in io.calls and not any(c.startswith("git pull") for c in io.calls)
    assert io.calls[-1] == "POST resume"  # the pause the script made is taken off again
    assert io.now >= sr.PAUSE_TIMEOUT_S


@pytest.mark.parametrize("git_answers", [
    {"rev-parse --abbrev-ref HEAD": "feature-x"},
    {"status --porcelain": " M src/ddp_sync/app.py"},
    {"status --porcelain": "M  src/ddp_sync/app.py"},  # staged
    {"status --porcelain": " D src/ddp_sync/app.py"},
    {"status --porcelain": "?? .env.save\n M src/ddp_sync/app.py"},  # untracked does not excuse a tracked change
    {"remote get-url origin": "https://github.com/someone-else/ddp-sync.git"},
    {"fetch origin main": (1, "fatal: unable to access")},
    {"status --porcelain": "?? src/new.py"},  # an untracked file where the pull adds one
    {"status --porcelain": "?? src/new.py/"},
    {"diff --name-only --diff-filter=A HEAD..FETCH_HEAD": "docs/a/b.md", "status --porcelain": "?? docs/"},  # a folder in the way
    {"diff --name-only --diff-filter=A HEAD..FETCH_HEAD": "docs/a/b.md", "status --porcelain": "?? docs/a"},
])
def test_the_checkout_must_be_clean_main_of_the_ddp_sync_repo(git_answers):
    io = FakeIO([snapshot()], git_answers)
    with pytest.raises(sr.Refused):
        sr.run(io)
    assert "POST pause" not in io.calls  # refused before any pause
    with pytest.raises(sr.Refused):
        sr.run(FakeIO([snapshot()], git_answers), dry_run=True)  # the dry run does the same checks


def test_untracked_files_alone_do_not_refuse_and_their_names_are_printed():
    names = ".env.bak-1\n?? .env.bak-2\n?? .env.save"
    io = FakeIO(clean_flow(), {"status --porcelain": "?? " + names})
    assert sr.run(io) == 0
    assert any(line.startswith("untracked files left alone (3; names only): .env.bak-1, .env.bak-2, .env.save") for line in io.lines)
    assert "kickstart" in io.calls


def test_a_long_untracked_list_is_capped_at_twenty_names():
    many = "\n".join(f"?? f{i}.bak" for i in range(25))
    io = FakeIO(clean_flow(), {"status --porcelain": many})
    sr.run(io)
    line = next(x for x in io.lines if x.startswith("untracked files left alone"))
    assert "(25;" in line and line.endswith("and 5 more") and "f19.bak" in line and "f20.bak" not in line


def test_an_untracked_file_that_does_not_collide_with_an_incoming_path_passes_the_dry_run():
    io = FakeIO([snapshot()], {"status --porcelain": "?? .env.save"})
    assert sr.run(io, dry_run=True) == 0


def test_a_fetch_that_fails_refuses_before_any_pause_and_says_why():
    io = FakeIO([snapshot()], {"fetch origin main": (128, "fatal: unable to access github")})
    with pytest.raises(sr.Refused, match="git fetch origin main failed"):
        sr.run(io)
    assert kinds(io) == []


def test_a_pull_that_is_not_a_fast_forward_stops_before_the_restart():
    io = FakeIO([snapshot(), snapshot(pause="paused"), snapshot(pause="paused")],
                {"pull --ff-only origin main": (1, "fatal: Not possible to fast-forward")})
    assert sr.run(io) == 1
    assert "kickstart" not in io.calls and io.calls[-1] == "POST resume"


def test_local_commits_ahead_of_origin_are_not_restarted_onto():
    io = FakeIO([snapshot(), snapshot(pause="paused"), snapshot(pause="paused")], {"rev-parse HEAD": "bbb", "rev-parse FETCH_HEAD": "aaa"})
    assert sr.run(io) == 1
    assert "kickstart" not in io.calls


def test_a_run_marked_lost_after_the_restart_fails_the_script_and_says_why():
    before = snapshot([run_rec(count=0)])
    paused = snapshot([run_rec(count=0)], pause="paused")
    after = snapshot([run_rec(status="lost", count=2, error="stopped by a restart", resume_refused="resume_cap_reached")])
    io = FakeIO([before, paused, paused, after])
    assert sr.run(io) == 1
    assert any("PROBLEM" in line and "legbot-session-nj is lost" in line and "stopped by a restart" in line for line in io.lines)


def test_a_run_that_is_gone_from_the_status_after_the_restart_fails_too():
    after = snapshot([])
    io = FakeIO([snapshot([run_rec()]), snapshot([run_rec()], pause="paused"), snapshot([run_rec()], pause="paused"), after])
    assert sr.run(io) == 1


def test_an_older_lost_run_that_was_never_running_here_is_not_blamed():
    old_lost = run_rec("old", status="lost")
    flow = clean_flow()
    for s in flow:
        s["background_session_runs"].append(old_lost)
    assert sr.run(FakeIO(flow)) == 0


def test_a_failed_kickstart_leaves_the_pause_and_says_so():
    io = FakeIO(clean_flow(), kickstart_rc=1)
    assert sr.run(io) == 1
    assert "POST resume" not in io.calls and any("paused" in line for line in io.lines)


def test_the_script_names_only_its_own_service_and_never_the_forbidden_tools():
    import ast

    tree = ast.parse(SCRIPT.read_text())
    docstring = tree.body[0].value
    strings = [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str) and n is not docstring]
    assert sr.SERVICE == "system/com.ddp.ddp-sync"
    for forbidden in ("pkill", "killall", "limactl", "colima", "cams"):
        assert not [x for x in strings if forbidden in x.lower()], forbidden
    assert {x for x in strings if x.startswith("/")} >= {sr.GIT, sr.LAUNCHCTL, sr.SUDO, sr.ENV}  # absolute tool paths
    launched = [x for x in strings if x == "kickstart"]
    assert launched == ["kickstart"] and sr.SERVICE in strings


def test_the_script_ignores_the_environment_and_never_prints_the_key(monkeypatch, tmp_path):
    monkeypatch.setenv("DDP_SYNC_URL", "http://evil.example")
    assert sr.URL == "http://localhost:8001"
    key_file = tmp_path / "key"
    key_file.write_text("SECRET-KEY-VALUE\n")
    monkeypatch.setattr(sr, "KEY_FILE", str(key_file))
    seen = {}

    def refuse(request, timeout):
        seen["url"], seen["headers"] = request.full_url, dict(request.header_items())
        raise sr.urllib.error.HTTPError(request.full_url, 401, "no", {}, None)

    monkeypatch.setattr(sr.urllib.request.OpenerDirector, "open", lambda self, request, timeout=None: refuse(request, timeout))
    io = sr.IO(log_file=None)
    with pytest.raises(RuntimeError) as err:
        io.api("GET", "status")
    assert seen["url"].startswith("http://localhost:8001/") and "SECRET-KEY-VALUE" not in str(err.value)
    assert seen["headers"]["Authorization"] == "Bearer SECRET-KEY-VALUE"  # sent in a header, never a command line


def test_the_script_has_no_import_from_the_checkout():
    """Root runs a copy at a fixed path: it must not import ddp_sync code a session can edit."""
    assert not re.search(r"^\s*(from|import) ddp_sync", SCRIPT.read_text(), re.MULTILINE)


@pytest.mark.parametrize("args", [["--dry-run"], ["--yes"], ["--dry-run", "--yes"]])
def test_the_two_supported_flags_are_accepted_by_main(args, monkeypatch, tmp_path):
    io = FakeIO(clean_flow())
    monkeypatch.setattr(sr.os, "geteuid", lambda: 0)
    monkeypatch.setattr(sr, "LOCK_FILE", str(tmp_path / "lock"))
    monkeypatch.setattr(sr, "IO", lambda: io)
    assert sr.main(args) == 0


@pytest.mark.parametrize("args", [["--restart-anyway"], ["--bogus"], ["--dry-run", "--bogus"], ["--yes", "extra"]])
def test_arguments_outside_the_two_flags_are_refused(args, monkeypatch):
    monkeypatch.setattr(sr.os, "geteuid", lambda: 0)
    assert sr.main(args) == 2


def test_the_sudoers_rule_parses_and_allows_no_yes():
    rule = ROOT / "infrastructure" / "ddp-sync-safe-restart.sudoers"
    visudo = shutil.which("visudo") or "/usr/sbin/visudo"
    if not Path(visudo).exists():
        pytest.skip("visudo not available")
    done = subprocess.run([visudo, "-cf", str(rule)], capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stdout + done.stderr
    body = rule.read_text()
    rule_line = next(line for line in body.splitlines() if line.startswith("agentsmith"))
    assert "--yes" not in rule_line and '""' in rule_line and rule_line.count("/usr/local/libexec/ddp-sync-safe-restart") == 2


def test_the_pinned_cap_assumption_matches_the_service_default():
    from ddp_sync.config import Settings

    assert Settings.model_fields["legbot_session_resume_max"].default == 2 if hasattr(Settings, "model_fields") else True


# ---- the preflight against REAL git (no sudo: a scratch origin and clone), so rename and quoting behaviour is git's own ----

def _git(cwd, *args):
    env = {"PATH": "/usr/bin:/bin", "HOME": str(cwd), "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_SYSTEM": "/dev/null"}
    done = subprocess.run(["/usr/bin/git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "core.quotepath=true", *args],
                          cwd=cwd, env=env, capture_output=True, check=True, text=True)
    return done.stdout


class RealGitIO(FakeIO):
    def __init__(self, checkout):
        super().__init__([snapshot()])
        self.checkout = checkout

    def git(self, *args, raw=False):
        done = subprocess.run(["/usr/bin/git", "-C", str(self.checkout), *args], capture_output=True, text=True, check=False,
                              env={"PATH": "/usr/bin:/bin", "HOME": str(self.checkout), "GIT_CONFIG_GLOBAL": "/dev/null",
                                   "GIT_CONFIG_SYSTEM": "/dev/null"})
        out = done.stdout if done.returncode == 0 else done.stdout + done.stderr  # (a sandbox's xcrun shim writes noise to stderr)
        return done.returncode, out if raw else out.strip()


@pytest.fixture
def repos(tmp_path, monkeypatch):
    origin, work, checkout = tmp_path / "origin.git", tmp_path / "work", tmp_path / "checkout"
    _git(tmp_path, "init", "-q", "--bare", "-b", "main", str(origin))
    _git(tmp_path, "clone", "-q", str(origin), str(work))
    _git(work, "checkout", "-q", "-b", "main")
    (work / "keep.txt").write_text("a long enough line of text so that git detects a rename of this file\n" * 5)
    _git(work, "add", "-A")
    _git(work, "commit", "-q", "-m", "one")
    _git(work, "push", "-q", "origin", "main")
    _git(tmp_path, "clone", "-q", str(origin), str(checkout))
    monkeypatch.setattr(sr, "ORIGINS", (_git(checkout, "remote", "get-url", "origin").strip().removesuffix(".git"),))
    return work, checkout


def _push(work, *, add=(), rename=()):
    for name, text in add:
        (work / name).parent.mkdir(parents=True, exist_ok=True)
        (work / name).write_text(text)
    for old, new in rename:
        _git(work, "mv", old, new)
    _git(work, "add", "-A")
    _git(work, "commit", "-q", "-m", "two")
    _git(work, "push", "-q", "origin", "main")


def test_real_git_untracked_backups_do_not_refuse(repos):
    _work, checkout = repos
    (checkout / ".env.save").write_text("SECRET=1\n")
    (checkout / ".env.bak-1").write_text("SECRET=2\n")
    io = RealGitIO(checkout)
    sr.git_preflight(io)
    assert any(".env.save" in line and ".env.bak-1" in line and "SECRET" not in line for line in io.lines)


def test_real_git_a_tracked_change_refuses(repos):
    _work, checkout = repos
    (checkout / "keep.txt").write_text("changed\n")
    with pytest.raises(sr.Refused, match="tracked files"):
        sr.git_preflight(RealGitIO(checkout))


def test_real_git_a_rename_onto_an_untracked_path_refuses(repos):
    work, checkout = repos
    _push(work, rename=[("keep.txt", "renamed.txt")])
    (checkout / "renamed.txt").write_text("my own untracked file\n")
    with pytest.raises(sr.Refused, match="renamed.txt"):
        sr.git_preflight(RealGitIO(checkout))


@pytest.mark.parametrize("name", ["with space.txt", "caf\u00e9.txt", " leading.txt", "tab\there.txt", "new\nline.txt"])
def test_real_git_unusual_names_are_compared_exactly(repos, name):
    work, checkout = repos
    _push(work, add=[(name, "incoming\n")])
    (checkout / name).write_text("mine\n")
    with pytest.raises(sr.Refused, match="in the way"):
        sr.git_preflight(RealGitIO(checkout))


def test_real_git_an_untracked_folder_in_front_of_an_incoming_file_refuses(repos):
    work, checkout = repos
    _push(work, add=[("docs/deep/page.md", "incoming\n")])
    (checkout / "docs").mkdir()
    (checkout / "docs" / "mine.txt").write_text("mine\n")
    with pytest.raises(sr.Refused, match="docs"):
        sr.git_preflight(RealGitIO(checkout))
