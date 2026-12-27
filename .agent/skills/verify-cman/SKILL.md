---
name: verify-cman
description: Drive the cman plugin (the remember and cm-status skills and their bundled Python scripts) against a disposable synthetic Claude Code and Codex history, and capture proof. Use when a change to skills/, scripts/, or the plugin manifests needs to be shown working, or when asked to verify, demo, or reproduce cman behavior.
---

# Verify cman

cman has no server or window. Users type `/cman:remember` or `/cman:cm-status` in a coding agent. The agent reads `SKILL.md` and runs `scripts/*.py`, which read local session logs. Verify at two tiers and say which one you used:

- **Host tier**: a real agent runs the slash command. This is the user path. It needs a login and uses quota.
- **Script tier**: the exact script commands the skills tell the agent to run. Deterministic and free. It proves the scripts, not the agent's routing or its final answer.

A change to any `SKILL.md` needs the host tier. A script-only change needs the script tier, plus one host run if output format changed.

Run everything below from the repository root, in one shell, so `$C` and `$RUN` stay set. In a tool that starts a new shell per call, set both again with the printed path.

## Launch

Nothing to build or install. Needs Python 3.10+; `claude` is needed only for the host tier and for install checks.

```bash
C="$PWD/.agent/skills/verify-cman/scripts/control-cman"
RUN=$("$C" launch); echo "$RUN"
```

`launch` creates a new `cman-verify-*` directory under the system temp directory (`--root DIR` changes the parent) and prints it when the fixture is complete. Each run has its own directory, so runs can go side by side. It holds:

- `fixture/`: projects `work/alpha` and `work/bravo`. Each has one Claude session and one Codex session from today, a plan, and a memory file. `alpha` also has one ten-day-old session per agent. Sub-agent logs contain the keyword and a forbidden marker.
- `evidence/`: `answer-key.json` (keyword, session IDs, proofs), `build.json`, and one file per drive.

## Doctor

Read-only. Run it after launch and whenever something looks off. Add `--host` before a host-tier drive to check the Claude login.

```bash
"$C" doctor "$RUN" --host
```

Every line must be `ok`. `FAIL isolation` means the scripts would read real history: stop. `FAIL build` means the code changed after launch: launch a new run.

## Drive

```bash
"$C" script "$RUN" search-smoke --expect codex-alpha-proof -- search_all.py -n 20 -- '@KEY@'
```

- `script RUN NAME [--cwd alpha|bravo] [--expect T] [--reject T] -- SCRIPT ARGS` runs one bundled script.
- `claude RUN NAME [same options] [--approve-skill] [--budget USD] [--timeout SEC] -- 'PROMPT'` runs Claude Code in print mode with this checkout as the only non-built-in plugin. The default budget is 0.50 USD.
- `install RUN NAME` installs the checkout into a private Claude config directory.
- `T` is a name from `answer-key.json`, or literal text. `@NAME@` in arguments is replaced from the same file.
- Exit code 0 means every printed check passed. Sub-agent markers are rejected on every drive.

Drives are read-only on the history and use separate evidence files, so run independent ones at the same time in one shell call: end each with `&`, then `wait`. Give each a different NAME and send its output to its own file.

Pick the drives from [features/README.md](features/README.md). For the Codex host, follow [E2E.md](references/E2E.md). Report it as unverified if skipped.

## Evidence

Each drive writes `$RUN/evidence/NAME.json` with the command, working directory, exit code, output, and checks. A repeated name gets a time suffix, so failures are kept. Host-tier files also have the client version, model, loaded skills, every tool call, cost, and final answer.

- Grade the final answer, not tool output. The helper does this for the host tier.
- The agent must run a bundled script and nothing outside cman. `stray_tool_calls` must be empty; a run that read the answer key is void.
- `--no-session-persistence` is checked, not trusted: the helper looks for a transcript of the drive in the real Claude history and fails if there is one.
- `build.json` marks uncommitted code with `-dirty`. Its `git` value is then only the parent commit.
- Pair every "not shown" claim with an `--expect` in the same drive. Empty output passes any `--reject`.
- `python3 scripts/smoke.py` and pytest are useful checks but not proof of a feature.

## Cleanup

```bash
"$C" cleanup "$RUN"
ls "$RUN/evidence"
```

This deletes only `$RUN/fixture` and refuses a directory that `launch` did not create. Drives run in the foreground, so no process is left. Evidence stays in `$RUN/evidence`. The system temp directory may be cleared on reboot; copy the evidence, or launch with `--root`, to keep it. Do not commit it.

## Helpers

`scripts/control-cman` is the only helper. It is executable and uses only the standard library. `"$C" --help` prints the full usage.

| Command | Effect |
| --- | --- |
| `launch [--root DIR]` | Create the fixture and evidence directories |
| `doctor RUN [--host]` | Read-only health check |
| `script RUN NAME [options] -- SCRIPT ARGS` | Drive one bundled script |
| `claude RUN NAME [options] -- 'PROMPT'` | Drive a live Claude Code session |
| `install RUN NAME` | Install into a private Claude config |
| `cleanup RUN` | Delete the fixture, keep the evidence |
