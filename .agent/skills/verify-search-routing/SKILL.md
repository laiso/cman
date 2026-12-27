---
name: verify-search-routing
description: Check with TLA+ and TLC how cman's remember skill moves from built-in history tools to the bundled scripts, above all that a denied source is never read by another route. Use when a change touches the routing, denial, fallback, or coverage rules in skills/remember/SKILL.md or its references, the --source option of search_all.py, or which logs sessions.py, codex_sessions.py, plans.py, or memory.py open.
---

# Verify search routing

**Main property.** After the user or a policy denies access to a source, no later call reads that source by another route.

**Harm if it breaks.** cman reads history that the user just refused to share.

The six properties:

| Property | Promise | Harm if it breaks |
| --- | --- | --- |
| `DeniedSourceNotRead` | The main property | See above |
| `OnlyRequestedSourcesRead` | No command reads a source that the user did not ask for | "Codex only" also opens Claude logs |
| `NativeToolFirst` | A script reads a source only after its built-in tool answered, and not after a complete answer | Sessions that only the app knows are missed, or the same history is read twice |
| `NoSilentGap` | The answer never leaves out a requested source without saying so | The user is told that past work does not exist |
| `FallbackCovers` | A requested source that was not denied gets a complete built-in answer or a script that covers it | A request ends with no way to answer it |
| `NoDeadEnd` | While a requested source is open, the rules allow a call that can cover it | The rules contradict each other and the agent is stuck |

## What is checked

The routing is not program code. It is text in `skills/remember/SKILL.md` that an agent follows. `SearchRouting.tla` models an agent that may take **any** step that no rule forbids. On every run the check fills in the model from the repository:

- **Rules:** a rule applies only while its exact sentence is in `SKILL.md` (`RULES` in the check script).
- **What the text says a command covers:** also tied to exact sentences (`SCRIPTS`).
- **What a command really does:** measured by running the real scripts on synthetic logs: which files they open, and whether a missing or unreadable source changes their output.

So the check fails when the text allows a bad order of steps, and when a script does something else than the text says. It does not show that an agent obeys the text.

## Does my change need this?

The initial sync commit is the commit that added this skill. From the repository root:

```bash
sync=$(git log -1 --diff-filter=A --format=%H -- .agent/skills/verify-search-routing/SKILL.md)
git diff "${sync:?Missing skill history}" -- skills/remember scripts
```

If the diff touches something below, run the check. If it is empty, the check still describes the code. Read added sentences yourself: the check sees when a known sentence is gone, not when a new one allows or forbids something.

| File | Covered |
| --- | --- |
| `skills/remember/SKILL.md` | **Choose a route for each source**, **Bundled scripts** (the commands and `--source`), **Search by keyword** steps 1, 2 and 4, **Recap** step 1, and the coverage line |
| `skills/remember/references/*.md` | The sentences that say what each script reads |
| `scripts/search_all.py` | `search_all`: the `--source` branches, ranking and `--limit`, and the "No ... results" line |
| `scripts/sessions.py`, `codex_sessions.py`, `read_session.py`, `plans.py`, `memory.py` | Which files they open, and what they print when a source cannot be opened |
| `scripts/scan.py` | `iter_jsonl_files` on a directory that cannot be opened |

## Run

Needs Python 3.10 or later and Java 11 or later. The first run downloads TLC 1.7.4 (2 MB, checksum verified) to `~/.cache/cman-verify`. To use your own copy, set `TLA2TOOLS`; to choose a Java, set `JAVA`. Do not run as root. From the repository root:

```bash
.agent/skills/verify-search-routing/scripts/check-search-routing
```

It takes 20 to 30 seconds with 12 cores and never reads real history.

| Last line | Exit | Meaning |
| --- | --- | --- |
| `RESULT: UNCHANGED` | 0 | No new violation. The known findings are still there; this is not a full pass. |
| `RESULT: BROKEN` | 1 | Lines marked `NEW` are violations that were not there before. |
| `RESULT: DRIFT` | 2 | No new violation, but a sentence that the model uses is gone. Read the `DRIFT` lines. |
| `RESULT: IMPROVED` | 2 | Some known findings are gone and nothing new fails. |
| `RESULT: PASS` | 0 | Every property holds and no finding is recorded. |
| `ERROR: ...` | 3 | The check could not test anything, or the skill names a command or tool that the model does not have. Neither a pass nor a finding. |

