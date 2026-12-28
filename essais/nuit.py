"""Essais de longue duree dans le vrai VS Code, avec un vrai compte Copilot. Depense de vrais credits, jamais plus que la limite.

  python nuit.py            prepare, verifie, puis enchaine les essais jusqu'a l'heure de fin
  creer un fichier STOP dans ce dossier, ou Ctrl+C : arret

Chaque demande des metiers est posee deux fois : dans un projet sans la boite a outils (« sans »), et dans un projet avec (« avec »).
ordres.json (relu a chaque essai) : {"limite": credits, "fin": "10:00", "series": [{"modele", "demandes", "de", "a", "bras"}]}
En plus, facultatif : "conversations": [{"modele", "de", "a", "bras", "part"}], les longues conversations de conversations.py, une fois les series finies.
"""
import ctypes, json, os, re, shutil, subprocess, sys, time, traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE / "depot" if (HERE / "depot").exists() else HERE.parent
sys.path[:0] = [str(ROOT / "simulation"), str(ROOT / "kit")]
import moteur, sessions  # noqa: E401
from demandes import TASKS, TEST
from essais_metiers import Bench, judge

SESSIONS = Path.home() / ".copilot/session-state"
MODELS = {"haiku": ("Haiku", ["claude-haiku-5.5", "Claude Haiku 5.5 (copilot)"]), "sonnet": ("Sonnet", ["claude-sonnet-5.5", "Claude Sonnet 5.5 (copilot)"]), "auto": ("Auto", [])}
CODE = shutil.which("code") or str(Path.home() / "AppData/Local/Programs/Microsoft VS Code/bin/code.cmd")
RESULTS, ORDERS = HERE / "resultats.jsonl", HERE / "ordres.json"
VERSION = 6


def say(text):
    line = f"{time.strftime('%H:%M:%S')}  {text}"
    print(line, flush=True)
    with open(HERE / "journal.txt", "a", encoding="utf-8") as file:
        file.write(line + "\n")


def awake():
    """Empeche la mise en veille tant que ce programme tourne. Aucun reglage de Windows n'est change."""
    if os.name == "nt":
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x1 | 0x2)


