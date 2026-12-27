#!/usr/bin/env python3

"""Cross-search Claude Code, Codex, and memory files."""

import argparse
import os
import sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

from grep import search_memory_files, search_session
from memory import find_claude_md_files, format_path
from codex_sessions import codex_session_dirs, iter_codex_session_files, search_codex_session
from sanitize import display_path as _safe_display_path, fold_home
from sanitize import shell_cd_command, resume_command, strip_unsafe_terminal
from scan import iter_jsonl_files, read_error
from path_guard import ensure_allowed_path
from cli_args import MAX_MATCHES, MAX_SEARCH, bounded_int


def _home() -> str:
    return os.environ.get("HOME", str(Path.home()))


def _display_path(value: str | Path | None) -> str:
    if not value:
        return "unknown"
    text = str(value)
    home = _home()
    return _safe_display_path(text, home)


def _claude_projects_dir() -> Path:
    claude_dir = Path(os.environ.get("CMAN_CLAUDE_DIR", Path.home() / ".claude"))
    return Path(os.environ.get("CMAN_CLAUDE_PROJECTS_DIR", claude_dir / "projects"))


def _search_claude(keyword: str, max_matches: int, path: Path | None):
    project_dir = path or _claude_projects_dir()

    results = []
    with ThreadPoolExecutor(max_workers=10) as executor:
        futures = {
            executor.submit(search_session, file_path, keyword, max_matches): file_path
            for file_path in iter_jsonl_files(project_dir)
            if not file_path.stem.startswith("agent-")
        }
        for future in as_completed(futures):
            try:
                result = future.result()
            except FileNotFoundError:  # Removed during the scan.
                continue
            if result:
                result["source"] = "claude"
                result["file"] = futures[future]
                results.append(result)
    return results


def _search_codex(keyword: str, max_matches: int, path: Path | None):
    results = []
    with ThreadPoolExecutor(max_workers=10) as executor:
        futures = {
            executor.submit(search_codex_session, file_path, keyword, max_matches): file_path
            for file_path in iter_codex_session_files(path)
        }
        for future in as_completed(futures):
            try:
                result = future.result()
            except FileNotFoundError:
                continue
            if result:
                results.append(result)
    return results


def _search_memory(keyword: str):
    results = []
    for result in search_memory_files(keyword, find_claude_md_files()):
        results.append({
            "source": "memory",
            "session_id": None,
            "cwd": None,
            "matches": [(result["scope"], result["snippet"])],
            "score": result["score"],
            "mtime": Path(result["path"]).stat().st_mtime,
            "path": result["path"],
        })
    return results


def _format_result(index: int, result: dict) -> list[str]:
    source = result["source"]
    lines: list[str] = []

    if source == "claude":
        cwd_display = _display_path(result.get("cwd"))
        lines.append(f"[{index}] Claude {cwd_display}")
        if result.get("cwd"):
            lines.append(f"    {shell_cd_command(result['cwd'], 'claude', '--resume', result['session_id'])}")
        else:
            lines.append(f"    {resume_command('claude', '--resume', result['session_id'])}")
    elif source == "codex":
        cwd_display = _display_path(result.get("cwd"))
        lines.append(f"[{index}] Codex {cwd_display}")
        if result.get("cwd"):
            lines.append(f"    {shell_cd_command(result['cwd'], 'codex', 'resume', result['session_id'])}")
        else:
            lines.append(f"    {resume_command('codex', 'resume', result['session_id'])}")
    else:
        display_path = _display_path(result["path"])
        lines.append(f"[{index}] Memory {display_path}")

    clean = strip_unsafe_terminal if source == "codex" else fold_home
    for role, snippet in result["matches"]:
        if source in {"claude", "codex"}:
            prefix = "❯" if role == "user" else " "
            lines.append(f"    {prefix} {clean(snippet)}")
        else:
            lines.append(f"    [{role}] {clean(snippet)}")

    return lines


def search_all(
    keyword: str,
    limit: int = 20,
    max_matches: int = 3,
    include_memory: bool = True,
    claude_path: str | None = None,
    codex_path: str | None = None,
    source: str = "all",
    offset: int = 0,
) -> str:
    if source not in {"all", "claude", "codex", "memory"}:
        raise ValueError(f"Unknown source: {source}")

    results = []
    if source in {"all", "claude"}:
        results.extend(_search_claude(keyword, max_matches, Path(claude_path) if claude_path else None))
    if source in {"all", "codex"}:
        results.extend(_search_codex(keyword, max_matches, Path(codex_path) if codex_path else None))
    if include_memory and source in {"all", "memory"}:
        results.extend(_search_memory(keyword))

    if offset < 0:
        raise ValueError("offset must be nonnegative")
    # Thread completion order must not affect ties across pages.
    results.sort(key=lambda x: (-x["score"], -x["mtime"], x["source"], x["session_id"] or "", str(x.get("file") or x["path"])))

    label = "Cross-agent memory" if source == "all" else f"{source.title()} memory"
    total = len(results)
    page = results[offset:offset + max(0, limit)]
    end = offset + len(page)
    sources = ("claude", "codex", "memory") if source == "all" else (source,)
    counts = " / ".join(
        f"{s.title()}: {sum(r['source'] == s for r in results)}"
        for s in sources if include_memory or s != "memory"
    )
    if not results:
        return f'No {source} results found matching "{keyword}"\n{counts}'
    span = f"{offset + 1}-{end}" if page else "0"
    lines = [f'=== {label} matching "{keyword}" ===', f"Showing {span} of {total} results", counts]
    if page and end < total:
        lines.append(f"Next offset: {end}")
    lines.append("")
    for index, result in enumerate(page, offset + 1):
        lines.extend(_format_result(index, result))
        lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Cross-search cman memory across coding agents")
    parser.add_argument("keyword", help="Keyword or multi-word query to search for")
    parser.add_argument("-n", "--limit", type=bounded_int(1, MAX_SEARCH), default=20, help="Max results to show")
    parser.add_argument("-m", "--max-matches", type=bounded_int(1, MAX_MATCHES), default=3, help="Max matches per result")
    parser.add_argument("--no-memory", action="store_true", help="Skip Claude memory files")
    parser.add_argument("--claude-path", help="Override Claude projects directory")
    parser.add_argument("--codex-path", help="Override Codex sessions directory")
    parser.add_argument(
        "--source",
        choices=("all", "claude", "codex", "memory"),
        default="all",
        help="Restrict search to one source. Default: all",
    )
    parser.add_argument("--offset", type=int, default=0, help="Skip this many ranked hits")
    args = parser.parse_args()
    if args.offset < 0:
        parser.error("--offset must be nonnegative")

    print(search_all(
        args.keyword,
        limit=args.limit,
        offset=args.offset,
        max_matches=args.max_matches,
        include_memory=not args.no_memory,
        claude_path=str(ensure_allowed_path(args.claude_path, [_claude_projects_dir()], "claude-path")) if args.claude_path else None,
        codex_path=str(ensure_allowed_path(args.codex_path, codex_session_dirs(), "codex-path")) if args.codex_path else None,
        source=args.source,
    ))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except OSError as error:
        sys.exit(read_error(error))
