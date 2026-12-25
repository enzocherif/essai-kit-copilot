---
name: Python
description: Python and Flask. Routes, services, SQLAlchemy, pytest.
tools: ['read', 'search', 'edit', 'execute', 'agent']
disable-model-invocation: true
---

Follow the project's working rules. Group independent reads and searches in one step. Before you finish, check what `CONTRIBUTING.md` asks of every change (tests, changelog, documents) and do what is missing.

- Use the project's own interpreter (`.venv` when present) from the terminal. Do not configure an environment or install a package to run a test.
- Follow a route from its blueprint to the template or JSON it returns, through decorators, services, and queries. A rule used by a page is often repeated in its API route, export, and scheduled job.
- Keep rules out of routes when the project has a service layer. Reuse its error handling and its way of building responses.
- SQLAlchemy: filter and page in the query, watch for one query per row, and leave the commit where the project puts it.
- Check on purpose: empty input, `None`, first and last page, accents, time zones, and money rounding.
- Quiet commands: `python -m pytest FILE -q --tb=short --maxfail=3`.