class Room(Bench):
    """Un projet garde d'un essai a l'autre, ouvert dans sa propre fenetre VS Code."""

    def __init__(self, base, name, server, kit):
        self.kit, self.old, self.real, self.server, self.folder = kit, False, "", server, base / name
        self.seed_file, mark = base / f"graine-{name}.txt", base / f"depart-{name}.txt"
        if not mark.exists():
            say(f"Je cree le projet « {name} »...")
            shutil.rmtree(self.folder, ignore_errors=True)
            moteur.company(self.folder, kit)
            self.seed_file.write_text("1", encoding="utf-8")
            if kit:
                config = json.loads((self.folder / ".github/eco/config.json").read_text(encoding="utf-8-sig"))
                config["tests"] = [{"paths": ["metier"], "command": TEST}]
                (self.folder / ".github/eco/config.json").write_text(json.dumps(config), encoding="utf-8")
            (self.folder / ".vscode").mkdir(exist_ok=True)
            names = list(moteur.MCP) if kit else [server] if server else []
            servers = {s: {"type": "stdio", "command": sys.executable, "args": ["-X", "utf8", str(ROOT / "simulation/serveur.py"), s, "@" + str(self.seed_file)]} for s in names}
            (self.folder / ".vscode/mcp.json").write_text(json.dumps({"servers": servers}, indent=1), encoding="utf-8")
            hub = self.folder / ".github/agents"
            hub.mkdir(parents=True, exist_ok=True)
            for label, ids in MODELS.values():
                line = f"model: {json.dumps(ids)}\n" if ids else ""
                if kit:
                    for old, new in (("eco", "Eco"), ("donnees", "Donnees")):
                        text = (hub / f"{old}.agent.md").read_text(encoding="utf-8")
                        (hub / f"{old}-{label.lower()}.agent.md").write_text(re.sub(r"\nname: .*\n", f"\nname: {new}{label}\n{line}", text, count=1), encoding="utf-8")
                else:
                    (hub / f"normal-{label.lower()}.agent.md").write_text(f"---\nname: Normal{label}\ndescription: Copilot sans boite a outils\n{line}---\n\nWork on the request.\n", encoding="utf-8")
            self.git("add", "-A")
            self.git("commit", "-qm", "essais")
            mark.write_text(self.git("rev-parse", "HEAD").stdout.strip(), encoding="utf-8")
        self.starts = {"": mark.read_text(encoding="utf-8").strip()}
        self.last = ""
        trials = [t for t in sorted((ROOT / "variantes").glob("*")) if t.is_dir()] if kit else []  # versions candidates de la boite a outils
        note = base / ("departs-" + "-".join(t.name for t in trials) + ".json")
        if trials and not note.exists():
            self.git("reset", "-q", "--hard", self.starts[""])
            for trial in trials:  # tous les agents sont presents dans toutes les versions : VS Code met du temps a voir un nouveau fichier
                for old, new in (("eco", "Eco"), ("donnees", "Donnees")):
                    text = (trial / f"{old}.agent.md").read_text(encoding="utf-8")
                    for label, ids in MODELS.values():
                        line = f"model: {json.dumps(ids)}\n" if ids else ""
                        (self.folder / f".github/agents/{old}-{trial.name}-{label.lower()}.agent.md").write_text(re.sub(r"\nname: .*\n", f"\nname: {new}{trial.name.upper()}{label}\n{line}", text, count=1), encoding="utf-8")
            self.git("add", "-A")
            self.git("commit", "-qm", "agents")
            starts = {"": self.git("rev-parse", "HEAD").stdout.strip()}
            for trial in trials:
                self.git("reset", "-q", "--hard", starts[""])
                rules = self.folder / ".github/copilot-instructions.md"
                rules.write_text(re.sub(r"<!-- eco -->.*?<!-- fin eco -->\n", lambda m: (trial / "regles.md").read_text(encoding="utf-8"), rules.read_text(encoding="utf-8"), flags=re.S), encoding="utf-8")
                for tool in trial.glob("*.py"):
                    shutil.copy(tool, self.folder / ".github/eco")
                self.git("add", "-A")
                self.git("commit", "-qm", trial.name)
                starts[trial.name] = self.git("rev-parse", "HEAD").stdout.strip()
            note.write_text(json.dumps(starts), encoding="utf-8")
            self.last = None
        if trials:
            self.starts = json.loads(note.read_text(encoding="utf-8"))

    def ask(self, name, seed, model, trial=""):
        """Pose la demande dans VS Code, attend la fin, controle la reponse."""
        self.git("reset", "-q", "--hard", self.starts[trial])
        self.git("clean", "-fdq")
        task = TASKS[name](seed, self.folder, False)
        self.seed_file.write_text(str(task.seed), encoding="utf-8")
        self.put(task.files)
        if hasattr(task, "later"):
            self.put(task.later)
        label = MODELS[model][0]
        agent = ("Donnees" if task.agent == "donnees" else "Eco") + trial.upper() + label if self.kit else "Normal" + label
        subprocess.run([CODE, str(self.folder)], capture_output=True, timeout=120)
        time.sleep(35 if not getattr(self, "opened", False) else 6 if trial == self.last else 10 if self.last is not None else 60)
        self.opened, self.last, begin = True, trial, time.time()
        subprocess.run([CODE, "chat", "-r", "-m", agent, task.question], cwd=self.folder, capture_output=True, timeout=120)
        path, state = self.wait(begin)
        row = {"demande": name, "graine": seed, "bras": (trial or "avec") if self.kit else "sans", "modele": model, "heure": time.strftime("%Y-%m-%d %H:%M", time.localtime(begin)), "duree": round(time.time() - begin), "etat": state, "version": VERSION}
        if not path:
            return {**row, "defauts": [state], "credits": 0, "appels": []}
        items = events(path)
        said = "\n".join(str(e["data"].get("content") or "") for e in items if e.get("type") == "assistant.message" and not e.get("agentId"))
        read = sessions.read_session(path) or {"credits": 0, "detail": [], "modeles": ""}
        try:
            wrong = judge(task, said)
        except Exception as exc:
            wrong = [f"controle impossible : {type(exc).__name__} {exc}"]
        tools = next((len(e["data"].get("tools") or []) for e in items if e.get("type") == "session.tool_baseline"), 0)
        used = next((e["data"].get("agentDisplayName") for e in items if e.get("type") == "subagent.selected"), "")
        row["agent"] = used
        if used != agent:
            row["etat"] = state = "agent non pris"  # VS Code n'avait pas encore lu les agents : essai a refaire
        return {**row, "defauts": wrong if state == "fini" else [state, *wrong], "credits": read["credits"], "vrai_modele": read["modeles"], "outils": tools, "session": path.parent.name,
                "appels": [[c["lus"], c["cache"], c["ecrits"], round(c["credits"], 4)] for c in read["detail"]],
                "gestes": [str(e["data"].get("toolName")) for e in items if e.get("type") == "tool.execution_start"], "reponse": said[-600:],
                "autorisations": sum(e.get("type") == "permission.requested" for e in items)}

    def wait(self, begin, limit=900):
        """La conversation nee apres `begin` dans ce projet, une fois l'agent vraiment arrete."""
        mine, told = None, False
        while time.time() - begin < limit:
            time.sleep(4)
            for path in SESSIONS.glob("*/events.jsonl"):
                if mine is None and path.stat().st_mtime > begin and str(self.folder).lower() in json.dumps(events(path)[:1], ensure_ascii=False).replace("\\\\", "\\").lower():
                    mine = path
            if mine is None:
                if time.time() - begin > 90 and not told:
                    told = True
                    say("   ... VS Code n'a encore rien envoye. Une fenetre attend peut-etre un clic (dossier a approuver, agent, connexion).")
                if time.time() - begin > 240:
                    return None, "aucune conversation"
                continue
            quiet, seen = time.time() - mine.stat().st_mtime, events(mine)
            ids = lambda kind: {(e.get("data") or {}).get("toolCallId") for e in seen if e.get("type") == kind}
            open_ = ids("tool.execution_start") - ids("tool.execution_complete")
            requests = {e["data"].get("requestId") for e in seen if e.get("type") == "permission.requested"} - {e["data"].get("requestId") for e in seen if e.get("type") == "permission.completed"}
            if requests and quiet > 20 and not told:
                told = True
                say("   ... Copilot attend une autorisation dans VS Code : choisir « Tout autoriser » (Bypass Approvals) sous la zone de texte.")
            if requests and quiet > 300:
                return mine, "bloque sur une autorisation"
            last = next((e for e in reversed(seen) if e.get("type") == "assistant.message"), None)
            if quiet > 15 and last and not open_ and not requests and not last["data"].get("toolRequests") and seen[-1].get("type") not in ("assistant.turn_start", "hook.start"):
                return mine, "fini"
            if any(e.get("type") == "session.error" for e in seen[-3:]) and quiet > 45:
                return mine, "erreur : " + str(next(e["data"].get("message") for e in reversed(seen) if e.get("type") == "session.error"))[:200]
        return mine, "trop long"


