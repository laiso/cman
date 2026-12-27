#!/usr/bin/env python3

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def write_fixture(base_dir: Path) -> tuple[Path, Path]:
    claude_dir = base_dir / ".claude"
    project_dir = claude_dir / "projects" / "-private-tmp-cman-e2e-project"
    project_dir.mkdir(parents=True, exist_ok=True)

    session_id = "11111111-1111-4111-8111-111111111111"
    session = project_dir / f"{session_id}.jsonl"
    rows = [
        {
            "type": "summary",
            "cwd": "/private/tmp/cman-e2e-project",
            "slug": "synthetic-plan",
            "summary": "Synthetic cman smoke summary",
        },
        {"type": "user", "message": {"content": "Investigate cman smoke test"}},
        {
            "type": "assistant",
            "message": {
                "content": "Confirmed the synthetic cman smoke test session is readable."
            },
        },
    ]
    session.write_text(
        "\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n",
        encoding="utf-8",
    )

    plans_dir = claude_dir / "plans"
    plans_dir.mkdir(parents=True, exist_ok=True)
    (plans_dir / "synthetic-plan.md").write_text(
        "# Synthetic cman E2E plan\n\nThis is safe fixture data.\n",
        encoding="utf-8",
    )

    memory_dir = project_dir / "memory"
    memory_dir.mkdir(exist_ok=True)
    (memory_dir / "MEMORY.md").write_text(
        "- Synthetic memory item for cman E2E\n",
        encoding="utf-8",
    )

    codex_sessions_dir = base_dir / ".codex" / "sessions"
    codex_sessions_dir.mkdir(parents=True, exist_ok=True)
    codex_rows = [
        {
            "type": "session_meta",
            "payload": {
                "id": "codex-smoke-id",
                "cwd": "/private/tmp/cman-e2e-project",
                "source": "cli",
            },
        },
        {
            "type": "response_item",
            "payload": {
                "type": "message",
                "role": "user",
                "content": [{"type": "input_text", "text": "Investigate Codex cman updates"}],
            },
        },
        {
            "type": "response_item",
            "payload": {
                "type": "message",
                "role": "assistant",
                "content": [{"type": "output_text", "text": "Confirmed Codex cman smoke memory"}],
            },
        },
    ]
    (codex_sessions_dir / "codex-smoke.jsonl").write_text(
        "\n".join(json.dumps(row, ensure_ascii=False) for row in codex_rows) + "\n",
        encoding="utf-8",
    )
    codex_subagent_rows = [
        {
            "type": "session_meta",
            "payload": {
                "id": "codex-subagent-id",
                "cwd": "/private/tmp/cman-e2e-project",
                "source": {"subagent": "review"},
            },
        },
        {
            "type": "response_item",
            "payload": {
                "type": "message",
                "role": "user",
                "content": [{"type": "input_text", "text": "cman forbidden-subagent-marker"}],
            },
        },
    ]
    (codex_sessions_dir / "codex-subagent.jsonl").write_text(
        "\n".join(json.dumps(row, ensure_ascii=False) for row in codex_subagent_rows) + "\n",
        encoding="utf-8",
    )

    return claude_dir, codex_sessions_dir


