# Install

The user adds the cman marketplace, installs the plugin, and gets the `remember` and `cm-status` commands, with no MCP server.

## Sub-features

- `install-claude` adds the marketplace and installs the plugin in Claude Code.
- `install-commands` makes both commands available in a session.
- `install-codex` checks the Codex plugin.

## How to get to it (user POV)

- Claude Code: `/plugin marketplace add laiso/cman`, then `/plugin install cman@cman`.
- Codex: `codex plugin marketplace add laiso/cman`, then `codex plugin add cman@cman`.

## Driving it with control-cman

Preconditions:

- Doctor is all `ok`. No login is needed.

- **Install in Claude Code.** The plugin list shows `cman@cman` with the version from `plugin.json`, and both skill files are on disk.

  ```bash
  "$C" install "$RUN" install-claude
  ```

- **Commands available.** Any **(host)** drive proves this: its evidence file lists `cman:remember` and `cman:cm-status` under `skills`.

## Gotchas

- The helper installs this checkout from a local path, with `CLAUDE_CONFIG_DIR` inside the fixture, through the `claude plugin` commands. It does not prove the GitHub download or the interactive `/plugin` command.
- Installing without the private config directory replaces the user's own cman plugin. Do not do that.
- Codex installs have no isolated recipe here. Report them as not verified.
- A local install copies the whole checkout, including `.agent/` and `tests/`. Only `skills/` at the plugin root counts as shipped commands.
- Host drives load the plugin with `--plugin-dir`, not from an installed copy.
