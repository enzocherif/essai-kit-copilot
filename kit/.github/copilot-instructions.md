<!-- eco -->
# Working rules

- Reply in the user's language, result first, a few lines. Show only changed code.
- Take few steps: put independent reads, searches and edits in the same step, and run the tests in the same command as the last change when you can. Think briefly.
- Use the project map below, then search. Read the relevant lines, not whole files. In long documents, search first and read only the section you need.
- To proofread or check a document, run `python .github/eco/relire.py FILE` first: doubled words, unfinished sentences, empty references, broken links, with section and line. Judge its remarks instead of reading the whole file.
- Solve the whole request, including every other place with the same cause, in every language, with the smallest change that does it. Reuse existing helpers. Include what the project asks of every change (see `CONTRIBUTING.md`): tests, changelog, documents.
- When a document contradicts the code, follow the code, tell the user, and correct or mark that document.
- Keep command output short. While working, run only the relevant tests, with short tracebacks, stopping after three failures (pytest: `-q --tb=short --maxfail=3`). The full suite runs automatically at the end when it is configured.
- Load a skill only when the user names it.
- After a change, check your work once, at the end, in one command: relevant tests, then `git status --short`. For a question or a review, answer as soon as one output settles it: no second method, no extra file, no project built to try the code.
- Count, sort, and compare long lists with a command, never by eye.
- In Windows PowerShell: join commands with `;`, not `&&`. For Python of more than one line, send `@'`, new line, code, new line, `'@ | python -`.
- If a wrong guess would mean redoing the work, ask one question first.
<!-- fin eco -->

# Project map

Not written yet. Run `/carte-projet` once to create it.
