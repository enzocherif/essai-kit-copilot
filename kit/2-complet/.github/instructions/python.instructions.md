---
applyTo: '**/*.py,**/templates/**'
---
# Python and Flask

- Use the project's own environment and its declared dependencies.
- Test only the file concerned: `python -m pytest PATH/test_x.py -q --tb=short --maxfail=3`.
- A new route keeps the login and role checks, input validation, and error format of its neighbours.
- In templates, never use `|safe` on data that a user can change. Build links with `url_for`.
- Before changing a route or a JSON field, search JavaScript, templates, and C# clients for it.
