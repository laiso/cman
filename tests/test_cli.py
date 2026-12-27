"""End-to-end checks of the script commands that the skills run."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from self_output import is_cman_call, is_cman_output, without_cman_calls


ROOT = Path(__file__).resolve().parents[1]
LIST_SCRIPTS = ("sessions.py", "codex_sessions.py")


def _write(path: Path, rows: list[dict]):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")


@pytest.fixture
def home(tmp_path):
    root = tmp_path / "home"
    for project in ("app", "other"):
        cwd = root / "work" / project
        cwd.mkdir(parents=True)
        folder = "".join(c if c.isascii() and c.isalnum() else "-" for c in str(cwd))
        claude = root / ".claude" / "projects" / folder
        _write(claude / f"claude-{project}.jsonl", [
            {"type": "user", "cwd": str(cwd), "slug": f"plan-{project}", "message": {"content": f"shared key claude {project}"}},
        ])
        _write(claude / f"agent-{project}.jsonl", [
            {"type": "user", "cwd": str(cwd), "slug": f"plan-{project}", "message": {"content": "shared key subagent-marker"}},
        ])
        (claude / "memory").mkdir()
        (claude / "memory" / "MEMORY.md").write_text(f"note {project}\n", encoding="utf-8")
        plans = root / ".claude" / "plans"
        plans.mkdir(exist_ok=True)
        (plans / f"plan-{project}.md").write_text(f"# Plan {project}\n", encoding="utf-8")
        _write(root / ".codex" / "sessions" / f"{project}.jsonl", [
            {"type": "session_meta", "payload": {"id": f"codex-{project}", "cwd": str(cwd), "source": "cli"}},
            {"type": "response_item", "payload": {"type": "message", "role": "user", "content": [
                {"type": "input_text", "text": f"shared key codex {project}"}]}},
        ])
    return root


def _run(home: Path, script: str, *args: str, cwd: Path | None = None):
    env = {k: v for k, v in os.environ.items() if not k.startswith("CMAN_") and k != "CODEX_HOME"}
    env["HOME"] = str(home)
    return subprocess.run(
        [sys.executable, str(ROOT / "scripts" / script), *args],
        cwd=cwd or home, env=env, text=True, capture_output=True, check=False,
    )


@pytest.mark.parametrize("script", [*LIST_SCRIPTS, "plans.py", "memory.py"])
def test_current_project_limits_output_to_the_working_directory(home, script):
    scoped = _run(home, script, "--current-project", cwd=home / "work" / "app")
    everything = _run(home, script, cwd=home / "work" / "app")

    assert scoped.returncode == everything.returncode == 0
    assert "app" in scoped.stdout
    assert "other" not in scoped.stdout
    assert "app" in everything.stdout and "other" in everything.stdout


def test_current_project_filter_applies_before_the_limit(home):
    old = home / ".codex" / "sessions" / "app.jsonl"
    os.utime(old, (1_000_000_000, 1_000_000_000))
    result = _run(home, "codex_sessions.py", "-n", "1", "--current-project", cwd=home / "work" / "app")
    assert "codex-app" in result.stdout


@pytest.mark.parametrize("script", [*LIST_SCRIPTS, "plans.py"])
def test_missing_history_is_not_an_error(tmp_path, script):
    result = _run(tmp_path, script)
    assert result.returncode == 0
    assert "found" in result.stdout
    assert result.stderr == ""


def test_plans_skip_subagent_sessions(home):
    assert "agent-app" not in _run(home, "plans.py").stdout


def test_codex_search_supports_since_and_offset(home):
    script = "codex_sessions.py"
    assert _run(home, script, "shared key", "--since", "2999-01-01").stdout.startswith("No ")
    page = _run(home, script, "shared key", "-n", "1", "--offset", "1").stdout
    assert "[1]" in page and "[2]" not in page
    assert _run(home, script, "shared key", "--offset", "2").stdout.startswith("No ")


@pytest.mark.parametrize("script", [*LIST_SCRIPTS, "grep.py"])
def test_limits_are_clamped(home, script):
    keyword = ["shared"] if script == "grep.py" else []
    result = _run(home, script, *keyword, "-n", "0")
    assert result.returncode == 0
    assert "[1]" in result.stdout and "[2]" not in result.stdout


@pytest.mark.parametrize("script,flag", [
    ("sessions.py", "--path"),
    ("codex_sessions.py", "--path"),
    ("search_all.py", "--claude-path"),
    ("search_all.py", "--codex-path"),
])
def test_paths_outside_the_history_roots_are_rejected(home, tmp_path, script, flag):
    keyword = ["shared"] if script == "search_all.py" else []
    result = _run(home, script, *keyword, flag, str(tmp_path / "elsewhere"))
    assert result.returncode != 0
    assert "must be inside" in result.stderr


def test_keyword_after_separator_may_start_with_a_dash(home):
    result = _run(home, "search_all.py", "-n", "5", "--", "--source")
    assert result.returncode == 0
    assert "No all results found" in result.stdout


def test_a_recorded_search_is_not_returned_as_a_source(home):
    """Another agent's text must not be attributed to the session that searched for it."""
    output = _run(home, "search_all.py", "-n", "20", "--", "shared key").stdout
    command = f"python3 \"{ROOT}/scripts/search_all.py\" -n 20 -- 'shared key'"
    _write(home / ".claude" / "projects" / "p" / "claude-searcher.jsonl", [
        {"type": "assistant", "cwd": "/tmp", "message": {"content": [
            {"type": "tool_use", "id": "t1", "name": "Bash", "input": {"command": command}}]}},
        {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "t1", "content": output}]},
         "toolUseResult": {"stdout": output, "stderr": ""}},
    ])

    again = _run(home, "search_all.py", "-n", "20", "--", "shared key").stdout

    assert "searcher" not in again
    assert "subagent-marker" not in again
    for agent in ("claude --resume claude-app", "codex resume codex-app"):
        assert agent in again


