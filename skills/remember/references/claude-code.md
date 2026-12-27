# Claude Code adapter

## Built-in history tools

Claude Desktop can expose a `ccd_session_mgmt` server. Its tools appear as `mcp__ccd_session_mgmt__<tool>` and may be deferred; load a deferred tool's schema before calling it.

| Operation | Tool | Use |
| --- | --- | --- |
| Search | `search_session_transcripts` | Find Claude sessions by words in the transcript |
| List | `list_sessions` | Recaps and status for Claude sessions |
| Read | `list_events` | Read one session found by the other two |

- The terminal CLI normally does not expose this server. Use the scripts there.
- These tools report sessions known to the desktop app. Do not assume that includes sessions started in the terminal, in an IDE, or on another machine. For lists and keyword searches, unless the schema or result states full local coverage, also run `search_all.py --source claude` or `sessions.py`, and merge by session ID.
- Follow pagination when a result says there is more, or report the result as partial.
- Leave out sub-agent sessions if the tool returns them.
- Other tools on this server can change sessions. Do not use them for recall.

## Not session history

- `CLAUDE.md` and auto memory are notes. `memory.py` reads them.
- Cloud-session tools (`claude-code-remote`) list cloud sessions, not local logs.
- `ListAgents` shows sessions that can receive messages, not past work.

## Scripts

- `read_session.py --source claude` reads a single local session by ID when native reading is unavailable or incomplete. Never use it after denial.

- `sessions.py` lists sessions and `search_all.py --source claude` searches them.
- `plans.py` opens Claude session logs to link plans to sessions. `memory.py` reads memory files. No built-in tool replaces them.
- Resume with `cd <project> && claude --resume <id>`.
