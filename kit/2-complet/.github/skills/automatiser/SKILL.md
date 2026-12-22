---
name: automatiser
description: Turn a request the team repeats (report, clean-up, log extraction, renaming, formatting) into a small script that runs without AI. Use when the user says a task comes back often, or runs /automatiser.
---

The goal is to stop paying a model for the same work. A script is right when the steps are the same each time. If each case needs judgement, say so and stop.

1. Ask only what is missing: one real input example, the exact output wanted, how often it comes back, who runs it.
2. Look for an existing tool or project command that already does it. If there is one, show it and stop.
3. Write one script with the language's standard library when possible. It takes paths as arguments, never overwrites the input, handles accents, and has `--help`.
4. Wrong or missing input must give a clear message with the line concerned, never a silent wrong result. Count what was read, kept, and rejected.
5. Test it on the example, an empty file, and a damaged line. Compare the totals with an independent count.
6. Finish with the command to copy, what the script does not cover, and where it is stored (`scripts/` unless the project says otherwise).
