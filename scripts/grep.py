#!/usr/bin/env python3

import argparse
import json
import os
import sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
from sanitize import display_path, shell_cd_command, resume_command, strip_unsafe_terminal
from scan import iter_jsonl_files, present, read_error
from path_guard import ensure_allowed_path
from cli_args import MAX_MATCHES, MAX_SEARCH, bounded_int
from self_output import is_cman_call, is_cman_output, without_cman_calls

def claude_dir() -> Path:
    return Path(os.environ.get("CMAN_CLAUDE_DIR", Path.home() / ".claude"))


PROJECTS_DIR = Path(os.environ.get("CMAN_CLAUDE_PROJECTS_DIR", claude_dir() / "projects"))

# Relevance weights by message role
_ROLE_WEIGHT = {"user": 3, "summary": 3, "assistant": 1, "system": 1}


def _tokenize_query(keyword):
    """Split query into lower-cased tokens for order-independent AND matching."""
    return [t.lower() for t in keyword.split() if t]


def _token_forms(token):
    """Return conservative English inflection variants for a query token."""
    forms = [token]
    if len(token) > 4 and token.endswith("s") and not token.endswith(("ss", "us", "is")):
        forms.append(token[:-1])
    return forms


def _all_tokens_match(tokens, text_lower):
    """Return True when every token appears somewhere in *text_lower*."""
    return all(any(form in text_lower for form in _token_forms(token)) for token in tokens)


def _collect_searchable_text(data):
    """
    Build a single searchable string and display role for one JSONL line.
    Includes summary (session title), system messages, user/assistant text,
    tool_use inputs (e.g. Bash commands), and user toolUseResult stdout/stderr.
    cman's own calls and output are skipped so searches do not match themselves.
    """
    t = data.get("type")
    if t == "summary":
        s = data.get("summary", "")
        if isinstance(s, str) and s.strip():
            return "summary", s
        return None, ""
    if t == "system":
        c = data.get("content", "")
        if isinstance(c, str) and c.strip():
            return "system", c
        return None, ""
    if t not in ("user", "assistant"):
        return None, ""

    parts = []
    msg = data.get("message", {})
    content = msg.get("content", "")

    if isinstance(content, list):
        for part in content:
            if not isinstance(part, dict):
                continue
            pt = part.get("type")
            if pt == "text":
                parts.append(part.get("text", ""))
            elif pt == "tool_use" and t == "assistant":
                name = part.get("name", "")
                inp = part.get("input", {})
                if is_cman_call(name, inp):
                    continue
                inp = without_cman_calls(inp)
                if isinstance(inp, dict):
                    parts.append(f"{name} {json.dumps(inp, ensure_ascii=False)}")
                else:
                    parts.append(f"{name} {inp}")
    elif isinstance(content, str):
        parts.append(content)

    if t == "user":
        tur = data.get("toolUseResult")
        if isinstance(tur, dict):
            for key in ("stdout", "stderr"):
                v = tur.get(key)
                if isinstance(v, str) and v and not is_cman_output(v):
                    parts.append(v)

    full = "\n".join(p for p in parts if p)
    if not full.strip():
        return None, ""
    return t, full


def _extract_snippet(content, tokens, max_len=200, context=80):
    """Return a short snippet centred on the first matching token.

    When no token is found in the text (e.g. match was across content blocks),
    falls back to the first *max_len* characters.
    """
    snippet = content.strip().replace("\n", " ")
    if len(snippet) <= max_len:
        return snippet
    snippet_lower = snippet.lower()
    best_idx = len(snippet_lower)
    best_token_len = 0
    for token in tokens:
        for form in _token_forms(token):
            idx = snippet_lower.find(form)
            if idx != -1 and (idx < best_idx or (idx == best_idx and len(form) > best_token_len)):
                best_idx = idx
                best_token_len = len(form)
    # Fallback: no token found — show the beginning of the text
    if best_idx >= len(snippet_lower):
        best_idx = 0
        best_token_len = 0
    # Centre a window of at most max_len around the best token
    half = max_len // 2
    centre = best_idx + best_token_len // 2
    start = max(0, centre - half)
    end = min(len(snippet), start + max_len)
    start = max(0, end - max_len)  # re-adjust if clamped at the end
    return ("..." if start > 0 else "") + snippet[start:end] + ("..." if end < len(snippet) else "")