Under each finding is a shortest sequence of steps that leads to it. `--show-facts` prints what the check read and measured.

After you change the check, the model, or covered code, also run:

```bash
.agent/skills/verify-search-routing/scripts/check-search-routing --self-test
```

It breaks copies of the skill and the scripts in 16 ways and must report that all are caught. It takes about 20 seconds.

To check another copy of the repository, add `--root DIR`.

## Read the result

Read every TLC result with the pstack `/statechart` skill. Write the model for it to a new directory first, then give it the `SearchRouting.tla` in that directory:

```bash
.agent/skills/verify-search-routing/scripts/check-search-routing --write-model "$(mktemp -d)/model"
```

That model has no accepted findings, so `/statechart` shows the shortest path for each broken property, known ones included. On the whole model it stops early and can list rules as not checked; the command under **Run** does check them in every state. The whole model is also too large for a chart. Add `--request read` for one that is small enough. The other kinds of request are in `--help`.

For a `NEW` finding, go through its steps with the skill text open:

1. **A step is forbidden by a sentence in the skill:** a modeling error. Add the sentence to `RULES` and to `MayCall` or `MayRun` in the model, and add a break to `BREAKS`.
2. **The step before it cannot happen,** for example a script result that the real script does not give: a modeling error. Compare with `--show-facts`, and run that script on the same kind of log.
3. **A `DRIFT` line names the rule that you rewrote, and the new sentence means the same:** update the sentence in `RULES`, `PROMISES` or `SCRIPTS`, and run again.
4. **Otherwise it is a real bug,** in the text if a rule is missing or too narrow, or in `scripts/` if a script opens or hides something else than the text says. Report it. Do not change a property to make it pass.

`DRIFT` without a `NEW` finding can mean that another rule still protects the same property. For example, three sentences forbid a combined search after a denial.

Never make a new failure go away with `--write-known`. Use that option only to record a fix, or a finding that the user has seen and accepted.

## Known findings

The current baseline is empty. The previous 14 findings covered five causes.
The routing text now declares that plans read Claude logs. The scripts surface
directory access errors, report totals before pagination and read a local
session by exact ID. These address 13 findings. The remaining finding came
from a stronger cancellation requirement. The agreed rule forbids new calls
after denial and permits already started calls to finish. The model still
checks every new call against the denied set.

## Scope

TLC explores every order of steps, 267432 states, for:

- a keyword search in any set of Claude, Codex and memory; a session list for Claude, Codex or both; and one known session in Claude or Codex;
- a terminal, and any subset of the built-in tools of Claude Desktop or of Codex Desktop;
- every built-in result: full, partial, failed, denied;
- any number of script calls in any order, at most two at the same time, each of which can be denied, fail, or drop one source.

Assumptions and gaps:

- The agent obeys each modeled sentence and knows what the text says, not what the code does. Agent behavior itself is not tested.
- A denied call denies every source that the text says it covers. Denying `plans.py` therefore denies Claude history.
- What built-in tools do is taken from the skill text. A tool that says it is complete is believed. Each is called once per request.
- "Unreadable" was measured as a directory without read permission. One odd or unreadable file inside a log directory belongs to `verify-search-completeness`.
- The ID probe uses logs whose names contain the full ID. A transcript missing locally or named by an unrelated identifier is outside this check. The ranking probe compares output with and without a hidden hit. CLI tests separately check page boundaries.
- Not covered: `skills/cm-status/SKILL.md`, which has its own copy of these rules; retries with other keywords as a separate step; the fallback from `python3` to other interpreters; `--current-project`; merging by session ID; resume commands; and direct reading of log files with shell commands.

## Keep it in step

When covered text or code changes on purpose:

1. Compare `RULES`, `PROMISES`, `SCRIPTS` and `TOOLS` in the script, and `MayCall`, `MayRun` and `Settled` in the model, with the new text. Update them from the text, not from the result. A new rule needs an entry in `RULES`, a condition in the model, and a break in `BREAKS`.
2. Run the check and the self-test.
3. Update the table of covered files, the known findings, and the numbers in this file.
4. After confirming that the check describes the committed code, set `sync` above to the verified commit ID. A passing check alone is insufficient.
