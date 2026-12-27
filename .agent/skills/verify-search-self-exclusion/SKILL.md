---
name: verify-search-self-exclusion
description: Check that cman search skips its own recorded runs and nothing else. Use when a change touches self_output.py, is_cman_call, is_cman_output, _collect_searchable_text in grep.py or codex_sessions.py, the first line that any script in scripts/ prints, or the commands in skills/*/SKILL.md, or when a search returns the session that only searched, or misses a session that ran another project's script.
---

# Verify search self-exclusion

**Property.** When an agent runs a cman script, `search_all.py` never returns that recorded command or its output, and it still finds every other recorded command, output, and message.

**Harm if it breaks.** One way, cman credits another session's work to the session that only searched for it, and the user resumes the wrong session. The other way, cman says that real work does not exist.

This is new in version 2. Version 1.x ran as MCP tools and had no such filter. Version 2 runs the scripts through the agent's shell, so every search is written to the log that the next search reads. `scripts/self_output.py` recognizes those records by the text of the command and by the first line of the output.

The property does **not** hold for all tested inputs. See **Known findings**. The check guards what works today and shows when a finding is fixed.

## Does my change need this?

The initial sync commit is the commit that added this skill. From the repository root:

```bash
sync=$(git log -1 --diff-filter=A --format=%H -- .agent/skills/verify-search-self-exclusion/SKILL.md)
git diff "${sync:?Missing skill history}" -- scripts skills
```

If the diff touches something below, run the check. If it is empty, the check still describes the code.

| File | Covered |
| --- | --- |
| `scripts/self_output.py` | All of it |
| `scripts/grep.py` | `_collect_searchable_text`: the `is_cman_call` and `is_cman_output` skips |
| `scripts/codex_sessions.py` | `_collect_searchable_text`: reads messages only, so it never sees a tool call or its output |
| Every script that a skill runs, and `grep.py` | The text it prints first, including "nothing found" lines and warnings |
| `skills/remember/SKILL.md`, `skills/cm-status/SKILL.md` | The `python3 ...` command lines, which the check reads, and the sentence about `$CMAN_PYTHON` |

## Run

Needs Python 3.10 or later and nothing else. Run from the repository root:

```bash
.agent/skills/verify-search-self-exclusion/scripts/check-self-exclusion
```

It takes about 5 seconds. It runs the real code in `scripts/` on synthetic logs in a temporary directory and never searches real history. The cases are the same on every run. The two-agent baseline was checked with Python 3.14.10.

| Last line | Exit | Meaning |
| --- | --- | --- |
| `RESULT: UNCHANGED` | 0 | Your change broke nothing in scope. The known findings are still there; this is not a full pass. |
| `RESULT: BROKEN` | 1 | Lines marked `NEW` fail and did not before. |
| `RESULT: IMPROVED` | 2 | Some known findings are fixed and nothing new fails. |
| `RESULT: PASS` | 0 | Every case holds and no finding is recorded. |
| `ERROR: ...` | 3 | The check could not test anything, for example because a skill has a command in a new form, or because this machine has an organization-wide `CLAUDE.md`, which `memory.py` always prints. Neither a pass nor a finding. |

Each finding is `rule | agent | kind of record`. `HIDE` means that a cman run was returned. `KEEP` means that other work was not found. The `e.g.` line shows one failing command or output. Add `--all-examples` to see all of them. A `NEW` line with a number other than `0 known` is an old finding with more failing cases, and its example can be one of the old cases: compare `--all-examples` before and after your change to see the new ones. `FEWER` means that a finding has fewer failing cases than recorded; compare in the same way.

After you change the check, or a covered function, also run:

```bash
.agent/skills/verify-search-self-exclusion/scripts/check-self-exclusion --self-test
```

It breaks copies of `scripts/` in 10 ways and must report that all are caught. It runs copies in parallel and takes under a minute. `STALE` means that the code in `BREAKS` was rewritten; write the same break for the new code.

## Read a NEW finding

1. Save one failing log per finding, and print its search command and the expected result:

   ```bash
   .agent/skills/verify-search-self-exclusion/scripts/check-self-exclusion --save-examples "$(mktemp -d)/examples"
   ```

2. Run the command printed under the `NEW` finding from the repository root. It searches only the saved log, which holds one record.
3. **`HIDE`, and the search returns a result:** a real bug. Usually a script prints a new first line that `_OUTPUT_RE` does not know, a skill runs a new script that `_SCRIPTS` does not know, or a reader stopped calling the filter.
4. **`KEEP`, and the search returns nothing:** a real bug. Usually a pattern in `self_output.py` became too wide.
5. **The saved record is not what the agent really writes,** for example because an agent changed its log format: the check is out of date. Fix `call_rows` or `output_rows`, and name the agent version that you looked at.

Never make a new failure go away with `--write-known`. Use that option only to record a fix, or a finding that the user has seen and accepted.

## Known findings

`known-findings.json` lists each finding and its number of failing cases: 10 findings, 514 of 7440 cases. Codex has none. They come from these causes, worst first:

| Cause | Agents | What the user sees |
| --- | --- | --- |
| One log that `plans.py` cannot read makes it print a warning before its heading. | Claude | Plan titles with resume commands, credited in the same way |
| `$CMAN_PYTHON`, which the skills and the README recommend, or a quoted interpreter path with a space, does not match `_COMMAND_RE`. | Claude | The search command itself comes back as a result |
| `python3 scripts/sessions.py` in another project looks like cman. All six script names, in any directory whose name ends in `scripts`, such as `dbscripts`. For a plain `scripts/` directory, the command text alone cannot tell the two apart. | Claude | That command cannot be found; its output still can |
| "No Claude sessions found", "No memory files found", and similar lines are not in `_OUTPUT_RE`. | Claude | A useless result, only for a search with those words |
| Forms that the skills forbid: a line or a variable before the command, or other work in the same command. | Claude | The command comes back, or the other work is hidden |
| `sessions.py -q` and `memory.py -c`, which the skills do not name, print no heading. | Claude | The listed IDs, paths, or memory text come back |

When you fix one, the result is `IMPROVED`. Then run the check with `--write-known`, confirm that the diff of `known-findings.json` only removes entries or lowers `cases`, and update this table.

## Scope

This is generated input on the real code, not a proof. Each case is one log with one record.

- **Commands:** every `python3` line in the two skills plus `grep.py`, with 8 ways to write the interpreter, 6 plugin roots, and 9 wrappers around the command; and legacy Claude and Codex MCP tool names.
- **Outputs:** the real output of every command in the skills, plus 7 others, on four synthetic histories: normal, none, one unreadable log, and 450 projects.
- **Other work:** 14 ordinary commands, 8 ordinary outputs, every script name with one letter removed, added, or replaced, and messages that quote each cman command and output.

Assumptions and gaps:

- The record shapes are written by hand in `call_rows` and `output_rows`. For Claude, the keys, stderr inside `stdout`, and the text of a failed command were seen in a real log. For Codex tool calls, they are assumed.
- Not checked: PowerShell, a command run by a sub-agent, output from an agent's built-in history tool, output that the agent saved to a file and read back, a session title or answer in which the agent repeats what cman found, and ranking.
- Lines that are damaged or have an odd shape are not checked here.

## Keep it in step

When covered code changes on purpose:

1. Compare `SCRIPTS`, `INTERPRETERS`, `MANAGED` (the fixed paths in `find_claude_md_files` in `scripts/memory.py`), and the extra commands in `check_outputs` with the new code and skills. Commands in the skills are picked up by themselves.
2. Run the check and the self-test. Add a break to `BREAKS` for any new filter.
3. Update the table of covered code, the known findings, and the numbers in this file.
4. After confirming that the check describes the committed code, set `sync` above to the verified commit ID. A passing check alone is insufficient.
