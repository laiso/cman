---
name: verify-search-completeness
description: Check that one odd line in a Claude Code or Codex session log never hides that session from cman keyword search. Use when a change touches search_session, search_codex_session, _collect_searchable_text, _read_session_meta, self_output.py, scan.py, or the output of search_all.py, or when a search says "No results found" for work that is in the logs.
---

# Verify search completeness

**Property.** Adding one odd line to a session log does not change what `search_all.py` prints for that session, and odd text in a matching message does not stop the results from printing.

**Harm if it breaks.** cman tells the user that past work does not exist, with exit code 0 and no warning, although the log contains it.

An odd line is one that is cut short, has bytes that are not UTF-8, or has valid JSON in an unexpected shape. The readers already promise to skip such lines: each has a `continue` for a line that does not parse.

The property does **not** hold for all tested inputs. See **Known findings**. The check guards what works today and shows when a finding is fixed.

## Does my change need this?

The initial sync commit is the commit that added this skill. From the repository root:

```bash
sync=$(git log -1 --diff-filter=A --format=%H -- .agent/skills/verify-search-completeness/SKILL.md)
git diff "${sync:?Missing skill history}" -- scripts/grep.py scripts/codex_sessions.py scripts/self_output.py scripts/scan.py scripts/search_all.py scripts/sanitize.py
```

If the diff touches a function below, run the check. If it is empty, the check still describes the code.

| File | Covered functions |
| --- | --- |
| `scripts/grep.py` | `search_session`, `_collect_searchable_text`, `_tokenize_query`, `_all_tokens_match`, `_extract_snippet` (short text only) |
| `scripts/codex_sessions.py` | `search_codex_session`, `_read_session_meta`, `_is_subagent_meta`, `_session_identity`, `_collect_searchable_text`, `_content_to_text` |
| `scripts/self_output.py` | `is_cman_call`, `is_cman_output` (they must accept any value) |
| `scripts/search_all.py` | `search_all`, `_search_claude`, `_search_pi`, `_search_codex`, `_format_result`, and printing in `main` |
| `scripts/scan.py`, `scripts/sanitize.py` | Only as used by the functions above |

## Run

Needs Python 3.10 or later and nothing else. Run from the repository root:

```bash
.agent/skills/verify-search-completeness/scripts/check-search-completeness
```

It takes about 6 seconds. It runs the real code in `scripts/` on synthetic logs in a temporary directory and never reads real history. The cases are the same on every run. The two-agent baseline was checked with Python 3.14.10.

| Last line | Exit | Meaning |
| --- | --- | --- |
| `RESULT: UNCHANGED` | 0 | Your change broke nothing in scope. The known findings are still there; this is not a full pass. |
| `RESULT: BROKEN` | 1 | Lines marked `NEW` fail and did not before. |
| `RESULT: IMPROVED` | 2 | Some known findings are fixed and nothing new fails. |
| `RESULT: PASS` | 0 | Every case holds and no finding is recorded. |

`ERROR:` means the check could not test anything, for example because a clean log was not found. That is neither a pass nor a finding.

Each finding is `reader | kind of odd line | what the user sees`. The `e.g.` line describes one failing case: the odd line, and where it was placed in the three-line log in `CLEAN`. Add `--all-examples` to describe every failing case.

`FEWER` means that a finding has fewer failing cases than recorded. Compare `--all-examples` before and after your change, because the check cannot tell whether one of the remaining cases is new.

After you change the check, or a covered function, also run:

```bash
.agent/skills/verify-search-completeness/scripts/check-search-completeness --self-test
```

It breaks copies of `scripts/` in five ways and must report that all are caught. It runs the copies in parallel and takes about 25 seconds. `STALE` means that the code in `BREAKS` was rewritten; write the same break for the new code.

## Read a NEW finding

