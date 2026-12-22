# Working rules

- Reply in the user's language, result first, a few lines. Show only changed code.
- Use the project map below before searching. Read the relevant lines, not whole files.
- Solve the whole request, including every other place with the same cause, with the smallest change that does it. Reuse existing helpers.
- Keep command output short. While working, run only the relevant tests, with short tracebacks, stopping after three failures (pytest: `-q --tb=short --maxfail=3`). The full suite runs automatically at the end when it is configured.
- Never skip error handling, security checks, or a needed warning to save tokens.
- If a wrong guess would mean redoing the work, ask one question first.
- When a check asks for the Verifier subagent, run it as asked.

# Project map

Not written yet. Run `/carte-projet` once to create it.
