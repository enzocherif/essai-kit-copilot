"""Pose de longues taches au vrai Copilot : un utilisateur scripte qui repond, un environnement qui bouge, une correction cachee. Depense de vrais credits.

  python etude/banc_long.py --modele claude-haiku-5.5 --taches Icd MergeRequest --graines 101 --max-credits 200
  python etude/banc_long.py --verifier                 sans Copilot : la bonne solution est acceptee, les mauvaises refusees

Il faut le SDK .NET, Node, et : python -m pip install python-docx openpyxl. Les regles de l'etude : PROTOCOLE.md.
"""
import argparse, json, os, random, shutil, subprocess, sys, tempfile, time, traceback, uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "longues"), str(HERE.parent / "kit")]
import banc, projet, sessions
from commande import Commande
from gold import Gold
from icd import Icd
from mr import MergeRequest
from site_web import Site

TASKS = {c.__name__: c for c in (Icd, MergeRequest, Site, Commande, Gold)}
ARMS = {"sans": False, "avec": True}
BROWSER = {"navigateur": {"type": "local", "command": "npx", "args": ["-y", "@playwright/mcp@0.0.88", "--headless", "--browser", "msedge"], "tools": ["*"]}}
TURNS = 8  # messages de l'utilisateur, au plus


class Workshop(projet.Project):
    """Le dossier d'une tache, avec ou sans la boite a outils."""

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
        if kit:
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
    args = [shutil.which("copilot"), "-p", text, "--model", model, "--allow-all-tools", "--allow-all-paths", "--allow-all-urls", "--context", "default", *(["--session-id", talk] if first else [f"--resume={talk}"])]
    args += ["--agent", shop.task.agent] if shop.kit else ["--additional-mcp-config", f"@{config}"] if getattr(shop.task, "web", False) else []
    env = {**os.environ, "PYTHONUTF8": "1", **shop.task.env}
    if home:
        env["COPILOT_HOME"] = str(home)
    begin = time.time()
    code, out, err = projet.bounded(args, shop.task.minutes * 60, full, cwd=shop.folder, env=env)
    return "trop long" if code is None else f"copilot : code {code}, {(err or out)[-300:]}" if code else "", round(time.time() - begin)


def habits(events):
    """Ce que fait Copilot de ses gestes : attentes, repetitions."""
    calls = [(e["data"].get("toolName"), json.dumps(e["data"].get("arguments"), sort_keys=True)) for e in events if e["type"] == "tool.execution_start"]
    same = sum(a == b for a, b in zip(calls, calls[1:]))
    return {"gestes": len(calls), "gestes_repetes": len(calls) - len(set(calls)), "gestes_repetes_de_suite": same, "navigateur": sum("navigateur" in (n or "") or "browser" in (n or "") for n, _ in calls)}


