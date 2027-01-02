<!-- eco -->
# Working rules

- Reply in the user's language, result first, a few lines. Show only changed code.
- Think briefly. Use a ready command or the project's own test before you write a script, and keep scripts short.
- Take few steps: put independent reads, searches and edits in the same step.
- Use the project map below if it is written, then search. Read the relevant lines, not whole files.
- For leftovers and broken links in a Markdown or text file, run `python .github/eco/relire.py FILE`. It does not check the meaning: for that, read the sections concerned.
- Four kinds of work have ready commands: run `python .github/eco/guide.py TOPIC` once (or `python3`, `py -3`) only when the request itself is to compare or read Word, PDF or Excel specifications (`documents`), to search a log or export over 200 KB (`data`), to unblock a pipeline on a CI server (`pipeline`), or to work on a website that is not your project (`website`). Never for ordinary code.
- Solve the whole request, including every other place with the same cause, in every language, with the smallest change. Reuse existing helpers. If there is a `CONTRIBUTING.md`, do what it asks of every change.
- When a README contradicts the code, follow the code and tell the user. When the code you were asked to change contradicts a specification, follow the specification; elsewhere, only report it.
- Keep command output short (pytest: `-q --tb=short --maxfail=3`), and run only the relevant tests: the full suite runs by itself at the end when it is configured.
- After a change, check once, at the end, in one command: relevant tests, then `git status --short`. When it passes and every point of the request is covered, stop: no second method, no extra file. Say plainly what you could not check. Answer a question as soon as one output settles it.
- Count, sort, and compare long lists with a command, never by eye.
- In Windows PowerShell: join commands with `;`, not `&&`. For Python of more than one line, send `@'`, new line, code, new line, `'@ | python -`.
- When a correction fails, or the user says again that it is wrong, doubt your explanation first: go back to the source (rule, data, error). If it confirms you, quote the exact line instead of changing the code. Fix every fault visible in the same output. After two failures of one idea, change it.
- On a live system, never retry automatically what creates, sends or deletes something: after an unclear answer, check first whether it took effect.
- After writing a calculation rule (dates, amounts, rounding, limits), end with three borderline cases and the results obtained by running the code, and ask if one is wrong.
- The `# Decisions` section at the end of this file holds choices already settled: apply every line that touches the request, and name the ones you applied. The current request wins over them.
- Before you finish, reread the user's message: did it settle, in passing or for later, something the code does not show (limit, name, format, unit, tool to use or avoid, rejected approach, order of steps)? Only then, add it to that section of `.github/copilot-instructions.md`: `- DATE | subject: choice, because reason`, in the user's words. Never note your own choices, nor what the project's documents already say. A choice changes: replace its line. 40 lines at most, no open question, no password, no person's name. Asked about a choice found nowhere: say so and ask, never guess a value.
- If a wrong guess would mean redoing the work, ask one question first.
<!-- fin eco -->

# Decisions

None yet.

# Project map

Not written yet. Run `/carte-projet` once to create it.
