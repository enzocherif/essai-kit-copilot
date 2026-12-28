"""Fait travailler le vrai Copilot CLI, avec un faux modele, dans une fausse entreprise. Aucun credit, aucun compte.

  npm install -g @github/copilot
  python simulation/moteur.py             toutes les demandes, comparees a mesures.json (echoue si Copilot ou la boite a outils a change)
  python simulation/moteur.py --ecrire    remplace mesures.json
  python simulation/moteur.py wiki -v     une demande, en montrant chaque appel

Le vrai moteur decide ce qui part au modele : consignes, outils, fichiers lus, sous-agents, cache. Le faux modele suit un scenario ecrit d'avance :
ces mesures disent ce que coute une facon de travailler, pas si un modele aurait trouve la bonne reponse.
"""
import json, os, re, shutil, subprocess, sys, tempfile, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import faux_modele

ESHOP = "f75cb1d7f56b6a65dbe0eb578a3e8317a542d6bd"  # dotnet/eShop, licence MIT : une vraie application .NET de 22 Mo
CHARS = 3.89  # caracteres par token, regle sur les vraies conversations
PRICE = {"new": 12.5, "cached": 1, "out": 50}  # credits par million de tokens, Haiku 5.5 et GPT-6 Luna
PY = sys.executable
VERBOSE = "-v" in sys.argv


def run(args, **kw):
    return subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300, **kw)


# ---------------------------------------------------------------- l'entreprise

def company(folder, kit, old=False):
    """kit : installe la boite a outils. old : avec les agents de la v8.6 (sous-agents MCP), pour refaire les mesures de cette version."""
    source = Path(tempfile.gettempdir()) / f"eshop-{ESHOP[:8]}"
    if not source.exists():
        for args in (["init", "-q", str(source)], ["-C", str(source), "fetch", "-q", "--depth", "1", "https://github.com/dotnet/eShop", ESHOP], ["-C", str(source), "checkout", "-q", "FETCH_HEAD"]):
            subprocess.run(["git", *args], check=True)
    shutil.copytree(source, folder, ignore=shutil.ignore_patterns(".git", "img", ".github"))
    text = (ROOT / "essais/essai_vscode.py").read_text(encoding="utf-8")
    space = {"PY": "python", "shutil": shutil}
    exec(text[text.index("FILES = {"):text.index("ASKS = [")], space)
    for name, content in space["FILES"].items():
        if name not in ("README.md", "CONTRIBUTING.md"):
            (folder / name).parent.mkdir(parents=True, exist_ok=True)
            (folder / name).write_text(content, encoding="utf-8")
    (folder / "journaux").mkdir()
    with open(folder / "journaux/fms.log", "w", encoding="utf-8") as log:
        for i in range(40000):
            log.write(f"2026-12-{1 + i // 1500:02d} {i // 60 % 24:02d}:{i % 60:02d} {'ERROR' if i % 997 == 0 else 'INFO '} module={i % 23} vehicule=V{i % 310} message=position recue\n")
    (folder / "docs").mkdir(exist_ok=True)
    (folder / "docs/exploitation.md").write_text("# Exploitation\n\n" + "\n".join(f"## Procedure {i}\n\n" + "Verifier le service, relire le journal, puis prevenir l'equipe d'astreinte. " * 6 + "\n" for i in range(40)), encoding="utf-8")
    git = lambda *a: run(["git", "-C", str(folder), "-c", "user.name=essai", "-c", "user.email=essai@example.com", *a])
    git("init", "-q")
    if kit:
        (folder / ".github/eco").mkdir(parents=True)
        (folder / ".github/eco/config.json").write_text(json.dumps({"tests": [{"paths": ["boutique", "tests"], "command": "python -m unittest -q"}]}), encoding="utf-8")
        done = run([PY, "-X", "utf8", str(ROOT / "kit/installer.py"), str(folder)], env={**os.environ, "HOME": str(folder.parent), "USERPROFILE": str(folder.parent)})  # vos propres reglages Copilot ne changent pas
        assert (folder / ".github/agents/eco.agent.md").exists(), done.stdout + done.stderr
        if old:
            for agent in (HERE / "v86").glob("*.agent.md"):
                shutil.copy(agent, folder / ".github/agents")
        else:
            registry(folder, 1)
        for server, tools in MCP.items():
            done = run([PY, "-X", "utf8", ".github/eco/mcp_econome.py", "agent" if old else "brancher", server, "--outils", tools], cwd=folder)
            assert not done.returncode, done.stdout + done.stderr
    git("add", "-A")
    git("commit", "-qm", "depart")