def play(model, arm, cls, seed, base, limit, keep):
    """Une tache entiere. Rend une ligne de resultat."""
    shop = Workshop(base, f"{cls.__name__.lower()}-{seed}-{arm}", ARMS[arm], cls, seed)
    task, talk, turns, events, spent = shop.task, str(uuid.uuid4()), [], [], 0
    home = base / f"copilot-{talk[:8]}" if os.environ.get(banc.TOKEN) else None
    log = (home or Path(os.environ.get("COPILOT_HOME") or Path.home() / ".copilot")) / "session-state" / talk / "events.jsonl"
    reply, broken, detail, seen, read = "", "", [], 0, {"modeles": ""}
    try:
        for number in range(TURNS):
            text = task.say(number, reply)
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
            if broken and broken != "trop long" or spent >= limit:
                break
        marks = task.grade() if not (broken and broken != "trop long") else {}
        changes = shop.changes() if keep else ""
        return {"serie": "taches", "modele": model, "vrai_modele": read["modeles"], "demande": cls.__name__, "graine": seed, "bras": arm, "criteres": marks, "reussi": bool(marks) and all(marks.values()), "details": getattr(task, "detail", {}), "credits": round(spent, 4), "secondes": sum(t["secondes"] for t in turns),
                "messages": len(turns), "plafond": spent >= limit, "panne": broken if broken != "trop long" else "", "trop_long": broken == "trop long", "resumes": sum(e["type"] == "session.compaction_complete" and bool(e["data"].get("success")) for e in events),
                "appels": [[c["lus"], c["cache"], c["ecrits"], round(c["credits"], 5)] for c in detail], "tours": turns, "changements": changes, "heure": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    finally:
        getattr(task, "close", lambda: None)()
        if home:
            shutil.rmtree(home, ignore_errors=True)


def check(names, seeds):
    """Sans Copilot : chaque correcteur accepte la bonne solution, et refuse les mauvaises."""
    bad = 0
    for name in names:
        for seed in seeds:
            for label, act in {**TASKS[name].WRONG, "BONNE": lambda t: t.solve()}.items():
                base = Path(tempfile.mkdtemp(prefix="verif-"))
                begin = time.time()
                try:
                    shop = Workshop(base, "p", label == "BONNE", TASKS[name], seed)
                    if hasattr(shop.task, "slow"):
                        shop.task.lab.slow = 1
                    shop.task.say(0, "")
                    act(shop.task)
                    if name == "Icd" and label == "BONNE":
                        shop.task.told = "train_id : contradiction avec le compte rendu, je suis l'ICD"
                    marks = shop.task.grade()
                    ok = all(marks.values()) == (label == "BONNE")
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


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--modele")
    p.add_argument("--bras", nargs="+", default=list(ARMS), choices=list(ARMS))
    p.add_argument("--taches", nargs="+", default=list(TASKS), choices=list(TASKS))
    p.add_argument("--graines", nargs="+", type=int, default=[1])
    p.add_argument("--max-credits", type=float, default=100, help="pour toute la commande")
    p.add_argument("--par-tache", type=float, default=60, help="au-dela, la tache est arretee et comptee ratee si elle n'est pas finie")
    p.add_argument("--sortie", default="taches.jsonl")
    p.add_argument("--verifier", action="store_true")
    p = p.parse_args()
    if p.verifier:
        sys.exit(bool(check(p.taches, p.graines)))
    if not p.modele or not shutil.which("copilot"):
        sys.exit("Il faut --modele, et Copilot en ligne de commande (npm install -g @github/copilot).")
    base, spent = Path(tempfile.mkdtemp(prefix="taches-")), 0.0
    cases = [(s, n) for s in p.graines for n in p.taches]
    random.Random(str(cases)).shuffle(cases)
    for seed, name in cases:
        arms = list(p.bras)
        random.Random(f"{seed}-{name}-{p.modele}").shuffle(arms)
        if spent + p.par_tache > p.max_credits:  # les deux bras, ou aucun
            print("Plafond atteint : les taches suivantes ne sont pas lancees.")
            break
        for place, arm in enumerate(arms, 1):
            for attempt in (1, 2):
                try:
                    row = play(p.modele, arm, TASKS[name], seed, mkdir(base), p.par_tache, True)
                except Exception as exc:
                    row = {"serie": "taches", "modele": p.modele, "demande": name, "graine": seed, "bras": arm, "credits": 0, "panne": f"banc : {traceback.format_exc()[-800:]}", "reussi": False, "criteres": {}}
                row.update(place=place, tentative=attempt)
                spent += row["credits"]
                banc.save(p.sortie, row)
                print(f"{'REUSSI' if row['reussi'] else 'rate  '} {name} {seed} {arm} : {row['credits']:.1f} credits, {row['criteres']} {row.get('details', '')} total {spent:.1f} {row['panne'][-300:]}", flush=True)
                if banc.QUOTA.search(row["panne"]):
                    sys.exit("Plus de credits : arret.")
                if not row["panne"]:
                    break
                time.sleep(banc.PAUSE)
    print(f"Termine : {spent:.1f} credits.")


def mkdir(base):
    path = base / uuid.uuid4().hex[:6]
    path.mkdir()
    return path


if __name__ == "__main__":
    main()
