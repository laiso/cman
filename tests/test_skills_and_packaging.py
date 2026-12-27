"""Checks for the skills, their adapters, and the plugin manifests."""

import json
import re
from pathlib import Path

import pytest
import yaml


ROOT = Path(__file__).resolve().parents[1]
SKILLS = ("remember", "cm-status")
ROOT_VAR = "${CLAUDE_PLUGIN_ROOT}"


def _split(name: str) -> tuple[dict, str]:
    text = (ROOT / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
    _, frontmatter, body = text.split("---\n", 2)
    return yaml.safe_load(frontmatter), body


@pytest.mark.parametrize("name", SKILLS)
def test_frontmatter_is_valid(name):
    meta, _ = _split(name)
    assert meta["name"] == name
    assert 0 < len(meta["description"]) <= 1024
    assert isinstance(meta["allowed-tools"], list)


@pytest.mark.parametrize("name", SKILLS)
def test_permissions_are_limited_to_bundled_scripts_and_read_only_tools(name):
    meta, _ = _split(name)
    for rule in meta["allowed-tools"]:
        if rule.startswith("Bash("):
            match = re.fullmatch(r'Bash\(python3 "\$\{CLAUDE_PLUGIN_ROOT\}/scripts/(\w+\.py)" \*\)', rule)
            assert match, rule
            assert (ROOT / "scripts" / match[1]).is_file()
        else:
            assert rule in {
                "mcp__ccd_session_mgmt__search_session_transcripts",
                "mcp__ccd_session_mgmt__list_sessions",
                "mcp__ccd_session_mgmt__list_events",
            }


@pytest.mark.parametrize("name", SKILLS)
def test_documented_commands_match_their_host(name):
    meta, body = _split(name)
    prefixes = [r[len("Bash("):-len(" *)")] for r in meta["allowed-tools"] if r.startswith("Bash(")]
    commands = [line for line in body.splitlines() if line.startswith("python3 ")]
    assert commands
    for command in commands:
        assert any(command == p or command.startswith(p + " ") for p in prefixes), command


@pytest.mark.parametrize("name", SKILLS)
def test_skill_separates_missing_tools_from_denied_access(name):
    _, body = _split(name)
    assert "Missing is not denied" in body
    assert "stop for that source" in body
    assert "ccd_session_mgmt" in body


def test_remember_routes_and_adapters():
    _, body = _split("remember")
    assert "never use `--source all`" in body
    assert "never the full history" in body or "not the full history" in body
    for adapter in ("claude-code", "codex"):
        assert f"references/{adapter}.md" in body
        text = (ROOT / "skills" / "remember" / "references" / f"{adapter}.md").read_text(encoding="utf-8")
        assert not text.startswith("---")


def test_status_never_leaves_the_current_project_by_default():
    meta, body = _split("cm-status")
    commands = [line for line in body.splitlines() if line.startswith("python3 ")]
    assert len(commands) == 4
    assert all(command.endswith("--current-project") for command in commands)
    assert not any("search_all" in rule or "search_session" in rule for rule in meta["allowed-tools"])
    assert "Do not run `search_all.py`" in body
    assert "do not switch to the `remember` skill" in body
    assert "leave it out" in body


def test_codex_desktop_tools_are_documented_with_their_limits():
    adapter = (ROOT / "skills" / "remember" / "references" / "codex.md").read_text(encoding="utf-8")
    for text in (adapter, _split("remember")[1]):
        assert "mcp__codex_app__list_threads" in text
        assert "mcp__codex_app__read_thread" in text
        assert "threadId" in text
        assert "not search the full text" in text
    status = _split("cm-status")[1]
    assert "mcp__codex_app__list_threads" in status
    assert "use it only with `all`" in status


def test_manifests_agree_and_ship_no_mcp_server():
    claude = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text())
    market = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text())
    codex = json.loads((ROOT / ".codex-plugin" / "plugin.json").read_text())

    versions = {claude["version"], market["metadata"]["version"], codex["version"]}
    assert versions == {"2.0.0"}
    assert "mcpServers" not in claude and "mcpServers" not in codex
    assert (ROOT / codex["skills"]).is_dir()
    for removed in (
        "server.py", ".mcp.json", ".codex-plugin/mcp.json", "scripts/stdio_mcp.py",
        "pi", "scripts/pi_sessions.py", "skills/remember/references/pi.md",
    ):
        assert not (ROOT / removed).exists()
