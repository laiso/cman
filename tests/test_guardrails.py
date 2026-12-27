"""Guardrails on what the scripts import, print and scan."""

import ast
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from path_guard import ensure_allowed_path
from scan import iter_jsonl_files


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
ESCAPES = "\x1b[31m\x1b]0;owned\x07\x08"
HOSTILE = "a b; touch pwned; $(touch pwned) `touch pwned` 'q"


@pytest.mark.parametrize("script", sorted(SCRIPTS.glob("*.py")), ids=lambda path: path.name)
def test_scripts_import_only_the_standard_library(script):
    allowed = sys.stdlib_module_names | {path.stem for path in SCRIPTS.glob("*.py")}
    imported = set()
    for node in ast.walk(ast.parse(script.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            imported |= {alias.name.split(".")[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            imported.add((node.module or "").split(".")[0])
    extra = sorted(imported - allowed)
    assert not extra, f"{script.name} imports {extra}. Users install no packages: use the standard library or a module in scripts/."


@pytest.fixture
def hostile_home(tmp_path):
    home = tmp_path / "home"
    cwd = home / "work" / HOSTILE
    cwd.mkdir(parents=True)
    project = home / ".claude" / "projects" / "p"
    (project / "memory").mkdir(parents=True)
    (project / "memory" / "MEMORY.md").write_text(f"shared {ESCAPES}note\n", encoding="utf-8")
    (project / "safe-id.jsonl").write_text(json.dumps(
        {"type": "user", "cwd": str(cwd), "slug": HOSTILE, "message": {"content": f"shared {ESCAPES}text"}}) + "\n")
    plans = home / ".claude" / "plans"
    plans.mkdir()
    (plans / f"{HOSTILE}.md").write_text(f"# shared {ESCAPES}plan\n", encoding="utf-8")
    codex = home / ".codex" / "sessions"
    codex.mkdir(parents=True)
    for name, session_id in (("hostile", HOSTILE), ("safe-id", "safe-id")):
        (codex / f"{name}.jsonl").write_text("".join(json.dumps(row) + "\n" for row in (
            {"type": "session_meta", "payload": {"id": session_id, "cwd": str(cwd), "source": "cli"}},
            {"type": "response_item", "payload": {"type": "message", "role": "user", "content": [
                {"type": "input_text", "text": f"shared {ESCAPES}text"}]}},
        )))
    return home


def _environment(home: Path) -> dict:
    env = {k: v for k, v in os.environ.items() if not k.startswith("CMAN_") and k != "CODEX_HOME"}
    return {**env, "HOME": str(home)}


def _stdout(home: Path, script: str, *args: str) -> str:
    result = subprocess.run([sys.executable, str(SCRIPTS / script), *args],
                            cwd=home, env=_environment(home), text=True, capture_output=True, check=False)
    assert result.returncode == 0, result.stderr
    return result.stdout


@pytest.mark.parametrize("command", [
    ("sessions.py",),
    ("codex_sessions.py",),
    ("codex_sessions.py", "shared"),
    ("grep.py", "shared"),
    ("search_all.py", "--source", "claude", "shared"),
    ("search_all.py", "--source", "codex", "shared"),
    ("search_all.py", "--source", "memory", "shared"),
    ("plans.py",),
    ("memory.py",),
    ("memory.py", "--cat", "MEMORY"),
    ("read_session.py", "--source", "claude", "safe-id"),
    ("read_session.py", "--source", "codex", "safe-id"),
], ids=" ".join)
def test_output_has_no_terminal_control_sequences(hostile_home, command):
    output = _stdout(hostile_home, *command)
    assert "shared" in output
    assert not [c for c in output if ord(c) < 32 and c not in "\t\n"], "Pass log text through sanitize.strip_unsafe_terminal"


@pytest.mark.parametrize("command", [
    ("sessions.py",),
    ("codex_sessions.py",),
    ("codex_sessions.py", "shared"),
    ("grep.py", "shared"),
    ("search_all.py", "shared"),
    ("plans.py",),
], ids=" ".join)
def test_printed_commands_are_safe_to_paste(hostile_home, tmp_path, command):
    stubs = tmp_path / "bin"
    stubs.mkdir()
    for name in ("claude", "codex", "open"):
        (stubs / name).write_text(f'#!/bin/sh\nprintf "%s\\0" {name} "$PWD" "$@"\n')
        (stubs / name).chmod(0o755)
    env = _environment(hostile_home)
    env["PATH"] = f"{stubs}{os.pathsep}{env['PATH']}"

    cwd = str(hostile_home / "work" / HOSTILE)
    plan = str(hostile_home / ".claude" / "plans" / f"{HOSTILE}.md")
    expected = {
        ("claude", cwd, "--resume", "safe-id"),
        ("codex", cwd, "resume", "safe-id"),
        ("codex", cwd, "resume", HOSTILE),
        ("open", str(hostile_home), plan),
    }
    lines = [line.strip() for line in _stdout(hostile_home, *command).splitlines()]
    pasted = [line for line in lines if line.startswith(("cd ", "claude ", "codex ", "open "))]
    assert pasted
    for line in pasted:
        run = subprocess.run(["sh", "-c", line], cwd=hostile_home, env=env, text=True, capture_output=True, check=False)
        assert tuple(run.stdout.split("\0")[:-1]) in expected, f"Build this with sanitize.shell_cd_command: {line}"
    assert not list(tmp_path.rglob("pwned"))


def test_scan_stops_at_the_configured_number_of_files(tmp_path, monkeypatch):
    for index in range(3):
        (tmp_path / f"{index}.jsonl").touch()
    monkeypatch.setenv("CMAN_MAX_SCAN_FILES", "2")
    assert len(list(iter_jsonl_files(tmp_path))) == 2


def test_only_an_explicit_override_allows_other_paths(tmp_path, monkeypatch):
    monkeypatch.setenv("CMAN_ALLOW_ARBITRARY_PATH", "0")
    with pytest.raises(ValueError):
        ensure_allowed_path(tmp_path, [tmp_path / "root"])
    monkeypatch.setenv("CMAN_ALLOW_ARBITRARY_PATH", "1")
    assert ensure_allowed_path(tmp_path, [tmp_path / "root"]) == tmp_path