def run_command(args, env, cwd=ROOT):
    result = subprocess.run(
        args,
        cwd=cwd,
        env=env,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    output = result.stdout + result.stderr
    if result.returncode != 0:
        print(output, file=sys.stderr)
        raise SystemExit(result.returncode)
    return output


def assert_contains(name: str, output: str, expected: str):
    if expected not in output:
        print(f"{name}: expected to find {expected!r}", file=sys.stderr)
        print(output, file=sys.stderr)
        raise SystemExit(1)


def run_script_smoke(claude_dir: Path, codex_sessions_dir: Path):
    env = os.environ.copy()
    env["CMAN_CLAUDE_DIR"] = str(claude_dir)
    env["CMAN_CODEX_SESSIONS_DIR"] = str(codex_sessions_dir)

    checks = [
        (
            "sessions",
            ["python3", "scripts/sessions.py", "-n", "5", "--exclude-subagents"],
            "Investigate cman smoke test",
        ),
        (
            "sessions since",
            ["python3", "scripts/sessions.py", "-n", "5", "--exclude-subagents", "--since", "2026-06-26"],
            "Investigate cman smoke test",
        ),
        ("grep", ["python3", "scripts/grep.py", "cman", "-n", "5"], "Confirmed"),
        ("plans", ["python3", "scripts/plans.py"], "Synthetic cman E2E plan"),
        ("memory", ["python3", "scripts/memory.py"], "Synthetic memory item"),
        ("codex sessions", ["python3", "scripts/codex_sessions.py", "-n", "5"], "Investigate Codex cman updates"),
        ("codex grep", ["python3", "scripts/codex_sessions.py", "cman updates", "-n", "5"], "codex resume codex-smoke-id"),
        ("cross search", ["python3", "scripts/search_all.py", "cman", "-n", "10"], "Cross-agent memory matching"),
        ("codex only", ["python3", "scripts/search_all.py", "-n", "5", "--source", "codex", "--", "cman updates"], "codex resume codex-smoke-id"),
    ]

    for name, command, expected in checks:
        output = run_command(command, env)
        assert_contains(name, output, expected)
        print(f"ok {name}")


def run_missing_plans_regression(claude_dir: Path, codex_sessions_dir: Path):
    plans_dir = claude_dir / "plans"
    if plans_dir.exists():
        shutil.rmtree(plans_dir)

    env = os.environ.copy()
    env["CMAN_CLAUDE_DIR"] = str(claude_dir)
    env["CMAN_CODEX_SESSIONS_DIR"] = str(codex_sessions_dir)
    output = run_command(["python3", "scripts/plans.py"], env)
    assert_contains("missing plans script", output, "No plans found")
    print("ok missing plans regression")


def run_skill_smoke():
    for name in ("remember", "cm-status"):
        text = (ROOT / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
        for script in ("sessions", "codex_sessions", "plans", "memory"):
            assert_contains(f"{name} scripts", text, f"scripts/{script}.py")
        assert_contains(f"{name} built-in tools", text, "ccd_session_mgmt")
        assert_contains(f"{name} denial rule", text, "Missing is not denied")
    print("ok skill declarations")


def run_plugin_validation():
    if not shutil.which("claude"):
        print("skip plugin validation: claude command not found")
        return
    output = run_command(["claude", "plugin", "validate", str(ROOT)], os.environ.copy())
    assert_contains("plugin validate", output, "Validation passed")
    print("ok plugin validate")


def claude_logged_in() -> bool:
    if not shutil.which("claude"):
        return False
    result = subprocess.run(
        ["claude", "auth", "status"],
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if result.returncode != 0:
        return False
    try:
        status = json.loads(result.stdout)
    except json.JSONDecodeError:
        return False
    return bool(status.get("loggedIn"))


def run_claude_e2e(claude_dir: Path, codex_sessions_dir: Path):
    if not shutil.which("claude"):
        print("claude command not found", file=sys.stderr)
        raise SystemExit(1)

    if not claude_logged_in():
        print("skip claude e2e: claude is not logged in")
        return

    env = os.environ.copy()
    env["CMAN_CLAUDE_DIR"] = str(claude_dir)
    env["CMAN_CODEX_SESSIONS_DIR"] = str(codex_sessions_dir)
    output = run_command(
        [
            "claude",
            "--plugin-dir",
            str(ROOT),
            "--no-session-persistence",
            "--strict-mcp-config",
            "--setting-sources",
            "project",
            "--max-budget-usd",
            "0.50",
            "-p",
            "/cman:remember cman",
        ],
        env,
        cwd=claude_dir.parent,
    )
    assert_contains("claude e2e", output, "11111111-1111-4111-8111-111111111111")
    assert_contains("claude e2e", output, "codex-smoke-id")

    print("ok claude e2e")


def main():
    parser = argparse.ArgumentParser(description="Run cman smoke tests with fixture data")
    parser.add_argument(
        "--claude-e2e",
        action="store_true",
        help="Also invoke Claude Code with the local plugin; requires Claude login",
    )
    args = parser.parse_args()

    with tempfile.TemporaryDirectory(prefix="cman-smoke-") as tmp:
        claude_dir, codex_sessions_dir = write_fixture(Path(tmp))
        run_script_smoke(claude_dir, codex_sessions_dir)
        run_skill_smoke()
        run_missing_plans_regression(claude_dir, codex_sessions_dir)
        run_plugin_validation()

        if args.claude_e2e:
            run_claude_e2e(claude_dir, codex_sessions_dir)

    return 0


if __name__ == "__main__":
    sys.exit(main())
