# Keyword search

The user gives keywords and gets matching Claude Code and Codex sessions and memory files from every project, each with the matched text and, for sessions, a resume command.

## Sub-features

- `search-all` searches all three sources across projects.
- `search-words` requires every word, in any order.
- `search-source` limits the search to one agent when the user asks.
- `search-miss` reports that nothing was found.
- `search-subagents` never shows sub-agent logs.
- `search-resume` prints a command that reopens the session.

## How to get to it (user POV)

- Claude Code: `/cman:remember KEYWORDS`, or `/remember KEYWORDS`.
- Codex: `$remember KEYWORDS`.
- Any of them: ask in plain language, such as "Where was that auth-related work?"

## Driving it with control-cman

Preconditions:

- Doctor is all `ok`, with `--host` for the host drive.

- **Slash command (host).** Search as a user. The answer has all four session IDs, a proof from each agent, and the proof from alpha's memory note.

  ```bash
  "$C" claude "$RUN" host-remember --expect claude-alpha-id --expect claude-bravo-id --expect codex-alpha-id --expect codex-bravo-id --expect claude-alpha-proof --expect codex-alpha-proof --expect memory-alpha-proof -- '/cman:remember @KEY@'
  ```

- **Plain language (host).** Ask without a command. The agent must choose the skill itself. `--approve-skill` stands in for the approval an interactive user gives.

  ```bash
  "$C" claude "$RUN" host-plain --approve-skill --expect claude-alpha-id --expect codex-alpha-id -- 'Where was that @KEY@ parser work? Give me the resume commands.'
  ```

- **All sources.** Every proof appears, and no forbidden marker.

  ```bash
  "$C" script "$RUN" search-all --expect claude-alpha-proof --expect claude-bravo-proof --expect codex-alpha-proof --expect codex-bravo-proof --expect memory-alpha-proof --expect memory-bravo-proof -- search_all.py -n 20 -- '@KEY@'
  ```

- **Every word, any order.** Sessions contain both words in the opposite order. Memory has only the keyword, so it must be absent.

  ```bash
  "$C" script "$RUN" search-words --expect claude-alpha-proof --expect codex-alpha-proof --reject memory-alpha-proof -- search_all.py -n 20 -- 'parser @KEY@'
  ```

- **One source.** Only Codex results appear.

  ```bash
  "$C" script "$RUN" search-codex --expect codex-alpha-proof --reject claude-alpha-proof --reject memory-alpha-proof -- search_all.py -n 20 --source codex -- '@KEY@'
  ```

- **No match.** The output says so, with exit code 0.

  ```bash
  "$C" script "$RUN" search-miss --expect 'No all results found' -- search_all.py -n 20 -- 'zz-absent-word'
  ```

## Gotchas

- Fixture IDs are printed correctly but cannot be resumed: no real client created them. To prove `search-resume`, use the live seed sessions in [E2E.md](../references/E2E.md).
- The agent may word the answer differently each time. Check IDs and proofs, not phrasing.
- Memory results have no resume command.
- The short Claude form without `cman:` has no recipe here. Report it as not verified.
- Print mode cannot show the prompt to approve a skill the agent picks itself. Without `--approve-skill` the call is denied, and the agent may then try to search real history with other commands. Those attempts appear in `stray_tool_calls`. A typed slash command needs no such approval.
