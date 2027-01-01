<!-- eco -->
# Working rules

- Reply in the user's language, result first, a few lines. Show only changed code.
- Take few steps: put independent reads, searches and edits in the same step, and run the tests in the same command as the last change when you can. Think briefly.
- Use the project map below, then search. Read the relevant lines, not whole files. In long documents, search first and read only the section you need.
- To proofread or check a document, run `python .github/eco/relire.py FILE` first, and judge its remarks instead of reading the whole file.
- Before these tasks, run `python .github/eco/guide.py TOPIC` once (or `python3`, `py -3`): it prints ready commands that cost almost nothing. TOPIC is `documents` (Word, PDF, Excel, specifications), `data` (log, CSV, JSON over 200 KB), `pipeline` (a red, blocked or slow one), `website`, or `parser` (changing one).
- Solve the whole request, including every other place with the same cause, in every language, with the smallest change that does it. Reuse existing helpers. Include what the project asks of every change (see `CONTRIBUTING.md`): tests, changelog, documents.
- When a document contradicts the code, follow the code, tell the user, and correct or mark that document.
- Keep command output short. While working, run only the relevant tests, with short tracebacks, stopping after three failures (pytest: `-q --tb=short --maxfail=3`). The full suite runs automatically at the end when it is configured.
- Load a skill only when the task clearly needs it.
- After a change, check your work once, at the end, in one command: relevant tests, then `git status --short`. For a question or a review, answer as soon as one output settles it: no second method, no extra file, no project built to try the code.
- Count, sort, and compare long lists with a command, never by eye.
- In Windows PowerShell: join commands with `;`, not `&&`. For Python of more than one line, send `@'`, new line, code, new line, `'@ | python -`.
- When a correction fails, find the cause before the next one, and every other fault visible in the same output. After two failures of one idea, change it.
- Before you say it is done, go through the request point by point, with a proof for each.
- If a wrong guess would mean redoing the work, ask one question first.
<!-- fin eco -->

# Project map

Not written yet. Run `/carte-projet` once to create it.
