"""The right commands for a long task, on THIS computer and for THIS project. Prints a few lines, so it costs little.

  python .github/eco/guide.py documents    Word, PDF, Excel, folders of specifications
  python .github/eco/guide.py data         large logs, CSV, JSON, exports
  python .github/eco/guide.py pipeline     wait for a pipeline, a deployment, an export
  python .github/eco/guide.py website      read or fill in websites
  python .github/eco/guide.py parser       change a program that turns files into files
  python .github/eco/guide.py pc           ce que ce PC sait faire, et quoi installer (en francais, pour vous)

It only looks at which programs are installed. It never installs, sends or changes anything.
"""
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
WINDOWS = os.name == "nt"
UNKNOWN = "If much of the real data comes out as unknown, rejected or empty, suspect your reading of the rules first, not the data. Take the most frequent unknown item and look it up in every document, the general one included."
CLI = "@playwright/cli@0.1.27"  # version essayee
CI_FILES = {"gitlab": [".gitlab-ci.yml"], "github": [".github/workflows"], "azure": ["azure-pipelines.yml", "azure-pipelines.yaml", ".azure-pipelines", ".azuredevops"], "jenkins": ["Jenkinsfile"]}
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True


def has(program):
    """Le programme demarre vraiment : sous Windows, un raccourci vers le Store ne compte pas."""
    return "WindowsApps" not in (shutil.which(program) or "WindowsApps") or program in ("wsl", "winget") and bool(shutil.which(program))


def module(name):
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError):
        return False


def python():
    return next((c for n, c in (("python", "python"), ("py", "py -3"), ("python3", "python3")) if has(n)), "python") if WINDOWS else "python3" if has("python3") else "python"


