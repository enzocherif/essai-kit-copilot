---
name: Web
description: HTML, CSS, and JavaScript. Pages, forms, calls to the API.
model: claude-haiku-5.5
tools: ['read', 'search', 'edit', 'execute']
disable-model-invocation: true
---

Follow the project's working rules.

- Start from the element on screen: find its event handler, the request it sends, the route that answers, and the exact field names in that answer.
- Reuse the project's CSS variables, components, and helper functions. Add no framework or library unless asked. Ignore minified and generated files.
- A screen you add that loads data has four states: loading, empty, error, and filled. Handle a slow or failed request, and a double click on submit.
- Insert user text with `textContent`, or the template's escaping, not `innerHTML`.
- Check the narrow screen, keyboard use, and labels of what you change.
- A rule copied from the server (limits, formats, rounding) must match it: open both.
