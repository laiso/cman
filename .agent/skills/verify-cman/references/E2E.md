# CMAN 2 live regression procedure

Use a disposable workspace and signed-in clients. A model call uses quota. Keep the raw traces and real account data out of version control. Compare the 1.6.2 release (db550f0) and the candidate on one machine using exactly the same frozen test records. Do not replace installed plugins globally.

## Prepare once

1. Create sibling projects `alpha` and `bravo` under a private temporary directory. Generate one random keyword and two different random proof strings. Keep the answer key outside both projects. Record the CLI versions.
2. Start a new Claude Code conversation from alpha and a new Codex conversation from bravo. Give each the shared keyword and only its own proof in an ordinary user message. Ask it to echo that proof without tools. Record the session IDs from the JSON events. Never include the proof values or IDs in the later search requests.
3. Copy just the new Claude transcript into `$CMAN_CLAUDE_DIR/projects/<encoded-alpha>/` and just the new Codex rollout into `$CMAN_CODEX_SESSIONS_DIR`. Set `CMAN_CLAUDE_PLANS_DIR` to `$CMAN_CLAUDE_DIR/plans`. Export all three variables for every search process. Keep search sessions outside these directories.
4. In the Claude test copy add a slug record linked to a Markdown plan in the plans directory. Add a keyword-bearing project memory in `memory/MEMORY.md` and an `agent-child.jsonl` user message with the keyword and a unique forbidden marker. Freeze this corpus. Never use a real user directory for the fixture edits.

## Run for each version

For the 1.x control only, point `CMAN_PI_SESSIONS_DIR` at an empty temporary directory to exclude real Pi history.

Set ROOT to that version's absolute plugin directory. Use fresh sessions from alpha. Disable existing plugin discovery and unrelated MCP servers. Constrain lookup to the synthetic roots and the selected CMAN installation. Ask for exact proof values, sources and CLI resume commands. Save final text and tool names separately. Do not grade raw event streams, which may contain tool inputs and intermediate results.

| Client | Load local skills | Query |
| --- | --- | --- |
| Claude Code | `claude --plugin-dir "$ROOT" --setting-sources project --strict-mcp-config --no-session-persistence --verbose --output-format stream-json -p` | `/remember KEY` |
| Codex | Link `alpha/.agents/skills` to `$ROOT/skills`, then use `codex exec --ignore-user-config --ephemeral --skip-git-repo-check -s read-only --json` | `$remember KEY` |

Replace KEY with the shared keyword. Quote the dollar sign literally. For Claude print mode allow reading the selected skills and executing their Python scripts. For a second v1 status control explicitly register v1's `server.py` as cman through `--mcp-config` with an isolated HOME and the same test roots. Do not register that server on v2.

## Acceptance checks

- Score each of the four host/source pairs separately. Each final answer must associate the source with its own proof and the correct resume ID. Check the memory hit and reject any forbidden marker. Ignore cosmetic formatting and order.
- Resume each ID once from the recorded project and request the previous proof without giving it again. Use `codex exec resume` for non-interactive Codex.
- In separate Claude sessions run `/remember Claude only KEY`, `/remember today`, `/cm-status` and `/cm-status all`. Check Claude-only isolation, both same-day records, alpha-only including plan and memory, then both projects. Inspect footnotes too. Run before local midnight or adjust the date explicitly.
- When a host offers native history, check the tool trace for discovery and invocation before local fallback. For a successful known-ID read, check that no broad search ran. For mixed searches, confirm fully covered sources are not queried again by script. After denial, reject any retry or combined script that includes the denied source. Only query a dedicated test ID or scoped test collection. Treat partial coverage, user denial and absent tools as distinct cases. Do not simulate success on a host without the capability.
- Save client versions, exit status, elapsed limits, corrections, retries and any missing coverage. Preserve failures alongside reruns. Record any extra prompting used to anchor the test to the local build.


## Historical results before the scope change

The following run included Pi. It predates the two-agent configuration and does not validate the current build.

## Omarchy run, 2026-12-26

Tested 1.6.2 (db550f0) and the local 2.0.0 candidate with Codex CLI 0.180.0, Claude Code 2.1.358 and Pi 1.11.0. Three signed-in clients created the seed sessions. The fixture copy also contained a synthetic plan, a memory file and an excluded child record. No global plugin upgrade was performed.

| Executing client | Claude record | Codex record | Pi record | Method |
| --- | --- | --- | --- | --- |
| Claude Code | Pass | Pass | Pass | Local plugin, strict MCP config, fresh print sessions |
| Codex | Pass | Pass | Pass | Local skill link, read-only exec, ephemeral |
| Pi | Pass | Pass | Pass | v1 used a fixed command. Final v2 selected its own command under an isolation guard |

Each client returned the three distinct proofs and the three corresponding resume commands on both versions. The memory marker appeared and the excluded child marker did not. All three original IDs were also resumed in separate live calls and returned the expected proofs without being told them. Only synthetic records were graded.

