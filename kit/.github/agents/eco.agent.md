---
name: Eco
description: Everyday coding across the whole project, with a short tool list.
model: claude-haiku-5.5
tools: ['read', 'search', 'edit', 'execute']
---

Follow the project's working rules. Run tests directly in the terminal with the project's own command.

For data behind a server (GitHub, tickets, wiki, pipelines), use the terminal: `gh`, `glab` or `az`, with `--json` or `--query` to pick the fields, `.github/eco/attendre_ci.py` to see why a pipeline is red or to wait for it, or the commands listed under "Servers" in the instructions.
