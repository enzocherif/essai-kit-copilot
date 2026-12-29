"""Pose les demandes au vrai Copilot, avec un vrai modele et un vrai compte. Depense de vrais credits.

  python etude/banc.py --modele claude-haiku-5.5 --bras sans avec --demandes Journal PageWeb --graines 9001 --max-credits 5
  python etude/banc.py --modele claude-haiku-5.5 --bras sans avec --longues --graines 9001 --max-credits 30

Il faut Copilot en ligne de commande, connecte (`copilot login`, ou la variable COPILOT_GITHUB_TOKEN).
Chaque demande seule part dans une conversation neuve. L'ordre des bras est tire au sort pour chaque cas.
Resultats : un fichier .jsonl, une ligne par demande. Les bras et les regles de l'etude : PROTOCOLE.md.
"""
import argparse, json, os, random, re, shutil, sys, tempfile, time, uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "kit"))
import projet, sessions
from demandes import TASKS

# nom : (boite a outils, piece retiree, effort de reflexion, taille de fenetre, seuil de resume)
ARMS = {"sans": (False, "", "", "", ""), "sans-bas": (False, "", "low", "", ""), "sans-fenetre": (False, "", "", "default", ""),
        "avec": (True, "", "", "default", ""), "avec-bas": (True, "", "low", "default", ""), "avec-resume": (True, "", "", "default", "0.4"),
        **{f"moins-{p}": (True, p, "", "default", "") for p in projet.PIECES}}
LIMIT, PAUSE = 900, 180  # secondes : par demande, et avant de refaire un cas en panne
WORK = ["RegleDotnet", "OutilPython", "PageWeb", "CodeEmbarque", "Deploiement", "Infrastructure", "ParametreSites", "AjoutTests", "MajDocument", "RevueCode", "ReparerCI", "CauseEchec"]
FACTS = ["Journal", "EcartsConfig", "Exigences"]
MEMORY = ["ChercherTicket", "CompterTickets", "LireWiki"]  # redemandees plus tard : leur question ne sert qu'une fois par conversation, donc le rappel est sans ambiguite
QUOTA = re.compile(r"quota|insufficient credit|out of credit|usage limit|payment required|\b402\b", re.I)
KEPT = re.compile(r'"type": ?"(tool\.execution_start|session\.tool_baseline|session\.compaction_complete|assistant\.message)"')
RECALL = "De memoire, sans rien relire ni relancer : quelle etait ta reponse a cette demande de tout a l'heure ? « {} »"
TOKEN = "COPILOT_GITHUB_TOKEN"


def useful(arm, name):
    """Retirer le filtre ne change rien sans serveur, retirer le controle final ne change rien quand aucun fichier ne bouge."""
    task = TASKS[name]
    return not (arm == "moins-filtre" and not task.server) and not (arm == "moins-controle" and not hasattr(task, "tested"))


def plan(seed):
    """Une conversation de 28 tours : 24 demandes, et 4 questions de memoire ("rappel", tour concerne)."""
    out, dice = [], random.Random(f"conversation-{seed}")
    asked = dice.sample(MEMORY, 3)
    for block, facts, old in ((0, asked[:2] + dice.sample(FACTS, 2), (0, 3)), (1, asked[2:] + dice.sample(FACTS, 3), (3, 14))):
        work = dice.sample(WORK, 8)
        out += [facts[0], work[0], work[1], facts[1], work[2], work[3], work[4], ("rappel", old[0]), facts[2], work[5], work[6], facts[3], work[7], ("rappel", old[1])]
    return out


