---
name: carte-projet
description: Write or refresh the short project map in .github/copilot-instructions.md so that agents search less. Run it with /carte-projet.
disable-model-invocation: true
---

Replace everything under the heading `# Project map` in `.github/copilot-instructions.md`. Touch nothing else. Every request pays for each line, so a line must save a search or prevent a mistake.

1. Read the README, the dependency file, the entry point, and the folder tree. Open a few files of each layer.
2. Write at most 30 lines and 350 words:
   - Commands: run, full tests, one test file, migration. Only commands found in the docs or the project files.
   - Layers: one line per folder, what belongs there, how a request crosses them.
   - Where to look: for each main feature, its key files.
   - Rules an agent would break: conventions, access checks, formats, shared helpers, with the file that shows each one.
   - Places that must change together, such as a list repeated in several files.
3. Leave out what a file name already says, history, advice, and anything you did not verify. Never include secrets, personal names, or server addresses.
4. Check that every path exists. Run the test commands only. Never run a migration, a server, an installation, or a script that sends or changes data: copy those commands from the docs. Delete the lines that fail.
5. If you find bugs, tell the user. Do not write them in the map.

Finish with the number of lines, and remind the user to refresh the map after a big restructuring.
