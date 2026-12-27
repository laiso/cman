#!/usr/bin/env python3

"""Shared command-line argument handling for the cman scripts."""

from __future__ import annotations

import os
from pathlib import Path

MAX_LIST = 200
MAX_SEARCH = 100
MAX_MATCHES = 20
MAX_PREVIEW_LINES = 50


def bounded_int(low: int, high: int):
    """Return an argparse type that clamps integers into [low, high]."""

    def parse(value: str) -> int:
        return max(low, min(high, int(value)))

    parse.__name__ = "integer"
    return parse


def is_in_project(cwd: str | None, project: str | Path) -> bool:
    """Return True when *cwd* is the project directory or inside it."""
    if not cwd:
        return False
    target = os.path.realpath(cwd)
    root = os.path.realpath(project)
    return target == root or target.startswith(root.rstrip(os.sep) + os.sep)
