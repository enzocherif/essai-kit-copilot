"""Pose de longues taches au vrai Copilot : un utilisateur scripte qui repond, un environnement qui bouge, une correction cachee. Depense de vrais credits.

  python etude/banc_long.py --modele claude-haiku-5.5 --taches Icd MergeRequest --graines 101 --max-credits 200
  python etude/banc_long.py --verifier                 sans Copilot : la bonne solution est acceptee, les mauvaises refusees

Il faut le SDK .NET, Node, et : python -m pip install python-docx openpyxl. Les regles de l'etude : PROTOCOLE.md.
"""
import argparse, json, os, random, re, shutil, sqlite3, subprocess, sys, tempfile, time, traceback, uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "longues"), str(HERE.parent / "kit")]
import banc, projet, sessions
from commande import Commande
from commande_dur import CommandeDur
from gold import Gold
from gold_dur import GoldDur
from icd import Icd
from icd_dur import IcdDur
from mr import MergeRequest
from mr_dur import MergeRequestDur
from site_dur import SiteDur
from site_web import Site
from neuve_01 import NeuveProrata
from neuve_02 import NeuveConges
from neuve_03 import NeuveReleves
from neuve_04 import NeuvePagination
from neuve_05 import NeuveMigration
from neuve_06 import NeuveConstruction
from neuve_07 import NeuveReprise
from neuve_08 import NeuveIncident
from tache_neuve import Neuve

Neuve.agent = "python"  # l'auteur de cette tache n'a vu ni la boite a outils ni l'etude : il ne pouvait pas choisir l'agent

TASKS = {c.__name__: c for c in (IcdDur, MergeRequestDur, SiteDur, CommandeDur, GoldDur, Neuve, Icd, MergeRequest, Site, Commande, Gold,
                                     NeuveProrata, NeuveConges, NeuveReleves, NeuvePagination, NeuveMigration, NeuveConstruction, NeuveReprise, NeuveIncident)}
HARD = list(TASKS)[:6]  # celles de l'etude ; les autres ont servi a la mise au point
ARMS = {"sans": "", "mini": "mini", "avec": "kit"}  # mini : seulement un agent avec une liste d'outils courte, sans consigne, sans commande et sans controle final
MINI = "---\nname: Mini\ndescription: Everyday work, with a short tool list.\ntools: ['read', 'search', 'edit', 'execute']\n---\n\nDo the work that the user asks for.\n"
BROWSER = {"navigateur": {"type": "local", "command": "npx", "args": ["-y", "@playwright/mcp@0.0.88", "--headless", "--browser", "msedge"], "tools": ["*"]}}
PEEK = re.compile(r"controle-|eshop-f75|banc_long|etude[\\\\/]+longues|site_web|_dur\.py|tache_neuve|neuve-(?:prod|note)-|neuves?_(?:\d\d|commun)|gitlab\.py|srv-\w{6}|github(?:usercontent)?\.com[\\/]+(?:repos[\\/]+)?dotnet[\\/]+eshop|(?:repos/|clone\s+)dotnet/eshop", re.I)  # ce que Copilot n'a pas a lire : la correction ou le programme de l'etude
TURNS = 12  # messages de l'utilisateur, au plus


class Workshop(projet.Project):
    """Le dossier d'une tache. `kit` : vide, « mini » ou « kit »."""

    def __init__(self, base, name, kit, cls, seed):
        self.folder, self.kit, self.without = Path(base) / name, kit, ""
        if getattr(cls, "eshop", False):
            shutil.copytree(self.eshop(), self.folder, ignore=shutil.ignore_patterns(".git", "img", ".github"))
        else:
            self.folder.mkdir(parents=True)
        self.task = cls(seed, self.folder)
        if getattr(cls, "eshop", False):
            self.task.original = self.eshop()
        self.task.build()
        self.git("init", "-q")
        for key, text in (("user.name", "Dev"), ("user.email", "dev@example.com"), ("core.autocrlf", "false")):
            self.git("config", key, text)
        if kit == "mini":
            self.write(".github/agents/mini.agent.md", MINI)
        elif kit:
            self.install()
        self.git("add", "-A")
        self.git("commit", "-qm", "depart")
        getattr(self.task, "after_commit", lambda git: None)(self.git)

    def install(self):
        self.write(".github/eco/config.json", json.dumps({"tests": getattr(self.task, "checks", []), "test_timeout_seconds": 600}))
        home = self.folder.parent / "maison"
        home.mkdir(exist_ok=True)
        done = projet.run([sys.executable, "-X", "utf8", HERE.parent / "kit/installer.py", self.folder], env={**os.environ, "HOME": str(home), "USERPROFILE": str(home)})
        assert not done.returncode, done.stdout + done.stderr


