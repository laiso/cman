# cman

Agentic memory for coding agents.

cman searches your existing Claude Code and Codex logs. It does not
need an external database, API key, MCP server, or extra storage.

## Install

Claude Code:

```bash
/plugin marketplace add laiso/cman
/plugin install cman@cman
```

Codex:

```bash
codex plugin marketplace add laiso/cman
codex plugin add cman@cman
```

## Use

Ask naturally:

```text
What did I do today?
What did I work on last week?
Where was that auth-related work?
```

Useful commands:

| Command | Purpose |
| --- | --- |
| `$remember ...` (Codex) or `/cman:remember ...` (Claude Code) | Search and summarize Claude Code, Codex, and memory logs |
| `$cm-status` (Codex) or `/cman:cm-status` (Claude Code) | Show recent sessions, plans, and memory for the current project; add `all` for every project |

When you do not name a specific agent, cman searches across Claude Code,
Codex, and memory files together. Sub-agent session logs are excluded.

## How it works

For each source and operation, the skill tries a suitable native history tool
first. For example, Codex Desktop can read a known Codex thread by ID. A
keyword search can use Claude Desktop transcript search when available and
the bundled Python scripts for local Codex logs. The scripts also fill gaps
in partial lists and searches. For a known local ID, the fallback opens
only the matching transcript. If the filename does not identify a unique
session, the read fails without a keyword search.

Search returns 20 results by default. Use `--offset` with the next offset
shown alongside the per-source totals. If the logs change between requests,
results can move between pages.

After a denial, cman starts no new calls to that source for the current
request. Calls already underway may finish. Plan lookup also reads Claude
session logs and follows the same restriction. No cman server is required.

## Requirements

- Python 3.10 or later, with no extra packages
- Permission for the agent to run the bundled scripts and read local session logs

If `python3` is not on your `PATH`, set `CMAN_PYTHON` to a Python 3 executable.

## Upgrade from 1.x

Version 2 supports Claude Code and Codex. It removes the cman MCP server and
no longer installs on Pi or reads Pi history. Update the plugin and restart the agent.

- Remove any `mcp__cman__*` or `mcp__plugin_cman_cman__*` permission rules and any
  manual cman MCP configuration.

## License

MIT
