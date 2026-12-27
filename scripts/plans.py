#!/usr/bin/env python3

import argparse
import json
import os
import shlex
from sanitize import shell_cd_command, resume_command, strip_unsafe_terminal
from scan import iter_jsonl_files, present, read_error
from path_guard import ensure_allowed_path
from cli_args import is_in_project
import sys
from pathlib import Path


def claude_dir() -> Path:
    return Path(os.environ.get("CMAN_CLAUDE_DIR", Path.home() / ".claude"))


PROJECTS_DIR = Path(os.environ.get("CMAN_CLAUDE_PROJECTS_DIR", claude_dir() / "projects"))


def process_file(file_path, plans_dir):
    session_id = Path(file_path).stem
    slug = None
    cwd = None

    try:
        with open(file_path, "r", encoding="utf-8") as f:
            for line in f:
                try:
                    data = json.loads(line)
                    if not slug and "slug" in data:
                        slug = data["slug"]
                    if not cwd and "cwd" in data:
                        cwd = data["cwd"]
                    if slug and cwd:
                        break
                except json.JSONDecodeError:
                    continue
    except FileNotFoundError:  # Removed during the scan.
        return None
    except OSError:
        raise
    except Exception as e:
        print(f"Warning: Failed to read {file_path}: {e}", file=sys.stderr)
        return None

    if not slug:
        return None

    plan_file = plans_dir / f"{slug}.md"
    if not present(plan_file):
        return None

    plan_file_path = str(plan_file)

    try:
        with open(plan_file, "r", encoding="utf-8") as f:
            title = strip_unsafe_terminal(f.readline().strip().lstrip("#").strip())
    except OSError:
        raise
    except Exception as e:
        print(f"Warning: Failed to read {plan_file}: {e}", file=sys.stderr)
        return None

    mtime = file_path.stat().st_mtime

    return (slug, title, session_id, cwd, mtime, plan_file_path)


def main():
    default_plans_dir = Path(os.environ.get("CMAN_CLAUDE_PLANS_DIR", claude_dir() / "plans"))
    parser = argparse.ArgumentParser(description="List Claude Code plans with linked sessions")
    parser.add_argument("plans_dir", nargs="?", help="Plans directory path")
    parser.add_argument(
        "--current-project",
        action="store_true",
        help="Only show plans linked to sessions in the working directory or below it",
    )
    args = parser.parse_args()
    if args.plans_dir:
        plans_dir = ensure_allowed_path(args.plans_dir, [default_plans_dir], "plans_dir")
    else:
        plans_dir = default_plans_dir

    print("=== Claude Code Plans ===")
    print()

    if not present(PROJECTS_DIR) or not present(plans_dir):
        print("No plans found")
        return 0

    # Sub-agent logs repeat the parent's plan and cannot be resumed.
    jsonl_files = [f for f in iter_jsonl_files(PROJECTS_DIR) if not f.stem.startswith("agent-")]

    results = []
    for f in jsonl_files:
        r = process_file(f, plans_dir)
        if r and (not args.current_project or is_in_project(r[3], Path.cwd())):
            results.append(r)

    grouped = {}
    for slug, title, session_id, cwd, mtime, plan_file_path in results:
        if slug not in grouped:
            grouped[slug] = (title, plan_file_path, [])
        grouped[slug][2].append((session_id, cwd, mtime))

    sorted_results = sorted(grouped.items(), key=lambda x: x[0])
    for slug, (title, plan_file_path, sessions) in sorted_results:
        sessions.sort(key=lambda x: x[2], reverse=True)

    if not sorted_results:
        print("No plans found")
        return 0

    for i, (slug, (title, plan_file_path, sessions)) in enumerate(sorted_results, 1):
        print(f"[{i}] {title}")
        print(f"    open {shlex.quote(strip_unsafe_terminal(plan_file_path))}")
        for session_id, cwd, _ in sessions:
            if cwd:
                print(f"    {shell_cd_command(cwd, 'claude', '--resume', session_id)}")
            else:
                print(f"    {resume_command('claude', '--resume', session_id)}")
        print()

    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except OSError as error:
        sys.exit(read_error(error))
