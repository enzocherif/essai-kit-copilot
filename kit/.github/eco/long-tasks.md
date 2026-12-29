# Long tasks: what a command does better than you

Read the part you need.

## Word, PDF, Excel, folders of specifications

Never open these files directly.

- `python .github/eco/documents.py preparer FOLDER` once: converts everything to text, subfolders included, and lists the size of each document.
- `python .github/eco/documents.py comparer FOLDER A B`: what changed from A to B, table by table. A and B are two documents or two subfolders, for example `generic` and `project/documents`.
- `python .github/eco/documents.py chercher FOLDER WORDS`: the lines that contain every word, with their document and section.
- `python .github/eco/documents.py lire FOLDER DOCUMENT SECTION`: one section, by number or title.

A project's document wins over the generic one. Where it is silent, the generic one applies. Archives, drafts and meeting notes do not count, but say so when they disagree. List every contradiction in your answer, with what you chose: do not stop to ask.
Images and diagrams are not converted: say which ones matter and were not read.

Before you change a parser or any program that turns files into files, make sure its present results are kept: `python .github/eco/temoin.py noter`, after listing its commands and sample files in `.github/eco/temoins.json` (format: `python .github/eco/temoin.py`). After the change, `python .github/eco/temoin.py comparer` shows only what moved: old projects must not.

To check new results: run the program on a real log, then compare a few values with the specification by hand, field by field, including byte order, sign and scale.

## Waiting for a pipeline, a deployment, an export

Never look again and again. One command waits and prints only the result.

- GitLab: `python .github/eco/attendre_ci.py`, after `git push`. It waits for the pipeline of your last commit and shows only the failed jobs, one minute after the first failure. Give the terminal 30 minutes, and do not read its output meanwhile. It needs the variable `GITLAB_TOKEN`. If it says the pipeline is still running, run it again.
- GitHub: `gh run watch RUN --exit-status`, then `gh run view RUN --log-failed`.
- Anything else: a short loop in the terminal, with a pause and a time limit.

Before each push, run locally every check that the pipeline runs (see its file), so that one push fixes several faults. Never remove, skip or weaken a check to make it pass.

## Websites

- First look for an address that gives the data directly: an export, a JSON request made by the page, an API. Read the page source once to find it.
- Then write one short script: sign in, retry a page that fails, sign in again when the session ends, save the file, print a count.
- Use a browser only for what a script cannot do. From the terminal: `npx -y @playwright/cli --help`.
- Behind a company sign-in, never script nor ask for the password: `npx -y @playwright/cli -s=work open URL --headed --persistent`, ask the user to sign in once in that window, then use the same `-s=work` for every command.
- Read lists to the end: pages, filters, names that look alike, cancelled rows.
- Before you send a form again, check whether the first one was recorded.

## Several stages

Write the decisions and what remains in `.git/notes-eco.md`. Read it again after a summary of the conversation.
