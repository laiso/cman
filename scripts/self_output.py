#!/usr/bin/env python3

"""Recognize cman's own tool calls and output inside session logs.

The skills run these scripts through the agent's shell tool, so each search is
recorded in the searching session's log. Indexing that record would return the
search itself as a hit and attribute other agents' text to the wrong session.
"""

from __future__ import annotations

import re

_SCRIPTS = r"(?:search_all|read_session|sessions|codex_sessions|grep|plans|memory)"
_DIR = r"(?:|.*[/\\])scripts[/\\]"
_COMMAND_RE = re.compile(
    r"\s*(?:\w+=(?:\"[^\"]*\"|'[^']*'|[^\s\"']*)\s+)*"  # Environment variables
    r"(?:\"[^\"]*python[\d.]*(?:\.exe)?\"|'[^']*python[\d.]*(?:\.exe)?'|[^\s\"']*python[\d.]*(?:\.exe)?"
    r"|\"\$\{?CMAN_PYTHON\}?\"|\$\{?CMAN_PYTHON\}?)\s+"
    r"(?:\"(?P<double>[^\"]*)\"|'(?P<single>[^']*)'|(?P<bare>(?:\\\s|[^\s\"'])+))(?=[\s|<>]|$)(?P<arguments>.*)",
    re.DOTALL,
)
_PATH_RE = re.compile(_DIR + r"(?P<script>" + _SCRIPTS + r")\.py", re.DOTALL)
_ABSOLUTE_RE = re.compile(r"[/\\~$]|[A-Za-z]:")
_OPTION_RE = re.compile(r"(?:^|\s)(?:--(?:source|since|limit|max-matches|offset|no-memory|current-project)\b|-[nm]\b|--(?=\s))")
_READ_RE = re.compile(r"\s--source[\s=]+(?:claude|codex)\b")
_SETUP_RE = re.compile(r"\s*(?:cd\s.*|true|#.*)?\s*", re.DOTALL)
_OUTPUT_RE = re.compile(
    r"^\s*(?:"
    r"=== (?:"
    r"(?:Cross-agent|Claude|Codex|Memory) memory matching \""
    r"|(?:Codex )?Sessions matching \""
    r"|(?:Claude|Codex) Sessions ==="
    r"|CMAN session "
    r"|Claude Code Plans ==="
    r"|Claude Memory Files ==="
    r")"
    r"|No (?:(?:all|claude|codex|memory) results|(?:Codex )?sessions) found matching \""
    r")"
)
# cman 1.x exposed MCP tools under these names.
_LEGACY_TOOL_RE = re.compile(r"^mcp__(?:plugin_cman_)?cman__")


def _split(command: str) -> list[str]:
    """Split a shell command at ;, &&, ||, & and newlines outside quotes. A pipeline stays together."""
    parts, start, position, quote = [], 0, 0, ""
    newline = "" if "<<" in command else "\n"  # The lines of a here-document are data.
    while position < len(command):
        char = command[position]
        if char == "\\" and quote != "'":
            position += 2
            continue
        if quote:
            quote = "" if char == quote else quote
        elif char in "\"'":
            quote = char
        elif char == "#" and (position == 0 or command[position - 1] in " \t\n;&|"):
            end = command.find("\n", position)
            position = len(command) if end < 0 else end
            continue
        elif char == ";" or char == newline or command[position:position + 2] in ("&&", "||") or (
            char == "&" and command[position - 1:position] not in ("<", ">") and command[position + 1:position + 2] != ">"
        ):
            parts.append(command[start:position])
            position += 2 if command[position:position + 2] in ("&&", "||") else 1
            start = position
            continue
        position += 1
    return [*parts, command[start:]]


def _runs_cman(part: str) -> bool:
    call = _COMMAND_RE.match(part)
    if not call:
        return False
    file = call["double"] or call["single"] or call["bare"] or ""
    path = _PATH_RE.fullmatch(file)
    if not path:
        return False
    if path["script"] == "read_session":  # --source is required.
        return bool(_READ_RE.search(call["arguments"]))
    # The skills use absolute paths. A relative path may be another project's script,
    # so it counts only with an option that cman's scripts have.
    return bool(_ABSOLUTE_RE.match(file) or _OPTION_RE.search(call["arguments"]))


def _other_work(command: str) -> str:
    """Return *command* without its cman runs, or "" if only setup such as cd is left."""
    if "scripts" not in command:
        return command
    parts = _split(command)
    others = [part for part in parts if not _runs_cman(part)]
    if len(others) == len(parts):
        return command
    return "" if all(_SETUP_RE.fullmatch(part) for part in others) else "\n".join(others)


def is_cman_call(name: object, arguments: object) -> bool:
    """Return True for a tool call that only runs cman scripts, or a 1.x cman tool."""
    if isinstance(name, str) and _LEGACY_TOOL_RE.match(name):
        return True
    command = arguments.get("command") if isinstance(arguments, dict) else None
    return isinstance(command, str) and bool(command) and not _other_work(command)


def without_cman_calls(arguments: object) -> object:
    """Keep the other work of a command that also runs a cman script."""
    command = arguments.get("command") if isinstance(arguments, dict) else None
    return {**arguments, "command": _other_work(command)} if isinstance(command, str) else arguments


def is_cman_output(text: object) -> bool:
    """Return True for tool output printed by a cman script."""
    return isinstance(text, str) and bool(_OUTPUT_RE.match(text))