def registry(folder, seed):
    """Le fichier mcp.json du projet, lu par la commande « appel »."""
    path = folder / ".vscode/mcp.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps({"servers": {s: {"command": PY, "args": [str(HERE / "serveur.py"), s, str(seed)]} for s in MCP}}), encoding="utf-8")


MCP = {"tickets": "lister_tickets,lire_ticket", "wiki": "chercher_pages,lire_page", "pipelines": "lister_executions,lire_journal"}


def servers(folder, names, kit):
    out = {}
    for name in names:
        command = [PY, str(HERE / "serveur.py"), name]
        if kit and name in MCP:
            command = [PY, "-X", "utf8", str(folder / ".github/eco/mcp_econome.py"), "filtre", "--outils", MCP[name], "--max", "4000", "--", *command]
        out[name] = {"type": "local", "command": command[0], "args": command[1:], "tools": ["*"]}
    return {"mcpServers": out}


# ---------------------------------------------------------------- les demandes

class Work:
    """Ce que fait le faux modele. Chaque etape : (tokens ecrits, texte, outils)."""

    def __init__(self, folder, kit):
        self.folder, self.kit = folder, kit
        self.shell = "powershell" if os.name == "nt" else "bash"

    def read(self, *names, lines=None):
        return [("view", {"path": str(self.folder / n), **({"view_range": lines} if lines else {})}) for n in names]

    def find(self, pattern, where="."):
        return [("grep", {"pattern": pattern, "paths": str(self.folder / where), "output_mode": "content", "-n": True})]

    def run(self, command):
        return [(self.shell, {"command": command, "description": "Verifier"})]

    def edit(self, name, old, new):
        return [("edit", {"path": str(self.folder / name), "old_str": old, "new_str": new})]

    def create(self, name, text):
        return [("create", {"path": str(self.folder / name), "file_text": text})]

    def delegate(self, server, question):
        return [("task", {"description": f"Lire {server}", "prompt": question, "agent_type": f"MCP {server}", "name": server})]

    def question(self):
        return [(170, "", self.find("OrderStatus", "src/Ordering.Domain")), (170, "", self.read("src/Ordering.Domain/AggregatesModel/OrderAggregate/Order.cs", "src/Ordering.API/Apis/OrdersApi.cs")), (600, "La commande passe par six etats. " * 12, [])]

    def correction(self):
        return [(170, "", self.find("page \\* ", ".")), (200, "", self.read("boutique/pages.py", "boutique/commandes.py", "web/pages.js", "tests/test_boutique.py", "CHANGELOG.md")),
                (1200, "", self.edit("boutique/pages.py", "debut = page * taille", "debut = (page - 1) * taille") + self.edit("boutique/commandes.py", "debut = page * TAILLE", "debut = (page - 1) * TAILLE")
                 + self.edit("web/pages.js", "const debut = page * taille;", "const debut = (page - 1) * taille;") + self.edit("CHANGELOG.md", "## A venir\n", "## A venir\n- Page 1 corrigee\n")),
                (150, "", self.run("python -m unittest -q; git status --short")), (300, "Corrige aux trois endroits. " * 5, [])]

    def fonction(self):
        body = "from .commandes import chiffre_affaires\n\n\ndef remise(client):\n    total = chiffre_affaires(client)\n    return 0 if total < 20000 else 5 if total < 30000 else 10\n"
        return [(380, "", self.read("boutique/commandes.py", "boutique/export.py", "tests/test_boutique.py", "CHANGELOG.md", "boutique/donnees.py", "boutique/__init__.py")),
                (440, "", self.read("boutique/pages.py", "boutique/produits.py") + self.find("lister\\(|vers_csv|chiffre_affaires", "boutique")), (2400, "", self.create("boutique/remises.py", body)
                 + self.edit("boutique/export.py", '("prix", "total")', '("prix", "total", "net")') + self.edit("CHANGELOG.md", "## A venir\n", "## A venir\n- Remise par client\n")),
                (800, "", self.edit("tests/test_boutique.py", "    def test_euros(self):", "    def test_remise(self):\n        from boutique.remises import remise\n        self.assertEqual(remise(\"C0\"), 5)\n\n    def test_euros(self):")),
                (150, "", self.run("python -m unittest -q; git status --short")), (700, "Remise ajoutee, avec son test. " * 8, [])]

    def dotnet(self):
        api = "src/Ordering.API/Apis/OrdersApi.cs"
        return [(200, "", self.find("CancelOrder", "src")), (250, "", self.read(api, "src/Ordering.API/Application/Commands/CancelOrderCommandHandler.cs", "src/Ordering.Domain/AggregatesModel/OrderAggregate/Order.cs")),
                (300, "", self.read("src/Ordering.Infrastructure/OrderingContext.cs", "src/Catalog.API/Apis/CatalogApi.cs") + self.find("ShipOrder", "tests")), (1800, "", self.create("src/Ordering.API/Application/Commands/CancelReason.cs", "namespace eShop.Ordering.API.Application.Commands;\n\npublic record CancelReason(string Text);\n")),
                (300, "", self.run("git status --short; git diff --stat")), (600, "Le motif d'annulation est ajoute. " * 9, [])]

    def test_rate(self):
        broken = self.edit("boutique/export.py", "centimes / 100", "centimes / 1000")
        repair = self.edit("boutique/export.py", "centimes / 1000", "centimes / 100")
        first = [(200, "", self.read("boutique/export.py", "tests/test_boutique.py")), (900, "", broken)]
        if self.kit:  # l'agent croit avoir fini : le controle final le renvoie corriger
            return first + [(200, "Format change.", []), (500, "", repair), (300, "Corrige apres l'echec du test.", [])]
        return first + [(150, "", self.run("python -m unittest -q")), (500, "", repair), (150, "", self.run("python -m unittest -q")), (300, "Corrige.", [])]

    def journal(self):
        if self.kit:
            script = "import collections;c=collections.Counter(l.split('module=')[1].split()[0] for l in open('journaux/fms.log',encoding='utf-8') if ' ERROR ' in l);print(c.most_common(5))"
            return [(150, "", self.run("Get-Item journaux/fms.log | Select-Object Length; Get-Content journaux/fms.log -TotalCount 3" if os.name == "nt" else "wc -c journaux/fms.log; head -3 journaux/fms.log")), (400, "", self.run(f'python -c "{script}"')), (300, "Les erreurs par module. " * 5, [])]
        return [(150, "", self.read("journaux/fms.log")), (200, "", self.find(" ERROR ", "journaux")), (200, "", self.read("journaux/fms.log", lines=[1, 180])), (200, "", self.read("journaux/fms.log", lines=[20000, 20180])), (500, "Les erreurs par module. " * 5, [])]

    def mcp(self, server, normal, question):
        if self.kit:
            return [(200, "", self.delegate(server, question)), WAIT, (300, "Voici la reponse. " * 8, [])]
        return [(150, "", calls) for calls in normal] + [(400, "Voici la reponse. " * 8, [])]

    def tickets(self):
        return self.mcp("tickets", [[("tickets-lister_tickets", {})], self.saved("B47"), [("tickets-lire_ticket", {"id": 94})]], "[D:sous-tickets] Quel ticket parle du capteur B47 ? Donne son numero, son auteur et la phrase exacte.")

    def wiki(self):
        return self.mcp("wiki", [[("wiki-chercher_pages", {"query": "delais paiement"})], [("wiki-lire_page", {"titre": "paiement"})]], "[D:sous-wiki] Quels sont les delais du module paiement ?")

    def pipeline(self):
        return self.mcp("pipelines", [[("pipelines-lister_executions", {})], [("pipelines-lire_journal", {"execution": 103})], self.saved("error")], "[D:sous-pipeline] Pourquoi l'execution 103 a-t-elle echoue ?")

    def saved(self, word):
        """Copilot range une longue reponse dans un fichier : le modele le fouille, comme dans les vraies conversations."""
        def step(last):
            path = re.search(r"([A-Za-z]:\\[^\s\"']+?\.txt|/[^\s\"']+?\.txt)", last)
            return [("grep", {"pattern": word, "paths": path[1], "output_mode": "content", "-n": True})] if path else self.find(word, "docs")
        return step

    def sous_tickets(self):
        return [(100, "", [("tickets-lister_tickets", {"champs": ["id", "auteur", "description"]})]), (100, "", [("tickets-search_saved_answer", {"ref": "r1", "query": "B47"})]), (200, "Ticket 94, Personne 3 : « Le capteur B47 est debranche depuis le 14 mars. »", [])]

    def sous_wiki(self):
        return [(100, "", [("wiki-chercher_pages", {"query": "delais paiement"})]), (100, "", [("wiki-lire_page", {"titre": "paiement"})]), (200, "Appel : 30 s, 120 s au plus. Reprise : 5 s, 60 s au plus.", [])]

    def sous_pipeline(self):
        return [(100, "", [("pipelines-lister_executions", {"etat": "echec"})]), (100, "", [("pipelines-lire_journal", {"execution": 103})]), (100, "", [("pipelines-search_saved_answer", {"ref": "r1", "query": "error"})]), (200, "CS0246 : le type RemiseClient est introuvable.", [])]

    def documentation(self):
        return [(170, "", self.find("Procedure 12", "docs")), (170, "", self.read("docs/exploitation.md")), (900, "", self.edit("docs/exploitation.md", "# Exploitation\n", "# Exploitation\n\nRevu en decembre 2026.\n")), (300, "Document mis a jour. " * 5, [])]


