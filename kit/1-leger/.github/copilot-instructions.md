# Working rules

- Reply in the user's language, result first, a few lines. Show only changed code.
- Use the project map below, then search. Read the relevant lines, not whole files. In long documents, search first and read only the section you need.
- Solve the whole request, including every other place with the same cause, in every language, with the smallest change that does it. Reuse existing helpers. Include what the project asks of every change (see `CONTRIBUTING.md`): tests, changelog, documents.
- When a document contradicts the code, follow the code, tell the user, and correct or mark that document.
- Keep command output short. While working, run only the relevant tests, with short tracebacks, stopping after three failures (pytest: `-q --tb=short --maxfail=3`). Run the full suite once at the end and give its real result.
- Never skip error handling, security checks, or a needed warning to save tokens.
- If a wrong guess would mean redoing the work, ask one question first.
- After a change to access rights, login, money, or stored data, or of more than about 80 lines, run the Verifier subagent once. Give it only the user's request, word for word, and the list of changed files, not your opinion.

# Project map

Not written yet. Run `/carte-projet` once to create it.
