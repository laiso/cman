#!/usr/bin/env python3

import argparse
import os
import re
import sys
from pathlib import Path
from scan import present, read_error, walk_files
from sanitize import strip_unsafe_terminal
from cli_args import MAX_PREVIEW_LINES, bounded_int


def claude_dir() -> Path:
    return Path(os.environ.get("CMAN_CLAUDE_DIR", Path.home() / ".claude"))


def claude_projects_dir() -> Path:
    return Path(os.environ.get("CMAN_CLAUDE_PROJECTS_DIR", claude_dir() / "projects"))


def find_claude_md_files(cwd: str | Path | None = None):
    """Find all CLAUDE.md files at different scopes"""
    files = []

    # Managed policy (organization-wide)
    managed_paths = [
        Path("/Library/Application Support/ClaudeCode/CLAUDE.md"),
        Path("/etc/claude-code/CLAUDE.md"),
        Path("C:/Program Files/ClaudeCode/CLAUDE.md"),
    ]
    for p in managed_paths:
        if p.exists():
            files.append(("managed", p))

    # User-level
    user_claude_md = claude_dir() / "CLAUDE.md"
    if present(user_claude_md):
        files.append(("user", user_claude_md))

    # User rules
    user_rules_dir = claude_dir() / "rules"
    if present(user_rules_dir):
        for f in walk_files(user_rules_dir, ".md"):
            files.append(("user-rules", f))

    # Project-level (current directory)
    cwd = Path(cwd) if cwd else Path.cwd()
    project_claude_md = cwd / "CLAUDE.md"
    if present(project_claude_md):
        files.append(("project", project_claude_md))

    project_claude_dir = cwd / ".claude" / "CLAUDE.md"
    if present(project_claude_dir):
        files.append(("project", project_claude_dir))

    # Project rules
    project_rules_dir = cwd / ".claude" / "rules"
    if present(project_rules_dir):
        for f in walk_files(project_rules_dir, ".md"):
            files.append(("project-rules", f))

    # Auto memory
    memory_dir = claude_projects_dir()
    if present(memory_dir):
        for proj_dir in sorted(
            filter(present, memory_dir.iterdir()), key=lambda x: x.stat().st_mtime, reverse=True
        ):
            memory_md = proj_dir / "memory" / "MEMORY.md"
            if present(memory_md):
                files.append(("auto-memory", memory_md))

            # Other memory files
            memory_files_dir = proj_dir / "memory"
            if present(memory_files_dir):
                for f in memory_files_dir.iterdir():
                    if f.suffix == ".md" and f.name != "MEMORY.md" and not f.is_dir():
                        files.append(("auto-memory", f))

    return files


def current_project_files(files, cwd: str | Path | None = None):
    """Keep only project-scoped files and the auto-memory of *cwd*."""
    # Claude Code names each project folder after its path, with every
    # character other than ASCII letters and digits replaced by "-".
    folder = re.sub(r"[^a-zA-Z0-9]", "-", str(Path(cwd) if cwd else Path.cwd()))
    return [
        (scope, f)
        for scope, f in files
        if scope in {"project", "project-rules"}
        or (scope == "auto-memory" and f.parent.parent.name == folder)
    ]


def get_file_preview(file_path: Path, lines: int = 5) -> str:
    """Get first N lines of file as preview"""
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            preview = []
            for i, line in enumerate(f):
                if i >= lines:
                    break
                preview.append(line.rstrip())
            return "\n".join(preview)
    except Exception:
        return "(unable to read)"


def format_path(path: Path) -> str:
    """Format path with ~ for home directory"""
    home = str(Path.home())
    return str(path).replace(home, "~", 1) if str(path).startswith(home) else str(path)


def main():
    parser = argparse.ArgumentParser(description="View and manage Claude memory files")
    parser.add_argument("-c", "--cat", action="store_true", help="Display file content")
    parser.add_argument(
        "-n", "--lines", type=bounded_int(0, MAX_PREVIEW_LINES), default=5, help="Number of lines to preview"
    )
    parser.add_argument("pattern", nargs="?", help="Filter files by pattern")
    parser.add_argument(
        "--current-project",
        action="store_true",
        help="Only show memory that belongs to the working directory",
    )
    args = parser.parse_args()

    files = find_claude_md_files()
    if args.current_project:
        files = current_project_files(files)

    if args.pattern:
        files = [
            (scope, f) for scope, f in files if args.pattern.lower() in str(f).lower()
        ]

    if not files:
        print("No memory files found")
        return 0

    scope_order = {
        "managed": 0,
        "user": 1,
        "user-rules": 2,
        "project": 3,
        "project-rules": 4,
        "auto-memory": 5,
    }
    files.sort(key=lambda x: (scope_order.get(x[0], 99), str(x[1])))

    if args.cat:
        if len(files) == 1:
            file_path = files[0][1]
            with open(file_path, "r", encoding="utf-8") as f:
                print(strip_unsafe_terminal(f.read()))
        else:
            print("Multiple files found. Specify a pattern to select one:")
            for scope, f in files:
                print(f"  {format_path(f)}")
            return 1
        return 0

    print("=== Claude Memory Files ===")
    print()

    current_scope = None
    for scope, file_path in files:
        if scope != current_scope:
            print(f"## {scope}")
            current_scope = scope

        preview = get_file_preview(file_path, args.lines)
        print(f"\n### {format_path(file_path)}")
        for line in preview.split("\n"):
            print(f"  {strip_unsafe_terminal(line)}")

    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except OSError as error:
        sys.exit(read_error(error))