WAIT = "attendre le sous-agent"
TASKS = {  # nom : (question, serveurs MCP utiles, agent avec la boite a outils)
    "question": ("Quels sont les etats d'une commande ?", (), "eco"),
    "correction": ("La page 1 de la liste des produits ne montre pas les premiers produits. Corrige.", (), "eco"),
    "fonction": ("Ajoute une remise par client, avec son test et le journal des changements.", (), "eco"),
    "dotnet": ("Rends le motif d'annulation d'une commande obligatoire.", (), "eco"),
    "test_rate": ("Change le format des montants dans l'export.", (), "eco"),
    "documentation": ("Mets a jour le document d'exploitation.", (), "eco"),
    "journal": ("Quels modules ont le plus d'erreurs dans journaux/fms.log ?", (), "donnees"),
    "tickets": ("Quel ticket parle du capteur B47 ?", ("tickets",), "eco"),
    "wiki": ("Quels sont les delais du module paiement, d'apres le wiki ?", ("wiki",), "eco"),
    "pipeline": ("Pourquoi l'execution 103 a-t-elle echoue ?", ("pipelines",), "eco"),
}
# normal25 : peu d'outils charges. normal95 : tous ceux de VS Code. normal_mcp : trois serveurs MCP branches en permanence. Les trois existent, selon le poste.
SETTINGS = ("normal25", "normal95", "normal_mcp", "boite")
LONG = ("question", "correction", "fonction", "dotnet", "documentation")  # cinq demandes dans la meme conversation