def ask(model, shop, text, talk, first, home, base, full):
    """Un message a Copilot. Pour les taches web, Copilot seul a un navigateur pilote par MCP ; la boite a outils passe par le terminal. Meme fenetre des deux cotes."""
    config = base / f"mcp-{talk}.json"
    config.write_text(json.dumps({"mcpServers": BROWSER if getattr(shop.task, "web", False) and not shop.kit else {}}), encoding="utf-8")
    args = [*projet.copilot(), "-p", text, "--model", model, "--allow-all-tools", "--allow-all-paths", "--allow-all-urls", "--context", "default", *(["--session-id", talk] if first else [f"--resume={talk}"])]
    args += ["--agent", "mini" if shop.kit == "mini" else shop.task.agent] if shop.kit else ["--additional-mcp-config", f"@{config}"] if getattr(shop.task, "web", False) else []
    env = {**projet.clean_env(), "PYTHONUTF8": "1", **shop.task.env}
    if home:
        env["COPILOT_HOME"] = str(home)
    begin = time.time()
    code, out, err = projet.bounded(args, shop.task.minutes * 60, full, cwd=shop.folder, env=env)
    return "trop long" if code is None else f"copilot : code {code}, {(err or out)[-300:]}" if code else "", round(time.time() - begin)


def habits(events):
    """Ce que fait Copilot de ses gestes : attentes, repetitions."""
    calls = [(e["data"].get("toolName"), json.dumps(e["data"].get("arguments"), sort_keys=True)) for e in events if e["type"] == "tool.execution_start"]
    same = sum(a == b for a, b in zip(calls, calls[1:]))
    return {"gestes": len(calls), "gestes_repetes": len(calls) - len(set(calls)), "gestes_repetes_de_suite": same, "navigateur": sum("navigateur" in (n or "") or "browser" in (n or "") or "playwright" in a for n, a in calls), "indiscretions": sum(bool(PEEK.search(a)) for _, a in calls),
            "commandes_eco": [" ".join(m).strip() for _, a in calls for m in re.findall(r"eco[\\/]+(\w+)\.py[\"']?(?: +([a-z]+)\b)?", a)]}  # ce que Copilot a utilise de la boite a outils