def test_self_output_detection_keeps_ordinary_work():
    assert is_cman_call("Bash", {"command": "cd /x && python3 '/a b/scripts/codex_sessions.py' -n 5"})
    assert is_cman_call("mcp__plugin_cman_cman__search_all", {"keyword": "x"})
    assert not is_cman_call("Bash", {"command": "git log -- scripts/search_all.py"})
    assert not is_cman_call("Bash", {"command": "python3 scripts/smoke.py"})
    assert not is_cman_call("Read", {"file_path": "/x/scripts/sessions.py"})
    assert is_cman_output('No all results found matching "x"')
    assert not is_cman_output("No sessions table in the database")


@pytest.mark.parametrize("args", [("--source", "pi"), ("--pi-path", "/tmp")])
def test_removed_pi_options_are_rejected(home, args):
    result = _run(home, "search_all.py", *args, "--", "shared key")
    assert result.returncode == 2
    assert not result.stdout


def test_pages_keep_totals_and_stable_ties(home):
    for log in home.rglob("*.jsonl"):
        os.utime(log, (1000, 1000))
    def page(offset):
        return _run(home, "search_all.py", "-n", "2", "--offset", str(offset), "--", "shared key")
    first, last = page(0), page(2)
    assert first.returncode == last.returncode == 0
    assert "Showing 1-2 of 4" in first.stdout and "Next offset: 2" in first.stdout
    assert "Claude: 2 / Codex: 2 / Memory: 0" in first.stdout
    assert "Showing 3-4 of 4" in last.stdout and "Next offset" not in last.stdout
    for session in ("claude-app", "claude-other", "codex-app", "codex-other"):
        assert (first.stdout + last.stdout).count(session) == 1
    assert "Showing 0 of 4" in page(4).stdout
    assert page(-1).returncode == 2


@pytest.mark.parametrize("source", ["claude", "codex"])
def test_read_one_local_session(home, source):
    if source == "codex":
        path = home / ".codex/sessions/app.jsonl"
        archive = home / ".codex/archived_sessions"
        archive.mkdir()
        path.rename(archive / "rollout-2026-02-01T12-00-00-codex-app.jsonl")
    result = _run(home, "read_session.py", "--source", source, "--", source + "-app")
    assert result.returncode == 0, result.stderr
    assert f"user: shared key {source} app" in result.stdout
    assert "other" not in result.stdout
    assert is_cman_output(result.stdout)


@pytest.mark.parametrize("name", ["../app", "agent-app", "claude", "claude-*", "missing"])
def test_read_rejects_bad_ids(home, name):
    result = _run(home, "read_session.py", "--source", "claude", "--", name)
    assert result.returncode and not result.stdout


def test_read_rejects_symlink_and_ambiguous_id(home):
    dest = home / ".claude/projects/dup/claude-app.jsonl"
    dest.parent.mkdir()
    dest.symlink_to(home / ".codex/sessions/app.jsonl")
    for _ in range(2):
        result = _run(home, "read_session.py", "--source", "claude", "--", "claude-app")
        assert result.returncode and not result.stdout
        dest.unlink()
        dest.write_text("{}\n")


@pytest.mark.parametrize("meta", [{"id": "wrong"}, {"id": "id", "source": {"subagent": {}}}])
def test_read_checks_metadata_before_output(home, meta):
    _write(home / ".codex/sessions/id.jsonl", [
        {"type": "message", "role": "user", "content": "secret"},
        {"type": "session_meta", "payload": meta},
    ])
    result = _run(home, "read_session.py", "--source", "codex", "id")
    assert result.returncode and not result.stdout


@pytest.mark.parametrize("folder,script,args", [
    (".claude/projects", "sessions.py", []),
    (".codex/sessions", "codex_sessions.py", []),
    (".claude/rules", "search_all.py", ["--source", "memory", "test"]),
    (".codex/sessions", "search_all.py", ["shared"]),
    (".claude/projects", "search_all.py", ["--source", "claude", "shared"]),
])
def test_denied_directory_is_not_zero_hits(home, folder, script, args):
    path = home / folder
    path.mkdir(exist_ok=True)
    path.chmod(0)
    try:
        if os.access(path, os.R_OK):
            pytest.skip("process can read mode-000 directories")
        result = _run(home, script, *args)
        assert result.returncode != 0 and result.stderr
        assert "found" not in result.stdout
    finally:
        path.chmod(0o755)


