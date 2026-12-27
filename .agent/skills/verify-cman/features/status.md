# Status

The user gets an overview of plans, recent sessions, and memory. By default it covers only the current project and does not mention others; `all` covers every project.

## Sub-features

- `status-default` shows only the working directory's project.
- `status-all` shows every project.
- `status-plans`, `status-sessions`, and `status-memory` are its three sections.

## How to get to it (user POV)

- Claude Code: `/cman:cm-status`, or `/cm-status`; add `all` for every project.
- Codex: `$cm-status`.

## Driving it with control-cman

Preconditions:

- Doctor is all `ok`, with `--host` for the host drives.

- **Default scope (host).** The answer has alpha's two current sessions and its memory path, and never says `bravo`.

  ```bash
  "$C" claude "$RUN" host-status --expect claude-alpha-id --expect codex-alpha-id --expect MEMORY.md --reject bravo -- '/cman:cm-status'
  ```

- **All projects (host).** The answer has both projects.

  ```bash
  "$C" claude "$RUN" host-status-all --expect claude-alpha-id --expect claude-bravo-id --expect codex-bravo-id --expect MEMORY.md -- '/cman:cm-status all'
  ```

- **Sessions.** Each list has alpha's current and old sessions and no `bravo`.

  ```bash
  "$C" script "$RUN" status-claude --expect claude-alpha-id --expect claude-old-id --reject bravo -- sessions.py -n 10 --current-project
  "$C" script "$RUN" status-codex --expect codex-alpha-id --expect codex-old-id --reject bravo -- codex_sessions.py -n 10 --current-project
  ```

- **Plans and memory.** Only alpha's plan and memory appear.

  ```bash
  "$C" script "$RUN" status-plans --expect plan-alpha-proof --reject bravo -- plans.py --current-project
  "$C" script "$RUN" status-memory --expect memory-alpha-proof --reject bravo -- memory.py --current-project
  ```

- **From the other project.** The scope follows the working directory.

  ```bash
  "$C" script "$RUN" status-bravo --cwd bravo --expect claude-bravo-id --reject claude-alpha-id --reject claude-old-id -- sessions.py -n 10 --current-project
  ```

## Gotchas

- Leaks have appeared in footnotes and follow-up searches, not only in the tables. Rejecting `bravo` checks the whole final answer.
- The agent rewrites titles, so check IDs, not title proofs.
- Memory scope depends on Claude's folder naming (every character other than ASCII letters and digits becomes `-`). A fixture with a hand-written folder name would hide a regression.
- The short Claude form without `cman:` has no recipe here. Report it as not verified.
