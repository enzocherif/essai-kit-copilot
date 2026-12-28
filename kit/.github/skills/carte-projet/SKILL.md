---
name: carte-projet
description: Write or refresh the short project map in .github/copilot-instructions.md so that agents search less. Run it with /carte-projet.
disable-model-invocation: true
---

Replace the text under the heading `# Project map` in `.github/copilot-instructions.md`, down to the next heading of the same level or the next `<!--` line. Touch nothing else, above all not the blocks between `<!--` marks. Every request pays for each line, so a line must save a search or prevent a mistake.

1. Look at the folder tree, the solution and project files (`.sln`, `.csproj`, `pyproject.toml`, `requirements.txt`, `package.json`), the entry points, and the pipeline. Open a few files of each part.
2. Write at most 30 lines and 350 words:
   - Commands: run, tests of one part, one test file, migration. Only commands found in the docs or the project files.
   - Parts: one line per sub-project, its folder, its language, what it does, and what it calls (HTTP route, queue, database, shared package).
   - Where to look: for each main feature, its key files, across languages.
   - Rules an agent would break: conventions, access checks, formats, shared helpers, with the file that shows each one.
   - Places that must change together, such as a DTO in C#, the JavaScript that reads it, and its document.
   - What every change must include: read `CONTRIBUTING.md`, the pull request template, and the last commits (tests, changelog, documents, versions).
   - Which documents are up to date and which are old.

   If the repository has several large parts, keep only commands, parts, changes that go together, what every change must include, and old documents in this map. For each large part, write `.github/instructions/map-NAME.instructions.md` with `applyTo: 'FOLDER/**'` in its frontmatter and at most 20 lines, so that it is loaded only for work on that part. Show the user the list of parts and ask before writing more than four of these files.
3. Leave out what a file name already says, history, advice, and anything you did not verify. Never include secrets, personal names, or server addresses.
4. Check that every path exists. Run the test commands only. Never run a migration, a server, an installation, or a script that sends or changes data: copy those commands from the docs. Delete the lines that fail.
5. If you find bugs, tell the user. Do not write them in the map.

Finish with the number of lines, and remind the user to refresh the map after a big restructuring.