def events(path):
    out = []
    with open(path, encoding="utf-8", errors="replace") as file:
        for line in file:
            try:
                out.append(json.loads(line))
            except ValueError:
                pass
    return [e for e in out if isinstance(e, dict)]


def rows():
    return [json.loads(x) for x in RESULTS.read_text(encoding="utf-8").splitlines() if x.strip()] if RESULTS.exists() else []


def orders():
    try:
        return json.loads(ORDERS.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {"limite": 0, "fin": "", "series": []}


def talks():
    path = HERE / "conversations.jsonl"
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()] if path.exists() else []


def next_talk(order, tried):
    """La conversation suivante, pas encore finie (14 tours), essayee deux fois au plus."""
    ended = {(r["modele"], r["graine"], r["bras"], r.get("part")) for r in talks() if r["tour"] == 14}
    for c in order.get("conversations", []):
        for seed in range(c["de"], c["a"] + 1):
            sides = c.get("bras") or ["sans", "avec", "resume"]
            for side in sides[seed % len(sides):] + sides[:seed % len(sides)]:
                key = (c["modele"], seed, side, c.get("part", 0.15))
                if key not in ended and tried.count(key) < 2:
                    return key
    return None


def todo(order, done):
    """L'essai suivant : un « sans » et un « avec » pour chaque cas, dans un ordre qui alterne."""
    made = {(r["modele"], r["demande"], r["graine"], r["bras"]) for r in done if r["etat"] in ("fini", "trop long")}
    tried = [(r["modele"], r["demande"], r["graine"], r["bras"]) for r in done]
    for s in order["series"]:
        for seed in range(s["de"], s["a"] + 1):
            for i, name in enumerate(s.get("demandes") or TASKS):
                arms = s.get("bras") or ["sans", "avec"]
                arms = arms if (seed + i) % 2 else arms[::-1]
                for arm in arms:
                    key = (s["modele"], name, seed, arm)
                    if key not in made and tried.count(key) < 3:
                        return key
    return None


