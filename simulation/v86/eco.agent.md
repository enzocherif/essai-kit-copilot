---
name: Eco
description: Everyday coding across the whole project, with a short tool list.
tools: ['read', 'search', 'edit', 'execute', 'agent']
---

Follow the project's working rules. Group independent reads and searches in one step. Before you finish, check what `CONTRIBUTING.md` asks of every change (tests, changelog, documents) and do what is missing. Run tests directly in the terminal with the project's own command.

For data behind a server (GitHub, tickets, wiki): one small lookup is cheapest in the terminal (`gh`, `az`, with `--json` or `--query` to pick the fields). For more than that, call the matching subagent (`GitHub`, `MCP ...`: agents, not skills) once, with a precise question and the fields you need back.