def search_session(file_path, keyword, max_matches):
    tokens = _tokenize_query(keyword)
    if not tokens:
        return None
    session_id = file_path.stem
    cwd = None
    matches = []
    score = 0.0

    try:
        with open(file_path, "r", encoding="utf-8") as f:
            for line in f:
                try:
                    data = json.loads(line)

                    if not cwd and "cwd" in data:
                        cwd = data["cwd"]

                    role, text = _collect_searchable_text(data)
                    if not role or not text.strip():
                        continue

                    if not _all_tokens_match(tokens, text.lower()):
                        continue

                    weight = _ROLE_WEIGHT.get(role, 1)
                    score += weight
                    if len(matches) < max_matches:
                        snippet = _extract_snippet(text, tokens)
                        matches.append((role, snippet))

                except (json.JSONDecodeError, KeyError):
                    continue
    except OSError:
        raise
    except Exception:
        return None

    if not matches:
        return None

    return {
        "session_id": session_id,
        "cwd": cwd,
        "matches": matches,
        "score": score,
        "mtime": file_path.stat().st_mtime,
    }


def search_memory_files(keyword, memory_files=None):
    """Search memory (.md) file bodies for *keyword* tokens.

    Returns a list of dicts with keys ``scope``, ``path``, ``snippet``, and ``score``.
    """
    if memory_files is None:
        return []
    tokens = _tokenize_query(keyword)
    if not tokens:
        return []
    results = []
    for scope, file_path in memory_files:
        try:
            text = file_path.read_text(encoding="utf-8")
        except FileNotFoundError:
            continue
        except OSError:
            raise
        except Exception:
            continue
        if not _all_tokens_match(tokens, text.lower()):
            continue
        snippet = _extract_snippet(text, tokens, max_len=200, context=80)
        results.append({
            "scope": scope,
            "path": str(file_path),
            "snippet": snippet,
            "score": 1.0,
        })
    return results


def main():
    parser = argparse.ArgumentParser(description="Search Claude session contents by keyword")
    parser.add_argument("keyword", help="Keyword (or multi-word query) to search for")
    parser.add_argument("-n", "--limit", type=bounded_int(1, MAX_SEARCH), default=20, help="Max sessions to show (default: 20)")
    parser.add_argument("-m", "--max-matches", type=bounded_int(1, MAX_MATCHES), default=3, help="Max matches per session (default: 3)")
    parser.add_argument("--offset", type=int, default=0, help="Skip first N results for pagination (default: 0)")
    parser.add_argument("--path", type=str, help="Projects directory path")
    parser.add_argument("--exclude-subagents", action="store_true", help="Exclude agent-* session files")
    args = parser.parse_args()

    project_dir = ensure_allowed_path(args.path, [PROJECTS_DIR], "path") if args.path else PROJECTS_DIR

    if not present(project_dir):
        if args.path:
            print(f"Error: {project_dir} not found", file=sys.stderr)
            return 1
        print(f'No sessions found matching "{args.keyword}"')
        return 0

    jsonl_files = list(iter_jsonl_files(project_dir))
    # Sub-agent logs are implementation noise and are never user-facing memory.
    jsonl_files = [f for f in jsonl_files if not f.stem.startswith("agent-")]

    results = []
    with ThreadPoolExecutor(max_workers=10) as executor:
        futures = {
            executor.submit(search_session, f, args.keyword, args.max_matches): f
            for f in jsonl_files
        }
        for future in as_completed(futures):
            try:
                result = future.result()
            except FileNotFoundError:  # Removed during the scan.
                continue
            if result:
                results.append(result)

    # Primary sort by relevance score (desc), secondary by mtime (desc)
    results.sort(key=lambda x: (x["score"], x["mtime"]), reverse=True)
    offset = max(0, args.offset)
    results = results[offset : offset + args.limit]

    if not results:
        print(f'No sessions found matching "{args.keyword}"')
        return 0

    print(f'=== Sessions matching "{args.keyword}" ===')
    print()

    home = str(Path.home())
    for i, r in enumerate(results, 1):
        cwd_display = display_path(r["cwd"]) if r["cwd"] else "unknown"
        print(f"[{i}] {cwd_display}")
        if r["cwd"]:
            print(f"    {shell_cd_command(r['cwd'], 'claude', '--resume', r['session_id'])}")
        else:
            print(f"    {resume_command('claude', '--resume', r['session_id'])}")
        for role, snippet in r["matches"]:
            if role == "user":
                prefix = "❯"
            elif role == "summary":
                prefix = "·"
            elif role == "system":
                prefix = "%"
            else:
                prefix = " "
            print(f"    {prefix} {strip_unsafe_terminal(snippet)}")
        print()

    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except OSError as error:
        sys.exit(read_error(error))
