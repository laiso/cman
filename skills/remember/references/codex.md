# Codex adapter

## Built-in history tools

Codex Desktop can expose these tools. Read the schema before each first call.

| Operation | Tool | Use |
| --- | --- | --- |
| List | `mcp__codex_app__list_threads` | Pass mode `history` and source `codex` |
| Read | `mcp__codex_app__read_thread` | Pass `threadId` for a known local ID, from the list or a script result |
| Search | none | Use `search_all.py --source codex` |

- `list_threads` does not search the full text. A missing title match does not mean the work is missing.
- `list_threads` cannot filter by working directory. Skip it when the request is limited to one project, as in the default `cm-status`, and use `codex_sessions.py --current-project`.
- Treat the list as partial unless the tool states otherwise, and merge with `codex_sessions.py` by session ID.
- Do not assume the Codex CLI exposes these tools. Use them only when the current session lists them; otherwise use the scripts.
- If another tool's description says it searches, lists, or reads past Codex threads, it can be used for that operation on Codex history only.

Codex memories are generated notes, not full history. Do not use them in place of a session search.

## Scripts

- `read_session.py --source codex` reads a single local session by ID when native reading is unavailable or incomplete. Never use it after denial.

- `codex_sessions.py` lists sessions; `search_all.py --source codex` searches them. Both read active and archived sessions and skip sub-agent sessions.
- Codex does not replace `${CLAUDE_PLUGIN_ROOT}`. Use the plugin root resolved from the location of `SKILL.md`.
- If the sandbox asks for approval to read another agent's log directory and the user declines, report that source as denied. Do not retry another way.
- Resume with `cd <project> && codex resume <id>`.
