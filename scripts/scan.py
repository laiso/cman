#!/usr/bin/env python3

"""Bounded recursive file iteration."""

from __future__ import annotations

import os
from pathlib import Path

from sanitize import display_path


def max_scan_files() -> int:
    try:
        return max(1, int(os.environ.get("CMAN_MAX_SCAN_FILES", "20000")))
    except ValueError:
        return 20000


def iter_jsonl_files(root: Path):
    limit = max_scan_files()
    for index, path in enumerate(walk_files(root, ".jsonl")):
        if index >= limit:
            break
        yield path


def present(path: Path) -> bool:
    """An optional root may be absent. Never treat denied access as absence."""
    try:
        path.stat()
    except (FileNotFoundError, NotADirectoryError):
        return False
    return True


def _raise(error: OSError):
    raise error


def walk_files(root: Path, suffix: str):
    if not present(root):
        return
    for directory, _, names in os.walk(root, onerror=_raise):
        for name in names:
            path = Path(directory) / name
            # A dangling link is an absent log, not an unreadable one.
            if name.endswith(suffix) and present(path):
                yield path


def read_error(error: OSError) -> str:
    """Name what could not be read, so that the agent can tell which source is incomplete."""
    where = f": {display_path(error.filename)}" if error.filename else ""
    return f"Cannot read history: {error.strerror}{where}"
