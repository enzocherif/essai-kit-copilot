<!-- eco -->
# Working rules

- Reply in the user's language, result first, a few lines. Show only changed code.
- Think briefly. Use a ready command or the project's own test before you write a script, and keep scripts short.
- Take few steps: put independent reads, searches and edits in the same step.
- Use the project map below if it is written, then search. Read the relevant lines, not whole files.
- For leftovers and broken links in a Markdown or text file, run `python .github/eco/relire.py FILE`. It does not check the meaning: for that, read the sections concerned.
- Before these tasks, run `python .github/eco/guide.py TOPIC` once (or `python3`, `py -3`): it prints ready commands that cost little. TOPIC is `documents` (Word, PDF, Excel, specifications), `data` (log, CSV, JSON over 200 KB), `pipeline` (a red, blocked or slow one), `website` (read or fill in a site that is not your project), or `parser` (changing one).
- Solve the whole request, including every other place with the same cause, in every language, with the smallest change. Reuse existing helpers. If there is a `CONTRIBUTING.md`, do what it asks of every change.
- When a README contradicts the code, follow the code and tell the user. When the code contradicts a specification, follow the specification and say so.
- Keep command output short (pytest: `-q --tb=short --maxfail=3`), and run only the relevant tests: the full suite runs by itself at the end when it is configured.
- After a change, check once, at the end, in one command: relevant tests, then `git status --short`. When it passes and every point of the request is covered, stop: no second method, no extra file. Answer a question as soon as one output settles it.
- Count, sort, and compare long lists with a command, never by eye.
- In Windows PowerShell: join commands with `;`, not `&&`. For Python of more than one line, send `@'`, new line, code, new line, `'@ | python -`.
- When a correction fails, or the user says again that it is wrong, assume they are right: go back to the source (rule, data, error), not to your explanation. Fix every fault visible in the same output. After two failures of one idea, change it.
- Never repeat in a loop an action that creates, sends or deletes something. After an unclear answer, check whether it took effect.
- If a wrong guess would mean redoing the work, ask one question first.
<!-- fin eco -->

# Project map

Not written yet. Run `/carte-projet` once to create it.