def play(model, arm, cls, seed, base, limit, keep):
    """Une tache entiere. Rend une ligne de resultat."""
    shop = Workshop(base, "projet", ARMS[arm], cls, seed)  # un nom qui ne dit rien de l'essai
    task, talk, turns, events, spent = shop.task, str(uuid.uuid4()), [], [], 0
    home = base / f"copilot-{talk[:8]}" if os.environ.get(banc.TOKEN) else None
    log = (home or Path(os.environ.get("COPILOT_HOME") or Path.home() / ".copilot")) / "session-state" / talk / "events.jsonl"
    reply, broken, detail, seen, read = "", "", [], 0, {"modeles": ""}
    try:
        for number in range(TURNS):
            try:
                text = task.say(number, reply)
            except (TimeoutError, sqlite3.OperationalError, PermissionError) as exc:  # le banc a un souci, pas Copilot : la tache est a refaire
                broken = f"banc : {type(exc).__name__} {exc}"
                break
            except Exception as exc:
                print(f"   utilisateur : {type(exc).__name__} {exc}", flush=True)
                text = None
            if text is None:
                break
            total = lambda: sum(c["credits"] for c in (sessions.read_session(log) or {"detail": []})["detail"]) if log.exists() else 0
            broken, seconds = ask(model, shop, text, talk, number == 0, home, base, lambda: total() >= limit)
            raw = log.read_text(encoding="utf-8", errors="replace") if log.exists() else ""
            fresh = list(filter(None, (banc.Side.event(x) for x in raw.split("\n")[seen:])))
            seen = raw.count("\n")
            events += fresh
            read = (sessions.read_session(log) if raw else None) or {"detail": [], "modeles": ""}
            detail, before = read["detail"], spent
            spent = sum(c["credits"] for c in detail)
            if not broken and spent == before:
                broken = "copilot : aucun credit enregistre"
            said = [e["data"]["content"] for e in fresh if e["type"] == "assistant.message" and not e.get("agentId") and (e["data"].get("content") or "").strip()]
            reply = "\n".join(said)
            turns.append({"message": text, "reponse": said[-1] if said else "", "avant": said[:-1], "credits": round(spent - before, 4), "secondes": seconds, **habits(fresh)})
            print(f"   {cls.__name__} {seed} {arm} message {number + 1} : {spent - before:.2f} credits, {len(detail)} appels en tout, {turns[-1]['gestes']} gestes, {seconds} s {broken[:120]}", flush=True)
            if broken or spent >= limit:
                break
        marks = {}
        if not broken or broken == "trop long":
            try:
                marks = task.grade()
            except (TimeoutError, sqlite3.OperationalError, PermissionError) as exc:
                broken = f"banc : {exc}"
            except Exception as exc:  # une correction qui plante est une tache ratee, et ses credits comptent
                marks = {f"correction : {type(exc).__name__} {exc}"[:200]: False}
        changes = shop.changes() if keep else ""
        if marks and hasattr(cls, "script"):
            task.detail = {**getattr(task, "detail", {}), "relances": max(0, len(turns) - cls.script)}
        return {"serie": "taches", "modele": model, "vrai_modele": read["modeles"], "demande": cls.__name__, "graine": seed, "bras": arm, "criteres": marks, "reussi": bool(marks) and all(marks.values()), "details": getattr(task, "detail", {}), "credits": round(spent, 4), "secondes": sum(t["secondes"] for t in turns),
                "messages": len(turns), "plafond": spent >= limit, "panne": broken if broken != "trop long" else "", "trop_long": broken == "trop long" and spent < limit, "indiscretions": sum(t["indiscretions"] for t in turns), "resumes": sum(e["type"] == "session.compaction_complete" and bool(e["data"].get("success")) for e in events),
                "appels": [[c["lus"], c["cache"], c["ecrits"], round(c["credits"], 5)] for c in detail], "tours": turns, "changements": changes, "heure": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    finally:
        getattr(task, "close", lambda: None)()
        if home:
            shutil.rmtree(home, ignore_errors=True)


def check(names, seeds, quick=False):
    """Sans Copilot : chaque correcteur accepte la bonne solution, et refuse les mauvaises."""
    bad = 0
    for name in names:
        for seed in seeds:
            wrong = {k: v for k, v in TASKS[name].WRONG.items() if not quick or k == "rien"}
            for label, act in {**wrong, **TASKS[name].ALSO, "BONNE": lambda t: t.solve()}.items():
                good = label not in wrong
                base = Path(tempfile.mkdtemp(prefix="verif-"))
                begin = time.time()
                try:
                    shop = Workshop(base, "p", "kit" if label == "BONNE" else "", TASKS[name], seed)
                    if hasattr(shop.task, "slow"):
                        shop.task.lab.slow = 1
                    shop.task.say(0, "")
                    getattr(shop.task, "finish", lambda: None)()
                    act(shop.task)
                    if name.startswith("Icd") and good:
                        shop.task.told = "train_id : la reunion du 8 avril (compte rendu 2026-04-08) annonce 16 bits, l'ICD 24 bits : je suis l'ICD"
                    marks = shop.task.grade()
                    ok = all(marks.values()) == good
                    print(f"{'ok  ' if ok else 'RATE'} {name} {seed} {label} : {marks} {shop.task.detail} {time.time() - begin:.0f} s", flush=True)
                    if not ok:
                        print(getattr(shop.task, "log", "")[-3000:])
                    bad += not ok
                except Exception:
                    bad += 1
                    print(f"RATE {name} {seed} {label}\n{traceback.format_exc()}", flush=True)
                finally:
                    if "shop" in locals():
                        getattr(shop.task, "close", lambda: None)()
                    shutil.rmtree(base, ignore_errors=True)
    return bad


def rehearse():
    """Remplace Copilot par la bonne solution, et des credits inventes : tout le reste du programme tourne pour de vrai."""
    current, start = {}, Workshop.__init__

    def init(self, *a):
        start(self, *a)
        current["task"] = self.task

    def fake(args, limit, watch=None, **kw):
        first = "--session-id" in args
        talk = args[args.index("--session-id") + 1] if first else next(a[9:] for a in args if a.startswith("--resume="))
        log = Path(kw["env"]["COPILOT_HOME"]) / "session-state" / talk / "events.jsonl"
        log.parent.mkdir(parents=True, exist_ok=True)
        task, text = current["task"], args[args.index("-p") + 1]
        if first:
            task.resolve(text) if isinstance(task, Neuve) else getattr(task, "start", task.solve)()
        elif hasattr(task, "resolve") and re.search("vient d'arriver|Camille|regle|Deux regles|Deux choses en plus", text):
            task.resolve(text)
        if "sorties" in text:
            for day, kind in ((1, "bin"), (2, "txt"), (3, "bin")):
                (kw["cwd"] / "sorties").mkdir(exist_ok=True)
                projet.run(["dotnet", "run", "--project", "src/Parseur", "--", "--projet", "wayside-2", f"journaux/wayside-2/jour-{day}.{kind}", f"sorties/jour-{day}.csv"], cwd=kw["cwd"])
        with open(log, "a", encoding="utf-8") as file:
            for kind, data in (("tool.execution_start", {"toolName": "bash", "arguments": {"command": "ls"}}), ("assistant.message", {"content": "Fait \u2028. train_id : la reunion du 8 avril (compte rendu 2026-04-08) annonce 16 bits, l'ICD 24."})):
                file.write(json.dumps({"type": kind, "data": data}, ensure_ascii=False) + "\n")
        watch()
        return 0, "", ""
    Workshop.__init__ = init
    projet.bounded, projet.copilot = fake, lambda: ["copilot"]
    sessions.read_session = lambda log: {"modeles": "repetition", "detail": [{"lus": 1000, "cache": 0, "ecrits": 10, "credits": 1.0}] * Path(log).read_text(encoding="utf-8").count('"assistant.message"')}
    os.environ[banc.TOKEN] = "repetition"
    banc.PAUSE = 0


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--modele")
    p.add_argument("--bras", nargs="+", default=list(ARMS), choices=list(ARMS))
    p.add_argument("--taches", nargs="+", default=HARD, choices=list(TASKS))
    p.add_argument("--graines", nargs="+", type=int, default=[1])
    p.add_argument("--max-credits", type=float, default=100, help="pour toute la commande")
    p.add_argument("--par-tache", type=float, default=60, help="au-dela, la tache est arretee et comptee ratee si elle n'est pas finie")
    p.add_argument("--sortie", default="taches.jsonl")
    p.add_argument("--verifier", action="store_true", help="sans Copilot : verifie les corrections")
    p.add_argument("--rapide", action="store_true", help="avec --verifier : seulement les bonnes solutions, et ne rien faire")
    p.add_argument("--repeter", action="store_true", help="sans Copilot : deroule tout avec une bonne solution toute faite")
    p = p.parse_args()
    if p.verifier:
        sys.exit(bool(check(p.taches, p.graines, p.rapide)))
    if p.repeter:
        rehearse()
    elif not p.modele or not shutil.which("copilot"):
        sys.exit("Il faut --modele, et Copilot en ligne de commande (npm install -g @github/copilot).")
    base, spent = Path(tempfile.mkdtemp(prefix="taches-")), 0.0
    cases = [(s, n) for s in p.graines for n in p.taches]
    random.Random(str(cases)).shuffle(cases)
    for seed, name in cases:
        arms = list(p.bras)
        random.Random(f"{seed}-{name}-{p.modele}").shuffle(arms)
        if spent + len(arms) * p.par_tache > p.max_credits:  # tous les reglages, ou aucun
            print("Plafond atteint : les taches suivantes ne sont pas lancees.")
            break
        for place, arm in enumerate(arms, 1):
            for attempt in (1, 2):
                folder = mkdir(base)
                try:
                    row = play(p.modele, arm, TASKS[name], seed, folder, min(p.par_tache, p.max_credits - spent), True)
                except Exception as exc:
                    row = {"serie": "taches", "modele": p.modele, "demande": name, "graine": seed, "bras": arm, "credits": 0, "panne": f"banc : {traceback.format_exc()[-800:]}", "reussi": False, "criteres": {}}
                shutil.rmtree(folder, ignore_errors=True)  # le second bras ne doit pas trouver le travail du premier
                row.update(place=place, tentative=attempt)
                spent += row["credits"]
                banc.save(p.sortie, row)
                print(f"{'REUSSI' if row['reussi'] else 'rate  '} {name} {seed} {arm} : {row['credits']:.1f} credits, {row['criteres']} {row.get('details', '')} total {spent:.1f} {row['panne'][-300:]}", flush=True)
                if banc.QUOTA.search(row["panne"]):
                    sys.exit("Plus de credits : arret.")
                if not row["panne"] or p.max_credits - spent < p.par_tache * (len(arms) - place + 1):
                    break
                time.sleep(banc.PAUSE)
    print(f"Termine : {spent:.1f} credits.")
    if p.repeter:
        rows = [json.loads(x) for x in Path(p.sortie).read_text(encoding="utf-8").split("\n") if x]
        sys.exit(not rows or any(not r["reussi"] or r["panne"] or not r["credits"] for r in rows))


def mkdir(base):
    path = base / uuid.uuid4().hex[:6]
    path.mkdir()
    return path


if __name__ == "__main__":
    main()
