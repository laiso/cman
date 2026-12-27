---
name: develop-cman
description: Use when developing CMAN itself, changing history routing, bundled Python scripts, plugin permissions or agent adapters, or validating a local build.
---

# Develop CMAN

- Keep everything needed to complete a request in `skills/*/SKILL.md`. An agent may
  need permission to read other files in the plugin directory.
- `skills/remember/references/*.md` are optional per-agent adapters. Add new built-in
  tools there, and to `SKILL.md` if they need a permission rule.
- Claude Code replaces `${CLAUDE_PLUGIN_ROOT}` in `SKILL.md` content and in the Bash
  rules of `allowed-tools`, but not in the adapters. Codex replaces it nowhere, so
  `SKILL.md` must keep telling the model to resolve the root from its own location.
- `include_history` from 1.x was dropped. Its rows have a format the search never
  matched, so it returned no results.
- Set `CMAN_ALLOW_ARBITRARY_PATH=1` only for explicit local debugging.

Run commands from the repository root. Before finishing, run the steps in
`.github/workflows/ci.yml`. To try the local build, run `claude --plugin-dir "$PWD"`.

`python3 scripts/smoke.py --claude-e2e` starts a real agent on synthetic data. It needs
a login and uses model quota. For the comparison on real sessions, see [E2E.md](../verify-cman/references/E2E.md).