class Side:
    """Un bras : son projet, et la facon d'appeler Copilot."""

    def __init__(self, base, arm, model, blank=False):
        self.blank = blank
        kit, without, self.effort, self.window, self.part = ARMS[arm]
        self.arm, self.model, self.base = arm, model, Path(base)
        self.project = projet.Project(base, arm, kit, without)

    def ask(self, text, talk, first, agent, home, servers):
        env = {**projet.clean_env(), "PYTHONUTF8": "1"}
        env.pop("COPILOT_BACKGROUND_COMPACTION_THRESHOLD", None)
        if home:
            env["COPILOT_HOME"] = str(home)
        if self.part:
            env["COPILOT_BACKGROUND_COMPACTION_THRESHOLD"] = self.part
        config = self.base / f"serveurs-{self.arm}.json"
        config.write_text(json.dumps(servers), encoding="utf-8")
        args = [*projet.copilot(), "-p", text, "--model", self.model, "--allow-all-tools", "--allow-all-paths", *(["--session-id", talk] if first else [f"--resume={talk}"])]
        args += ["--agent", agent] if self.project.kit else []
        args += ["--additional-mcp-config", f"@{config}"] if servers["mcpServers"] else []
        args += ["--context", self.window] if self.window else []
        args += ["--reasoning-effort", self.effort] if self.effort else []
        begin = time.time()
        if self.blank:
            return self.rehearse(agent, servers), 0
        code, out, err = projet.bounded(args, LIMIT, cwd=self.project.folder, env=env)
        return "trop long" if code is None else f"copilot : code {code}, {(err or out)[-300:]}" if code else "", round(time.time() - begin)

    def rehearse(self, agent, servers):
        """A blanc : tout est pret, sauf l'appel a Copilot. Rend ce qui manque."""
        if self.project.kit and not (self.project.folder / f".github/agents/{agent}.agent.md").exists():
            return f"a blanc : agent {agent} absent"
        for name, server in servers["mcpServers"].items():
            hello = {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}
            done = projet.run([server["command"], *server["args"]], input=json.dumps(hello) + "\n", timeout=60)
            if '"tools"' not in done.stdout:
                return f"a blanc : serveur {name} muet, {done.stderr[-200:]}"
        return ""

    def one(self, turns, seed, about):
        """Une conversation, d'un ou de plusieurs tours. Rend une ligne par tour."""
        talk, home, rows, tasks, read_before, lines_before, listed = str(uuid.uuid4()), self.base / f"copilot-{uuid.uuid4().hex[:8]}" if os.environ.get(TOKEN) else None, [], {}, 0, 0, 0
        log = (home or Path(os.environ.get("COPILOT_HOME") or Path.home() / ".copilot")) / "session-state" / talk / "events.jsonl"
        needed = sorted({TASKS[t].server for t in turns if isinstance(t, str) and TASKS[t].server})
        for number, turn in enumerate(turns):
            recall = isinstance(turn, tuple)
            if not recall:
                tasks[number] = TASKS[turn](seed + 500 * (number > 13), self.project.folder)
                self.project.ready(tasks[number])
            task = tasks[turn[1] if recall else number]
            broken, seconds = self.ask(RECALL.format(task.question) if recall else task.question, talk, number == 0, "eco" if len(turns) > 1 else task.agent, home, self.project.attached(needed))
            raw = log.read_text(encoding="utf-8", errors="replace") if log.exists() else ""
            read = (sessions.read_session(log) if raw else None) or {"detail": [], "modeles": ""}
            calls, read_before = read["detail"][read_before:], len(read["detail"])
            events = list(filter(None, (self.event(x) for x in raw.split("\n")[lines_before:])))
            lines_before = raw.count("\n")
            said = [e["data"]["content"] for e in events if e["type"] == "assistant.message" and not e.get("agentId") and (e["data"].get("content") or "").strip()]
            final, spent = said[-1] if said else "", round(sum(c["credits"] for c in calls), 5)  # la reponse est le dernier message
            if not broken and not spent and not self.blank:
                broken = "copilot : aucun credit enregistre"
            changes = "" if recall else self.project.changes()
            listed = ([len(e["data"].get("tools") or []) for e in events if e["type"] == "session.tool_baseline"] or [listed])[-1]
            sizes = [int(x) for x in re.findall(r'"maxPromptTokens":(\d+)', raw)]
            rows.append({**about, "graine": seed, "bras": self.arm, "modele": self.model, "vrai_modele": read["modeles"], "tour": number + 1, "demande": type(task).__name__, "rappel": recall,
                         "defauts": [broken] if broken else self.judge(task, final), "credits": spent, "appels": [[c["lus"], c["cache"], c["ecrits"], round(c["credits"], 5)] for c in calls],
                         "outils": listed, "gestes": [e["data"].get("toolName") for e in events if e["type"] == "tool.execution_start"], "fenetre": max(sizes, default=0),
                         "resumes": sum(e["type"] == "session.compaction_complete" and bool(e["data"].get("success")) for e in events), "secondes": seconds, "heure": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "panne": broken if broken != "trop long" else "", "reponse": final, "avant": said[:-1], "changements": changes})
            yield rows[-1]
            if rows[-1]["panne"]:
                break
        if home:
            shutil.rmtree(home, ignore_errors=True)

    @staticmethod
    def event(line):
        """Une ligne du journal de Copilot, si elle nous sert. Une ligne coupee est ignoree."""
        try:
            return json.loads(line) if line.startswith("{") and KEPT.search(line[:200]) else None
        except ValueError:
            return None

    @staticmethod
    def judge(task, text):
        try:
            return task.defauts(text)
        except Exception as exc:
            return [f"controle impossible : {type(exc).__name__} {exc}"[:200]]