def main():
    awake()
    if not Path(CODE).exists():
        sys.exit("VS Code est introuvable.")
    base = HERE / "projets"
    base.mkdir(exist_ok=True)
    rooms = {("sans", s): Room(base, "sans-" + s if s else "sans", s, False) for s in (None, *moteur.MCP)}
    rooms["avec", None] = Room(base, "avec", None, True)

    def go(model, name, seed, arm):
        server = TASKS[name].server if arm == "sans" else None
        try:
            row = rooms["sans" if arm == "sans" else "avec", server].ask(name, seed, model, "" if arm in ("sans", "avec") else arm)
        except Exception as exc:
            traceback.print_exc()
            row = {"demande": name, "graine": seed, "bras": arm, "modele": model, "etat": f"panne : {type(exc).__name__} {exc}"[:300], "defauts": ["panne"], "credits": 0, "appels": [], "version": VERSION}
        with open(RESULTS, "a", encoding="utf-8") as file:
            file.write(json.dumps(row, ensure_ascii=False) + "\n")
        say(f"{name:<16}{arm:<5} {model:<7}{'juste ' if not row['defauts'] else 'RATE  '} {row['credits']:.3f} credit  {row.get('outils', 0)} outils  {len(row['appels'])} appels  {row.get('duree', 0)} s  {row.get('vrai_modele', '')}  {'; '.join(row['defauts'])[:140]}")
        return row

    first = [("Journal", "sans"), ("CompterTickets", "sans"), ("LireWiki", "sans"), ("CauseEchec", "sans"), ("ParametreSites", "avec")]
    ready = HERE / "pret.txt"
    if not ready.exists():
        say("Verification : cinq petits essais. RESTEZ DEVANT L'ECRAN, VS Code va demander d'approuver des dossiers et des serveurs.")
        for name, arm in first:
            for attempt in range(3):
                if go("haiku", name, 700, arm)["etat"] == "fini":
                    break
                say("   Je recommence cet essai.")
        done = [r for r in rows() if r["graine"] == 700 and r["etat"] == "fini"]
        say(f"Verification finie : {len({r['demande'] for r in done})} sur 5. Modeles vus : {', '.join(sorted({r.get('vrai_modele', '') for r in done}))}")
        ready.write_text("oui", encoding="utf-8")
        say("Laissez cette fenetre et VS Code ouverts. Claude lit les resultats et prend la suite.")
    failures, waiting, pause, tried = 0, False, 0, []
    while True:
        if (HERE / "STOP").exists():
            return say("Arret demande.")
        if (HERE / "maj.zip").exists():
            sys.exit(42)
        order, done = orders(), rows()
        now = time.strftime("%H:%M")
        if order.get("fin") and order["fin"] <= now < "20:00":
            return say("Heure de fin atteinte.")
        spent = sum(r["credits"] for r in done) + sum(r["credits"] for r in talks())
        job = todo(order, done) if spent < order["limite"] and failures < 6 else None
        talk = next_talk(order, tried) if not job and spent < order["limite"] and shutil.which("copilot") else None
        if talk:
            waiting = False
            tried.append(talk)
            say(f"Conversation longue : {talk[0]}, {talk[1]}, {talk[2]}.")
            with open(HERE / "journal.txt", "a", encoding="utf-8") as log:
                subprocess.run([sys.executable, "-X", "utf8", str(HERE / "conversations.py"), "--modele", talk[0], "--debut", str(talk[1]), "--bras", talk[2], "--part", str(talk[3]), "--max-credits", str(order["limite"] - spent)], stdout=log, stderr=log)
            continue
        if not job:
            if not waiting:
                say(f"En attente. {len(done)} essais, {spent:.1f} credits sur {order['limite']}.")
            waiting = True
            time.sleep(20)
            if failures >= 6 and ORDERS.stat().st_mtime > pause:
                failures = 0
            continue
        waiting = False
        row = go(*job)
        failures = failures + 1 if row["etat"] not in ("fini", "trop long") else 0
        if re.search(r"quota|limit reached|usage limit|out of (ai )?credits|exceeded", row["etat"], re.I):
            say("Copilot dit que le credit de l'offre est epuise.")
            failures = 6
        if failures == 6:
            pause = time.time()
            say("Six essais de suite n'ont pas abouti : pause, jusqu'au prochain changement de ordres.json.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        say("Arret demande.")
    except Exception:
        with open(HERE / "journal.txt", "a", encoding="utf-8") as file:
            file.write(traceback.format_exc())
        raise
