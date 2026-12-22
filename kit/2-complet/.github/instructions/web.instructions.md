---
applyTo: '**/*.html,**/*.cshtml,**/*.razor,**/*.css,**/*.scss,**/*.js,**/*.ts'
---
# HTML, CSS, JavaScript

- Reuse the existing classes, variables, and components. No new library or framework.
- Before changing an `id`, a class, or a `data-` attribute, search scripts, styles, templates, and tests for it.
- Edit the sources, never the built or minified files (`dist`, `wwwroot/lib`, `*.min.*`).
- Put user data in the page with `textContent` or the template's escaping, not `innerHTML`.
- Handle loading, empty, and error states, small screens, and the keyboard. Say what you could not check in a browser.