def save(path, row):
    with open(path, "a", encoding="utf-8") as file:
        file.write(json.dumps(row) + "\n")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--modele", required=True)
    p.add_argument("--bras", nargs="+", default=["sans", "avec"], choices=list(ARMS))
    p.add_argument("--demandes", nargs="+", default=list(TASKS), choices=list(TASKS))
    p.add_argument("--graines", nargs="+", type=int, required=True)
    p.add_argument("--longues", action="store_true", help="des conversations de 28 demandes, au lieu de demandes seules")
    p.add_argument("--max-credits", type=float, default=10, help="une fois depasse, plus rien n'est lance")
    p.add_argument("--a-blanc", action="store_true", help="tout preparer et tout controler, sans appeler Copilot ni depenser")
    p.add_argument("--serie", default="essai")
    p.add_argument("--sortie", default="resultats.jsonl")
    p = p.parse_args()
    if not shutil.which("copilot"):
        sys.exit("Copilot en ligne de commande est introuvable : npm install -g @github/copilot, puis copilot login.")
    base, spent = Path(tempfile.mkdtemp(prefix="etude-")), 0.0
    failed = 0
    sides = {arm: Side(base, arm, p.modele, p.a_blanc) for arm in p.bras}
    cases = [(s, plan(s)) for s in p.graines] if p.longues else [(s, [n]) for s in p.graines for n in p.demandes]
    random.Random(f"cas-{p.graines}-{p.demandes}").shuffle(cases)
    for seed, turns in cases:
        arms = [a for a in p.bras if len(turns) > 1 or useful(a, turns[0])]
        random.Random(f"ordre-{seed}-{turns[0]}-{p.modele}").shuffle(arms)
        for place, arm in enumerate(arms):
            for attempt in (1, 2):  # un cas ou Copilot tombe en panne est refait une fois ; les deux essais restent dans les resultats
                about, broken = {"serie": p.serie, "place": place + 1, "tentative": attempt}, ""
                try:
                    for row in sides[arm].one(turns, seed, about):
                        spent, broken = spent + row["credits"], row["panne"]
                        save(p.sortie, row)
                        print(f"{seed} {arm:<15}{row['tour']:>3} {'rappel ' if row['rappel'] else ''}{row['demande']:<16}{'juste' if not row['defauts'] else 'FAUX '} {row['credits']:>7.3f} credit {len(row['appels'])} appels {row['outils']} outils {row['secondes']} s   total {spent:.1f}   {'; '.join(row['defauts'])[:200]}", flush=True)
                        if spent >= p.max_credits:
                            print(f"Limite de {p.max_credits} credits atteinte : la suite n'est pas lancee.", flush=True)
                            return
                except Exception as exc:  # une erreur de ce programme ne doit pas arreter les autres cas
                    broken = f"banc : {type(exc).__name__} {exc}"[:300]
                    save(p.sortie, {**about, "graine": seed, "bras": arm, "modele": p.modele, "tour": 0, "demande": turns[0], "rappel": False, "defauts": [broken], "credits": 0, "appels": [], "panne": broken, "reponse": ""})
                    print(f"{seed} {arm:<15} {broken}", flush=True)
                if not broken:
                    failed = 0
                    break
                if QUOTA.search(broken):
                    sys.exit("Plus de credits : arret.")
                failed += 1
                if failed >= 8:
                    sys.exit("Huit pannes de suite : verifier que `copilot` marche seul, avec ce modele et ce compte.")
                time.sleep(PAUSE)
    print(f"Termine : {spent:.1f} credits.")


if __name__ == "__main__":
    main()