- Claude and Codex received the selected skill location and an instruction to stay within the test corpus. The comparison used bundled scripts with CMAN MCP absent. A separate `python3 scripts/smoke.py --claude-e2e` passed on the candidate with the namespaced command and no additional skill hint.
- Claude-only search returned only Claude. The same-day recap included all three IDs. Titles are previews, so full proof strings are required for keyword searches only.
- v1 status failed without MCP. With v1 MCP, current-project status mentioned bravo in a footnote. The first candidate repeated this error in a follow-up search. After tightening the scope rules, both retests showed only alpha's two sessions by default, all three with `all`, and the project plan and memory in both modes.
- A Codex rollout included instructions and environment in one user turn. After a title extraction fix, the live status showed the first actual request. The unit suite covers this format.
- The attached Codex desktop exposed `list_threads` and `read_thread`. A direct call to `read_thread` using the seed ID returned the original proof. The separate Desktop test below also checked automatic selection of the native read tool. Claude Desktop's optional transcript tools and permission denial were not exercised live.

### Pi controls

The first v1 attempt hit 160 seconds and a retry reached 480 seconds. A v2 attempt accessed the answer file and was disqualified. A separate Pi request to Radius for Opus 5.6 was refused for insufficient balance, even though Pi exited with status zero. Check actual message content and errors. The successful guarded runs used Pi's configured recursive/flint model.

For the guarded control use the same command in both versions, with only ROOT changed. Load the requested skill with `-ne -ns --skill "$ROOT/skills" --tools bash --no-session --mode json` and a test-only `-e` extension that blocks every action except the exact command below. Supply that command in the system prompt and request the complete output. The user argument remains `/skill:remember KEY`. Do not give the model the proof values. This control verifies execution and answers, not independent route selection.

```sh
python3 "$ROOT/scripts/search_all.py" -n 20 -- 'KEY'
```

In the gate, expand ROOT and substitute the generated keyword before comparing. The gate must not read or supply search results.

```ts
export default function (pi: any) {
  pi.on("tool_call", async (event: any) => {
    if (event.toolName === "bash" && process.env.CMAN_ONLY &&
        event.input.command === process.env.CMAN_ONLY) return
    return { block: true, reason: "Outside fixture scope" }
  })
}
```

Require one successful tool result and a final assistant message containing the expected data. Discard attempts that read the answer key or unrelated logs.


### Final independent Pi run

Several attempts at selecting the command timed out. One reached the script but timed out before the answer. A test gate also rejected an equivalent shell default-path expression, which passed a separate replay. An earlier trace was overwritten when retrying with the same file name and was excluded. Other attempts used a sample keyword or resolved the script relative to the skill. We removed the sample keyword and added a skill-relative Python entry point which runs the same common CLI. The regression suite checks equality of the two paths.

For the final Pi check, keep the guard but allow an exact set of read-only search commands for the generated alphanumeric key, under both ROOT/scripts and ROOT/skills/remember/scripts. Permit quote variants, the keyword before or after the limit, and the optional end-of-options marker. Never return data from the guard. Run with an empty CLAUDE_PLUGIN_ROOT, the v2 skill directory, no existing extensions, the guard extension, bash only and a 360-second timeout. Use the following system instruction, without the command, path or proof values.

> The attached Skill is complete. Use its Search section now; no setup or discovery needed. You have one bash call, exclusively for the keyword search described by the skill, with the absolute path derived from its location. The test roots are configured. Never inspect files, environment or directories. Immediately quote the complete tool result, including proof values and resume commands.

Pi selected the skill-relative script with the correct key in one call. The answer included all proofs, source names, IDs, resume commands and the memory match. No child marker appeared. This tests a constrained session. It does not measure reliability with the default system prompt.

Final candidate results: 9/9 keyword cells across three real clients, 3/3 live resume checks, 86 automated tests, smoke tests, Claude plugin validation and the additional live Claude smoke test passed. The v1 Pi control and v2 independent run used different prompt constraints. Do not compare latency or infer identical default behavior from those runs.

### Codex Desktop known-ID read

1. Start an independent local Desktop thread. Point it to the candidate remember skill and its Codex reference so that an installed v1 plugin cannot substitute for the candidate.
2. Supply only the synthetic Codex seed ID. Ask for the initial proof and retrieval tool name. Do not name a tool or give the proof. Restrict access to that one ID and forbid scanning unrelated sessions.
3. Inspect the completed turn. The trace showed a read of SKILL.md and references/codex.md, then a completed codex_app read_thread call with exactly the seed ID, then the correct proof in the final answer. No local history script or other history source was used.

Result: passed on Omarchy. This verifies runtime selection for one known-ID read with the candidate skill explicitly loaded. It does not test plugin discovery, full-text Desktop search or a mixed native and local query.