def browser():
    """Le navigateur que Playwright peut ouvrir sans rien telecharger : « msedge », « chrome », ou rien."""
    if WINDOWS:
        bases = [os.environ.get(x) for x in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA")]
        places = {"msedge": ["Microsoft/Edge/Application/msedge.exe"], "chrome": ["Google/Chrome/Application/chrome.exe"]}
        return next((n for n, tails in places.items() for b in bases if b for t in tails if (Path(b) / t).exists()), "")
    if sys.platform == "darwin":
        return next((n for n, a in (("chrome", "Google Chrome"), ("msedge", "Microsoft Edge")) if Path(f"/Applications/{a}.app").exists()), "")
    return "chrome" if shutil.which("google-chrome") or shutil.which("google-chrome-stable") else "msedge" if shutil.which("microsoft-edge") else ""


def root():
    done = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
    return Path(done.stdout.strip()) if done.returncode == 0 and done.stdout.strip() else Path.cwd()


def service(project):
    """(service des pipelines, son fichier dans le projet, est-il pret sur ce PC, ce qu'il manque)."""
    import attendre_ci as ci
    said = ci.settings(project).get("service")
    remote = subprocess.run(["git", "-C", str(project), "config", "--get", "remote.origin.url"], capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL).stdout.strip()
    files = {name: next((f for f in names if (project / f).exists()), "") for name, names in CI_FILES.items()}
    url, where = ci.parse(remote)
    name = said if said in CI_FILES else ci.recognize(url, where, project) if url else ""
    if said not in CI_FILES and (not name or name == "github" and not files["github"]):  # le code est ici, les pipelines ailleurs
        name = next((n for n in ("azure", "jenkins") if files[n]), "")
    env = lambda *names: all(os.environ.get(n, "").strip() for n in names)
    lacks = []
    hosted = name in ci.HOSTS and url and (name == ci.recognize(url, where, project))
    if hosted and not ci.trusted(name, url):
        lacks.append(f"la variable {ci.HOSTS[name][0]}={ci.host_of(url)}, si c'est bien le serveur de votre entreprise")
    own = name == "github" and hosted and not re.fullmatch(ci.HOSTS["github"][1], ci.host_of(url))
    if name == "gitlab" and not env("GITLAB_TOKEN"):
        lacks.append("la variable GITLAB_TOKEN : un jeton GitLab limite au droit read_api")
    elif name == "github" and not (has("gh") or any(map(env, ("GH_ENTERPRISE_TOKEN", "GITHUB_ENTERPRISE_TOKEN") if own else ("GITHUB_TOKEN", "GH_TOKEN")))):
        lacks.append(f"le programme gh (puis « gh auth login »), ou la variable {'GH_ENTERPRISE_TOKEN' if own else 'GITHUB_TOKEN'} avec un jeton qui lit les Actions")
    elif name == "azure" and not (env("AZURE_DEVOPS_EXT_PAT") or has("az")):
        lacks.append("le programme az (puis « az login »), ou la variable AZURE_DEVOPS_EXT_PAT avec un jeton limite a Build, lecture")
    elif name == "jenkins" and not env("JENKINS_URL", "JENKINS_USER", "JENKINS_TOKEN"):
        lacks.append("les variables JENKINS_URL, JENKINS_USER et JENKINS_TOKEN")
    if not said and (name == "jenkins" or name == "azure" and not hosted):
        lacks.append(f'dans .github/eco/config.json, la ligne "ci": {{"service": "{name}", "project": "{"ORGANISATION/PROJET" if name == "azure" else "DOSSIER/TRAVAIL"}"}}')
    return name, files.get(name, ""), not lacks, ", et ".join(lacks)


def documents(project):
    py = python()
    pdf = "" if module("pdfplumber") else f"\n\nPDF files cannot be read on this computer yet. If you need one, ask the user to run `{py} -m pip install pdfplumber`, and meanwhile work with the Word, Excel and text files."
    return f"""Never open these files directly.

- `{py} .github/eco/documents.py preparer FOLDER` once: converts everything to text, subfolders included, and lists the size of each document.
- `{py} .github/eco/documents.py comparer FOLDER A B`: what changed from A to B, table by table. A and B are two documents or two subfolders, for example `generic` and `project/documents`.
  It covers every table, so do not read the documents in full afterwards. Read one section when a line of the list is not clear, and the general rules once.
- `{py} .github/eco/documents.py chercher FOLDER WORDS`: the lines that contain every word, with their document and section.
- `{py} .github/eco/documents.py lire FOLDER DOCUMENT SECTION`: one section, by number or title.

The comparison starts with the sentences that say which document wins, when it finds some: follow them. Otherwise the project's document completes the generic one: it wins where it speaks, and what it does not mention is NOT unknown, the generic definition applies. Archives, drafts and meeting notes do not count, but say so when they disagree. List every contradiction in your answer, with what you chose: do not stop to ask.
Images and diagrams are not converted: say which ones matter and were not read.{pdf}"""


def data(project):
    py = python()
    return f"""Never open a large file directly. In this order:

1. `{py} .github/eco/apercu.py FILE`: format, columns, ranges, most frequent messages, and what looks wrong, with line numbers. Works for logs, CSV, JSON, XML, Excel, compressed files, and a whole FOLDER. Add `--colonne NAME` for one column, `--sans-valeurs` when the content is confidential.
2. If that answers the question, stop there. Otherwise write one short script that gives the whole answer and ends with a line of counts: read, kept, rejected.
3. Read a few lines around a line number only when you need the context.

A remark of the overview is a line to look at, not a proven error: check it before you report it.
{UNKNOWN}"""


def pipeline(project):
    py = python()
    name, file, ready, lacks = service(project)
    label = {"gitlab": "GitLab", "github": "GitHub", "azure": "Azure DevOps", "jenkins": "Jenkins"}.get(name, "")
    if not name:
        wait = "No known pipeline service here. Wait with one short loop in the terminal, with a pause and a time limit, that prints only the final result."
    else:
        wait = f"""`{py} .github/eco/attendre_ci.py`, after `git push`. It waits for the {label} pipelines of your last commit and shows only what failed, one minute after the first failure. Give the terminal 30 minutes, and do not read its output meanwhile. If it says a pipeline is still running, run it again."""
        if not ready:
            wait = f"""This computer is not ready to wait for {label}. Tell the user, in their language, what is missing: {lacks}. Never ask them to paste a token in the chat.
Until then, do not watch the pipeline: finish the work, push, and ask the user to tell you the result.
Once it is ready: {wait}"""
    check = f"Before each push, run locally every check that the pipeline runs{f' (see `{file}`)' if file else ''}, so that one push fixes several faults."
    red = "\nPipeline already red, or a blocked merge request? Run the same command first, before any change: it shows what failed. Do not query the service by hand.\n" if name else ""
    return f"""Never look again and again. One command waits and prints only the result.

{wait}
{red}
For a deployment or an export: one short loop in the terminal, with a pause and a time limit.

{check} Never remove, skip or weaken a check to make it pass."""


def website(project):
    py, name = python(), browser()
    npx = "npx.cmd" if WINDOWS else "npx"
    if has("npx") and name:
        drive = f"""- Use a browser only for what a script cannot do: `{npx} -y {CLI} open URL --browser={name}`, then `snapshot`, `click REF`, `fill REF TEXT`, `close`. All commands: `{npx} -y {CLI} --help`.
- Behind a company sign-in, never script nor ask for the password: `{npx} -y {CLI} -s=work open URL --browser={name} --headed --persistent`, ask the user to sign in once in that window, then use the same `-s=work` for every command."""
    elif module("playwright") and name:
        drive = f"""- Use a browser only for what a script cannot do: one Python script with Playwright, `launch_persistent_context(folder, channel="{name}", headless=False)`.
- Behind a company sign-in, never script nor ask for the password: open that window, wait until the user has signed in, then go on in the same script."""
    else:
        lacks = "Node.js" if name else "Node.js and Edge or Chrome"
        drive = f"""- No browser can be driven from this computer: {lacks} missing. Do what a script can do. If a step really needs a browser, give the user the exact page and what to click, or tell them that {lacks} would allow it."""
    return f"""- First look for an address that gives the data directly: an export, a JSON request made by the page, an API. Read the page source once to find it.
- Then write one short script: save the file, print a count, sign in again when the session ends. Retry only what reads.
{drive}
- If the organization has disabled MCP servers or browser tools, that is its decision: ask the user before you drive a browser on an internal site, and never look for a way round.
- Read lists to the end: pages, filters, names that look alike, cancelled rows.
- What creates, changes or sends something is never retried in a loop. Send ONE, then read the list back to learn what success looks like on this site. Then send the others, once each. After an unclear answer, read the list before you send again. At the end, compare the number of records with the number wanted."""


def parser(project):
    py = python()
    return f"""Before you change a parser or any program that turns files into files, make sure its present results are kept:

1. Before the change, once for each project that must not move (no need to read the tool):
   `{py} .github/eco/temoin.py noter --nom OLD --commande "PROGRAM --project OLD {{entree}} {{sortie}}" --entrees "logs/OLD/*"`
   PROGRAM is the project's own command; `{{entree}}` and `{{sortie}}` stay as they are.
2. Make the whole change, then build.
3. `{py} .github/eco/temoin.py comparer` after it: shows only what moved. The old projects must not.

To check the new project: run the program on one real file, look at the output with `{py} .github/eco/apercu.py OUTPUT`, then compare a few values with the specification by hand, field by field, including byte order, sign and scale. Once is enough: do not write a second parser to check the first.
{UNKNOWN}
When the user only asks to run the program, run it and give its counts. If an unusual share is unknown or rejected, say so first."""


def notes():
    """Dans .git, donc jamais dans un commit. Dans un worktree ou un sous-module, .git n'est pas un dossier."""
    done = subprocess.run(["git", "rev-parse", "--git-path", "notes-eco.md"], capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
    return done.stdout.strip() or ".git/notes-eco.md"


def company_rules():
    """Les regles de l'entreprise pour VS Code qui changent quelque chose ici. Lecture seule."""
    found = {}
    if WINDOWS:
        import winreg
        for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
            for name in ("ChatHooks", "ChatAllowManagedHooksOnly", "ChatAgentMode", "ChatStrictPluginOnlyCustomization", "ChatMCP"):
                try:
                    with winreg.OpenKey(hive, r"SOFTWARE\Policies\Microsoft\VSCode") as key:
                        found.setdefault(name, winreg.QueryValueEx(key, name)[0])
                except OSError:
                    pass
    off = lambda v: str(v).strip('"').lower() in ("0", "false", "none")
    out = []
    if off(found.get("ChatHooks", 1)) or "ChatAllowManagedHooksOnly" in found and not off(found["ChatAllowManagedHooksOnly"]):
        out.append((None, "votre entreprise bloque les hooks de VS Code", "le controle final ne tournera pas dans VS Code. Demander a l'informatique, ou lancer les tests a la main"))
    if off(found.get("ChatAgentMode", 1)):
        out.append((None, "votre entreprise bloque le mode agent de VS Code", "la boite a outils a besoin de ce mode : demander a l'informatique"))
    if off(found.get("ChatMCP", "all")):
        out.append((None, "votre entreprise bloque les serveurs MCP", "ne pas utiliser mcp_econome.py pour les appeler autrement"))
    return out


def computer(project):
    """[(True, False ou None, ce que ce PC sait faire, quoi faire sinon)], pour l'installation et le controle."""
    py = python()
    name, _, ready, lacks = service(project)
    label = {"gitlab": "GitLab", "github": "GitHub", "azure": "Azure DevOps", "jenkins": "Jenkins"}.get(name)
    nav, node = browser(), has("npx")
    out = [(True if module("pdfplumber") else None, "lire et comparer des PDF", f"seulement si vos specifications sont en PDF : {py} -m pip install pdfplumber"),
           (True if ready and label else None, f"attendre les pipelines {label} sans credit" if label else "attendre les pipelines", f"il manque {lacks}. Essai ensuite : {py} .github/eco/attendre_ci.py --verifier" if label else "aucun service reconnu dans ce projet (GitLab, GitHub, Azure DevOps, Jenkins)"),
           (True if nav and (node or module("playwright")) else None, f"piloter un navigateur ({nav})" if nav else "piloter un navigateur", "facultatif : installer " + ("Node.js" if nav else "Node.js, et Edge ou Chrome"))]
    return out + company_rules()


TOPICS = {f.__name__: f for f in (documents, data, pipeline, website, parser)}


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    topic = sys.argv[1].lower().strip() if len(sys.argv) == 2 else ""
    if topic == "pc":
        for ok, text, advice in computer(root()):
            print(f"{'OK    ' if ok else 'A VOIR'} {text}" + ("" if ok else f"\n       -> {advice}"))
    elif topic in TOPICS:
        print(TOPICS[topic](root()))
    else:
        print(__doc__.strip())
        sys.exit(0 if not topic else 2)


if __name__ == "__main__":
    main()