# ---------------------------------------------------------------- les mesures

def content(message):
    c = message.get("content")
    return c if isinstance(c, str) else json.dumps(c or "", ensure_ascii=False)


def script(folder, kit):
    work = Work(folder, kit)

    def answer(request, number):
        messages = request["messages"]
        marks = [(i, m) for i, x in enumerate(messages) if x["role"] == "user" for m in re.findall(r"\[D:([\w-]+)\]", content(x))]
        if not marks:
            return {"text": "Fini.", "out": 20}
        start, name = marks[-1]
        steps = getattr(work, name.replace("-", "_"))()
        index = sum(m["role"] == "assistant" for m in messages[start:])
        last = next((content(m) for m in reversed(messages) if m["role"] == "tool"), "")
        if WAIT in steps:
            position = steps.index(WAIT)
            if index >= position:
                waiting = [m for m in messages[start:] if m["role"] == "assistant"][position:]
                found = re.search(r"agent_id[\"':\s]+([\w-]+)", " ".join(content(m) for m in messages[start:] if m["role"] == "tool"))
                if found and len(waiting) < 4 and "completed" not in last.lower() and re.search(r"background|running", last, re.I):
                    return {"tools": [("read_agent", {"agent_id": found[1], "wait": True, "timeout": 30})], "out": 60}
                index = position + 1
        if index >= len(steps):
            return {"text": "Fini.", "out": 20}
        out, text, tools = steps[index]
        return {"text": text, "tools": tools(last) if callable(tools) else tools, "out": out}
    return answer


def bill(calls):
    """Le calcul de Copilot : le debut deja envoye dans la meme conversation est relu du cache, le reste est nouveau."""
    seen, total, rows = {}, 0, []
    for c in calls:
        q = c["request"]
        parts = [json.dumps(q.get("tools") or [], ensure_ascii=False)] + [json.dumps(m, ensure_ascii=False) for m in q["messages"]]
        key = tuple(parts[:2] + [content(m)[:200] for m in q["messages"] if m["role"] == "user"][:2])
        before = seen.get(key) or next((v for k, v in reversed(seen.items()) if k[:2] == key[:2]), [])  # conversation resumee : les outils et les consignes restent dans le cache
        same = 0
        while same < min(len(before), len(parts)) and before[same] == parts[same]:
            same += 1
        seen[key] = parts
        size = [len(p) / CHARS for p in parts]
        cached, new, out = sum(size[:same]), sum(size[same:]), c["answer"].get("out", 20)
        cost = (cached * PRICE["cached"] + new * PRICE["new"] + out * PRICE["out"]) / 1e6
        total += cost
        rows.append({"outils": len(q.get("tools") or []), "catalogue": round(size[0]), "cache": round(cached), "nouveau": round(new), "ecrit": out, "credits": round(cost, 4)})
    return total, rows


