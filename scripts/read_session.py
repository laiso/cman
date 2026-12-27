#!/usr/bin/env python3
"""Read one local transcript by filename, without searching other log bodies."""

import argparse
import json
import re
import sys
from pathlib import Path

from codex_sessions import _collect_searchable_text, _is_subagent_meta, codex_session_dirs
from sanitize import strip_unsafe_terminal
from scan import walk_files
from sessions import claude_projects_dir


def locate(source: str, session_id: str) -> Path:
    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_-]{0,199}", session_id):
        raise ValueError("Invalid session ID")
    if source == "claude" and session_id.startswith("agent-"):
        raise ValueError("Subagent logs are excluded")
    roots = [claude_projects_dir()] if source == "claude" else codex_session_dirs()
    names = {session_id}
    if source == "codex":
        names.add("rollout-" + session_id)
    matches = []
    for root in roots:
        for path in walk_files(root, ".jsonl"):
            stem = path.stem
            if source == "codex":
                stem = re.sub(r"^rollout-\d{4}-\d\d-\d\dT\d\d-\d\d-\d\d-", "", stem)
            if stem not in names or "subagents" in path.relative_to(root).parts:
                continue
            if path.is_symlink() or not path.is_file():
                raise ValueError("Unsafe session path")
            matches.append(path)
    if len(matches) != 1:
        raise ValueError("Ambiguous session ID" if matches else "No local file for this session ID")
    return matches[0]


def transcript(source: str, session_id: str) -> list[str]:
    messages = []
    damaged = 0
    checked = False
    with locate(source, session_id).open(encoding="utf-8", errors="replace") as stream:
        for line in stream:
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except (ValueError, RecursionError):  # For example, a line that is still being written.
                damaged += 1
                continue
            if not isinstance(row, dict):
                continue
            if source == "codex":
                # A forked log repeats its parent's metadata after its own.
                if row.get("type") == "session_meta" and not checked:
                    checked = True
                    meta = row.get("payload")
                    if not isinstance(meta, dict) or _is_subagent_meta(meta):
                        raise ValueError("Invalid session metadata or subagent")
                    if (meta.get("id") or meta.get("session_id") or session_id) != session_id:
                        raise ValueError("Session ID mismatch")
                role, text = _collect_searchable_text(row)
            else:
                if (row.get("sessionId") or session_id) != session_id:
                    raise ValueError("Session ID mismatch")
                role = row.get("type")
                msg = row.get("message")
                if role not in ("user", "assistant") or not isinstance(msg, dict):
                    continue
                text = msg.get("content")
                if isinstance(text, list):
                    text = "\n".join(p["text"] for p in text if isinstance(p, dict)
                                     and p.get("type") == "text" and isinstance(p.get("text"), str))
            if role and isinstance(text, str) and text.strip():
                messages.append(f"{role}: {strip_unsafe_terminal(text)}")
    if not messages:
        raise ValueError("No conversation text available")
    if damaged:
        messages.append(f"[Incomplete: {damaged} damaged log line(s) skipped]")
    # Half an emoji in a log cannot be printed.
    return [message.encode("utf-8", "replace").decode("utf-8") for message in messages]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, choices=("claude", "codex"))
    parser.add_argument("session_id")
    args = parser.parse_args()
    try:
        messages = transcript(args.source, args.session_id)
    except (OSError, ValueError) as error:
        print(f"Cannot read session: {strip_unsafe_terminal(str(error))}", file=sys.stderr)
        return 1
    print(f"=== CMAN session {args.source} {args.session_id} ===")
    print("\n".join(messages))
    return 0


if __name__ == "__main__":
    sys.exit(main())
