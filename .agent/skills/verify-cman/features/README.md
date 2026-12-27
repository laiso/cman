# cman verification map

This directory is the maintained source for verifying the user-facing behavior of cman. Read it before driving, then use the matching feature file as the recipe.

## Baseline preconditions

- `$C` and `$RUN` are set as in [SKILL.md](../SKILL.md), and `"$C" doctor "$RUN"` is all `ok`.
- Never drive cman against real history. Do not run the scripts by hand without the helper: they default to `~/.claude` and `~/.codex`.

## Driving conventions

- Commands are literal. Run them from the repository root.
- Drives do not change the fixture's history, so they can run in any order.
- Host-tier drives are marked **(host)** and use quota.

## Proof and skip reporting

- Report the tier, the entry point, and the evidence file for every claim.
- A script-tier pass does not verify a host entry point. A Claude pass does not verify Codex.
- Report a skipped path with the reason, such as "Codex host: not run, no login".

## Feature entry contract

Each file has an H1, one paragraph, and exactly four H2s in this order: `Sub-features`, `How to get to it (user POV)`, `Driving it with control-cman` (starting with `Preconditions:`), and `Gotchas`.

## Features

- [Keyword search](./keyword-search.md): find past work across all agents and memory.
- [Recap](./recap.md): list what was done in a period.
- [Status](./status.md): current-project overview, and `all`.
- [Install](./install.md): add the plugin and get both commands.