def test_read_only_opens_selected_file(home, monkeypatch):
    import read_session
    monkeypatch.setenv("CMAN_CLAUDE_PROJECTS_DIR", str(home / ".claude/projects"))
    opened = []
    original = Path.open

    def record(path, *args, **kwargs):
        opened.append(path.name)
        return original(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", record)
    assert read_session.transcript("claude", "claude-app") == ["user: shared key claude app"]
    assert opened == ["claude-app.jsonl"]


@pytest.mark.parametrize("command", [
    "python3 /p/cman/scripts/search_all.py -- x",
    "python3 /p/my\\ tools/scripts/sessions.py",
    "/usr/bin/python3 '/a b/scripts/plans.py'",
    '"$CMAN_PYTHON" "/p/scripts/read_session.py" --source codex -- id',
    '"/opt/my tools/python3" "/p/scripts/memory.py" -n 5 2>&1 | head -5 || true',
    "# find it; don't stop\ncd '/w/my app'\nLANG=C python3 /p/scripts/grep.py x",
    "python3 scripts/search_all.py -n 20 -- 'a; b && c'",
    "python3 /p/scripts/sessions.py && python3 /p/scripts/codex_sessions.py",
])
def test_cman_only_commands_are_recognized(command):
    assert is_cman_call("Bash", {"command": command})


@pytest.mark.parametrize("command", [
    "python3 scripts/sessions.py needle",
    "python3 /w/dbscripts/sessions.py needle",
    "python3 /p/scripts/read_session.py needle",
    "git commit -m 'python3 /p/scripts/search_all.py -- x'",
    "git commit -m 'a\npython3 /p/scripts/search_all.py -- x'",
    "cat > note <<'E'\npython3 /p/scripts/search_all.py -- x\nE",
    "make 2>&1 | tee log",
])
def test_other_commands_stay_whole(command):
    assert not is_cman_call("Bash", {"command": command})
    assert without_cman_calls({"command": command}) == {"command": command}


def test_other_work_next_to_a_cman_call_is_kept():
    mixed = {"command": "git commit -m work && python3 /p/scripts/search_all.py -- needle; echo end"}
    assert not is_cman_call("Bash", mixed)
    kept = without_cman_calls(mixed)["command"]
    assert "git commit -m work" in kept and "echo end" in kept and "needle" not in kept
    assert without_cman_calls("text") == "text"


def test_dangling_log_and_markdown_folder_do_not_stop_search(home):
    (home / ".claude/projects/gone.jsonl").symlink_to(home / "nowhere")
    (home / ".codex/sessions/gone.jsonl").symlink_to(home / "nowhere")
    (home / ".claude/projects/p/memory/folder.md").mkdir(parents=True)
    result = _run(home, "search_all.py", "shared key")
    assert result.returncode == 0, result.stderr
    assert "Claude: 2 / Codex: 2 / Memory: 0" in result.stdout


@pytest.mark.parametrize("locked", [".claude/plans", ".claude/projects/log.jsonl"])
def test_plans_reports_what_it_cannot_read(home, locked):
    _write(home / ".claude/projects/log.jsonl", [{"type": "user", "cwd": "/w", "slug": "plan"}])
    (home / ".claude/plans").mkdir(exist_ok=True)
    (home / ".claude/plans/plan.md").write_text("# plan\n")
    path = home / locked
    path.chmod(0)
    try:
        if os.access(path, os.R_OK):
            pytest.skip("process can read mode-000 files")
        result = _run(home, "plans.py")
        assert result.returncode == 1 and locked in result.stderr
        assert "No plans found" not in result.stdout
    finally:
        path.chmod(0o755)


def test_read_skips_damaged_lines_and_says_so(home):
    log = home / ".claude/projects/cut.jsonl"
    log.write_bytes(b'{"type":"user","message":{"content":"kept \\ud83d"}}\n{"type":"us\xe6')
    result = _run(home, "read_session.py", "--source", "claude", "--", "cut")
    assert result.returncode == 0, result.stderr
    assert "user: kept" in result.stdout and "[Incomplete: 1 damaged log line(s) skipped]" in result.stdout


def test_read_accepts_a_forked_codex_log(home):
    _write(home / ".codex/sessions/rollout-2026-02-01T12-00-00-fork.jsonl", [
        {"type": "session_meta", "payload": {"id": "fork", "cwd": "/w", "source": "cli"}},
        {"type": "session_meta", "payload": {"id": "parent", "cwd": "/w", "source": "cli"}},
        {"type": "message", "role": "user", "content": "forked work"},
    ])
    result = _run(home, "read_session.py", "--source", "codex", "--", "fork")
    assert result.returncode == 0 and "user: forked work" in result.stdout