def ask(names, setting, base):
    """Une conversation : les demandes `names`, dans l'ordre, avec un reglage."""
    kit = setting == "boite"
    folder = base / f"{setting}-{'-'.join(names)[:20]}"
    shutil.copytree(base / ("avec" if kit else "sans"), folder)
    run(["git", "-C", str(folder), "status"])
    home = base / f"home-{folder.name}"
    home.mkdir()
    (home / "config.json").write_text(json.dumps({"trustedFolders": [str(folder)], "banner": "never"}), encoding="utf-8")
    needed = list(MCP) if setting in ("boite", "normal_mcp") else [s for n in names for s in TASKS[n][1]] + (["vscode"] if setting == "normal95" else [])
    config = home / "mcp.json"
    config.write_text(json.dumps(servers(folder, needed, kit)), encoding="utf-8")
    server = faux_modele.Server(script(folder, kit))
    env = {**os.environ, "COPILOT_PROVIDER_BASE_URL": server.url, "COPILOT_MODEL": "gpt-5", "COPILOT_OFFLINE": "true", "COPILOT_HOME": str(home), "PYTHONUTF8": "1"}
    begin = time.time()
    for i, name in enumerate(names):
        args = [shutil.which("copilot"), "-p", f"[D:{name}] {TASKS[name][0]}", "--allow-all-tools", "--allow-all-paths", "--disable-builtin-mcps", "--additional-mcp-config", "@" + str(config)]
        args += (["--agent", TASKS[name][2]] if kit else []) + (["--continue"] if i else [])
        done = run(args, cwd=folder, env=env)
        if VERBOSE or done.returncode or "Warning" in done.stderr:
            print(done.stdout[-700:], done.stderr[-1500:], "code", done.returncode)
    server.shutdown()
    total, rows = bill(server.calls)
    if VERBOSE:
        for c, r in zip(server.calls, rows):
            last = c["request"]["messages"][-1]
            print("  ", r, "|", last["role"], len(content(last)), content(last)[:230].replace("\n", " "), "=>", [t[0] for t in c["answer"].get("tools", [])] or c["answer"].get("text", "")[:40])
    print(f"{'+'.join(names)[:40]:<42}{setting:<10}{len(rows):>3} appels  {rows[0]['outils'] if rows else 0:>3} outils  {total:.3f} credit  {time.time() - begin:.0f} s", flush=True)
    return {"demande": "longue" if len(names) > 1 else names[0], "reglage": setting, "credits": round(total, 4), "appels": rows, "projet": run(["git", "-C", str(folder), "status", "--short"]).stdout.split("\n")[:12]}


def main():
    wanted = [a for a in sys.argv[1:] if not a.startswith("-")]
    base = Path(tempfile.mkdtemp())
    company(base / "sans", False)
    company(base / "avec", True, old=True)
    version = run([shutil.which("copilot"), "--version"]).stdout.strip().splitlines()[0]
    print(version, flush=True)
    results = [ask((name,), setting, base) for name in wanted or TASKS for setting in SETTINGS]
    if wanted:
        return
    results += [ask(LONG, setting, base) for setting in SETTINGS]
    file = HERE / "mesures.json"
    if "--ecrire" in sys.argv:
        file.write_text(json.dumps({"copilot": version, "systeme": sys.platform, "mesures": results}, indent=1, ensure_ascii=False), encoding="utf-8")
    old = {(m["demande"], m["reglage"]): m["credits"] for m in json.loads(file.read_text(encoding="utf-8"))["mesures"]}
    wrong = [f"{m['demande']}, {m['reglage']} : {m['credits']:.3f} au lieu de {old[m['demande'], m['reglage']]:.3f}" for m in results if abs(m["credits"] / old[m["demande"], m["reglage"]] - 1) > 0.15]
    mine = {m["demande"]: m for m in results if m["reglage"] == "boite"}
    wrong += [f"{n} : {m['appels'][0]['outils']} outils envoyes par l'agent" for n, m in mine.items() if m["appels"][0]["outils"] > 16]
    if any("export.py" in line for line in mine["test_rate"]["projet"]):
        wrong.append("test_rate : le controle final n'a pas renvoye l'agent corriger")
    print("A REGARDER\n" + "\n".join(wrong) if wrong else "TOUT EST CONFORME aux mesures enregistrees.")
    sys.exit(bool(wrong))


if __name__ == "__main__":
    main()