1. Save one failing log per finding, and print the search command for each:

   ```bash
   .agent/skills/verify-search-completeness/scripts/check-search-completeness --save-examples "$(mktemp -d)/examples"
   ```

2. Copy the command printed under the `NEW` finding and run it from the repository root. It searches only the saved log. Compare the output with `expected.txt`, next to the `logs` directory in the command.
3. **The session is missing, or the command fails:** it is a real bug in `scripts/`. Usual causes are a value used before its type is checked, or an exception that reaches the outer `except Exception: return None`, which drops the whole session.
4. **The output is right, but differs from the clean log on purpose,** for example because a new record type now sets the project: the check is out of date. The rule for lines that may set the session's ID or project is `takes_identity`. Change it only to match a reader's code, and name that code in a comment.

Never make a new failure go away with `--write-known`. Use that option only to record a fix, or a finding that the user has seen and accepted.

## Known findings

`known-findings.json` lists each finding and its number of failing cases: 22 findings, 3186 of 11176 cases. They come from these causes:

No real log was examined, so "plausible" means that the cause can happen, not that it was seen.

| Cause | Readers | How likely |
| --- | --- | --- |
| A line cut inside a multi-byte character, or any byte that is not UTF-8. The file is opened as strict UTF-8, so the whole session is dropped. | All | Plausible: a write interrupted in Japanese text or an emoji |
| Half an emoji (`"\ud83d"`) in a snippet that would be printed: a result within `-n`, one of its first `-m` matches, near the keyword. `print` raises `UnicodeEncodeError`, and the user gets no results from **any** session or agent. | All | Plausible for logs written by JavaScript, whose `JSON.stringify` writes this when text was cut inside an emoji. Not confirmed for either agent |
| A line that is valid JSON but not an object, such as `null` | All | Low: no agent is known to write it |
| `message` that is not an object, or `text` that is not a string | Claude | Low |
| `role`, or a content part's `type`, that is a list or an object | Codex | Low |
| `cwd` that is not a string, before the real one. The session is found, but its resume command goes to a wrong directory. | Claude | Low |
| A number of more than 4300 digits, or extremely deep nesting | All | Very low |

When you fix one, the result is `IMPROVED`. Then run the check with `--write-known`, confirm that the diff of `known-findings.json` only removes entries or lowers `cases`, and update this table.

## Scope

Checked for both readers, with the odd line at every position in a three-line log, and at the end also without a final newline:

- every record in `RECORDS` with any one value replaced by each of 10 JSON values, or removed;
- every record in `RECORDS` cut after every byte;
- every byte except newline, alone and inside a text;
- one number that is too long and one nesting that is too deep.

Eight unusual texts in a matching message are checked through the command line, next to a second, clean session.

Assumptions and gaps:

- Generated input on the real code, not a proof. Two odd lines together, or two odd values in one line, are not checked.
- Output is checked as UTF-8 only. A console with another encoding is not checked.
- For `self_output.py`, only that it accepts any value is checked, not that it hides the right calls.
- `RECORDS` holds the record shapes that the readers handle. If a reader starts to use a new key or record type, add it to `RECORDS`, or the check will not see it.
- Lines that set the session's ID or project are skipped: for Codex, a `session_meta` row before the real one; for Claude, a line with a `cwd` before the first one.
- Not covered: the session lists (`sessions.py` and `codex_sessions.py` without a keyword), the separate search command in `grep.py`, plans, memory files, ranking and `--limit`, sub-agent exclusion, files that change during a read, unreadable files, and whether the agent uses the scripts correctly.

## Keep it in step

When a covered function changes on purpose:

1. Compare `CLEAN`, `RECORDS`, and `takes_identity` in the script with the new code, and update them from the code, not from the result.
2. Run the check and the self-test. Add a break to `BREAKS` for any new guard.
3. Update the table of covered functions, the known findings, and the numbers in this file.
4. After confirming that the check describes the committed code, set `sync` above to the verified commit ID. A passing check alone is insufficient.
