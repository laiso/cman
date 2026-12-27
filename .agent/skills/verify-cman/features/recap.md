# Recap

The user asks what they did in a period and gets the sessions from both agents, grouped by project, with older work left out.

## Sub-features

- `recap-today` covers sessions changed since midnight.
- `recap-agents` includes Claude Code and Codex.
- `recap-projects` covers all projects, not only the current one.

## How to get to it (user POV)

- Ask "What did I do today?" or "What did I work on last week?"
- Claude Code: `/cman:remember today`. Codex: `$remember today`.

## Driving it with control-cman

Preconditions:

- Doctor is all `ok`, with `--host` for the host drive.
- The run was launched today, local time.

- **Slash command (host).** The answer has all four of today's sessions and none of the ten-day-old ones.

  ```bash
  "$C" claude "$RUN" host-recap --expect claude-alpha-id --expect claude-bravo-id --expect codex-alpha-id --expect codex-bravo-id --reject claude-old-id --reject codex-old-id -- '/cman:remember what did I do today? Include resume commands.'
  ```

- **Claude sessions.** Today's two sessions appear and the old one does not.

  ```bash
  "$C" script "$RUN" recap-claude --expect claude-alpha-id --expect claude-bravo-id --reject claude-old-id -- sessions.py -n 100 --since today
  ```

- **Codex sessions.** Same result for Codex.

  ```bash
  "$C" script "$RUN" recap-codex --expect codex-alpha-id --expect codex-bravo-id --reject codex-old-id -- codex_sessions.py -n 100 --since today
  ```

- **Old sessions exist.** Without `--since` the old session appears, so the rejections above mean something.

  ```bash
  "$C" script "$RUN" recap-control --expect claude-old-id -- sessions.py -n 100
  ```

## Gotchas

- "Today" uses file modification time and local midnight. A run launched before midnight fails after it; launch again.
- `--since` has no upper bound. For "yesterday", the agent must drop today's sessions itself, which only a host drive can show.
