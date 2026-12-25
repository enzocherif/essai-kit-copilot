"""Suite d'essais dans le vrai VS Code : vrai serveur MCP distant (Microsoft Learn), Haiku, agent specialise contre Eco.

Utilise essai-simple-N et essai-complexe-N, deja approuves. Quelques credits Copilot. Resultat : resultat-suite.txt

  python essai_suite.py                 la demande complexe avec Eco, deux fois
  python essai_suite.py learn haiku     seulement ceux-la : learn-normal, learn, haiku, python, eco, eco2
"""
import json, shutil, subprocess, sys, time

wanted = [a for a in sys.argv[1:] if not a.startswith("-")]
sys.argv = [sys.argv[0], "--refaire"]
import essai_vscode as E
import essai_mcp as M

URL = "https://learn.microsoft.com/api/mcp"
LEARN = ("D'après la documentation Microsoft (serveur MCP learn, pas ta mémoire), quels sont le délai d'exécution par défaut et le délai maximal d'une fonction Azure "
         "sur le plan Consumption, puis sur le plan Flex Consumption ? Donne le lien de la page.")
TASK, VERIFY = E.ASKS[1][1], E.ASKS[1][2]
TOOL = ".github/eco/mcp_econome.py"


def send(project, agent, ask):
    code = shutil.which("code")
    subprocess.run([code, "-n", str(project)])
    time.sleep(30)
    begin = time.time()
    subprocess.run([code, "chat", "-r", "-m", agent, ask], cwd=project)
    log = E.wait_for_copilot(begin)
    E.say(f"Conversation : {log}")
    if log:
        M.summary(log)
        E.say("Modeles : " + ", ".join(sorted({str((e["data"].get("usage") or {}).get("model")) for e in E.events(log) if e.get("type") == "session.usage_record"})))


def learn(folder, agent):
    project = E.new_project(folder)
    (project / ".vscode").mkdir(exist_ok=True)
    server = {"type": "http", "url": URL}
    if agent == "Eco":
        server = {"type": "stdio", "command": sys.executable, "args": [TOOL, "filtre", "--outils", "microsoft_docs_search,microsoft_docs_fetch", "--max", "4000", "--url", URL]}
        subprocess.run([sys.executable, "-X", "utf8", TOOL, "brancher", "learn", "--outils", "microsoft_docs_search,microsoft_docs_fetch"], cwd=project)
    (project / ".vscode/mcp.json").write_text(json.dumps({"servers": {"learn": server}}, indent=2), encoding="utf-8")
    E.say(E.run([sys.executable, "-X", "utf8", TOOL, "mesurer"], cwd=project)[1].splitlines()[0])
    send(project, agent, LEARN)


def coding(folder, agent, model=None):
    project = E.new_project(folder)
    if model:
        file = project / f".github/agents/{agent.lower()}.agent.md"
        file.write_text(file.read_text(encoding="utf-8").replace("\ntools:", f"\nmodel: {model}\ntools:", 1), encoding="utf-8")
    send(project, agent, TASK)
    checker = E.HERE / "v6-verif.py"
    checker.write_text("import sys; sys.path.insert(0, '.')\ndef ok(n, c): print(('OK   ' if c else 'RATE '), n)\ntry:\n    exec(" + repr(VERIFY) + ")\nexcept Exception as e: print('RATE  erreur', type(e).__name__, e)\n", encoding="utf-8")
    E.say(E.run([sys.executable, "-X", "utf8", str(checker)], cwd=project)[1])
    E.say("Tests du projet : " + E.run([sys.executable, "-m", "unittest", "-q"], cwd=project)[1].splitlines()[-1])
    E.say(E.run(["git", "-C", str(project), "status", "--short"])[1])


TRIALS = {
    "learn-normal": lambda: learn("simple", "agent"),
    "learn": lambda: learn("complexe", "Eco"),
    "haiku": lambda: coding("simple", "Eco", "['claude-haiku-5.5', 'Claude Haiku 5.5 (copilot)']"),
    "python": lambda: coding("complexe", "Python"),
    "eco": lambda: coding("simple", "Eco"),
    "eco2": lambda: coding("complexe", "Eco"),
}

if __name__ == "__main__":
    E.out = open(E.HERE / "resultat-suite.txt", "w", encoding="utf-8")
    try:
        for name in wanted or ("eco", "eco2"):
            E.say(f"\n##### {name}")
            TRIALS[name]()
        E.say("TERMINE")
    except BaseException as exc:
        E.say(f"ARRET : {type(exc).__name__}: {exc}")
        raise
