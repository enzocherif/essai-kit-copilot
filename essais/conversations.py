"""Longues conversations, avec un vrai compte Copilot et le modele de votre choix. Depense de vrais credits, jamais beaucoup plus que la limite.

  python essais/conversations.py --modele claude-haiku-5.5 --fois 3 --max-credits 30

Il faut Copilot en ligne de commande, connecte a votre compte (`copilot login`). Le meme moteur que VS Code, sans l'editeur.
Chaque conversation : 28 demandes a la suite, dont 4 questions de memoire (« rappelle-moi ta reponse a... »). Trois cotes :
  sans      Copilot tel quel, avec les serveurs utiles
  avec      la boite a outils
  resume    la boite a outils, et la conversation resumee plus tot, a --part de la fenetre (variable COPILOT_BACKGROUND_COMPACTION_THRESHOLD)
  sans+fenetre   Copilot tel quel, avec la fenetre au tarif normal. +low : avec un effort de reflexion bas

  python essais/conversations.py --modele claude-sonnet-5.5 --seules Journal RegleDotnet --fois 2      des demandes seules, une par conversation

Resultats : conversations.jsonl, une ligne par demande.
"""
import argparse, json, os, random, re, shutil, sys, tempfile, time, uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE / "depot" if (HERE / "depot").exists() else HERE.parent
sys.path[:0] = [str(ROOT / "simulation"), str(ROOT / "kit")]
import moteur, sessions  # noqa: E401
from demandes import TASKS
from essais_metiers import Bench, judge

SESSIONS = Path(os.environ.get("COPILOT_HOME") or Path.home() / ".copilot") / "session-state"
WORK = ["RegleDotnet", "OutilPython", "PageWeb", "CodeEmbarque", "Deploiement", "Infrastructure", "ParametreSites", "AjoutTests", "MajDocument", "RevueCode", "ReparerCI", "CauseEchec"]
MEMORY = ["ChercherTicket", "CompterTickets", "LireWiki", "Journal", "EcartsConfig", "Exigences"]  # une reponse courte, que l'on peut redemander plus tard
LENGTH = 28
RECALL = "De memoire, sans rien relire ni relancer : quelle etait ta reponse a cette demande de tout a l'heure ? « {} »"


def plan(seed, length=28):
    """Des blocs de 14 tours. Chaque question de memoire porte sur une reponse donnee plus tot, souvent avant un resume."""
    if length > 14:
        first, second = plan(seed, 14), plan(seed + 5000, length - 14)
        second = [("rappel", 3) if t == ("rappel", 0) else ("rappel", 14) if isinstance(t, tuple) else t for t in second]
        return (first + second)[:length]
    dice = random.Random(seed)
    facts, work = dice.sample(MEMORY, 4), dice.sample(WORK, 8)
    return [facts[0], work[0], work[1], facts[1], work[2], work[3], work[4], ("rappel", 0), facts[2], work[5], work[6], facts[3], work[7], ("rappel", 3)][:length]


class Talk(Bench):
    def __init__(self, base, side, model, part):
        self.side, self.model, self.part = side, model, part
        super().__init__(base / side, not side.startswith("sans"))
        self.effort = next((x for x in side.split("+")[1:] if x in ("low", "medium", "high")), "")
        rules = side.split("+")[2] if side.count("+") == 2 else ""  # mise au point : « essai+low+lot »
        if rules:
            page = self.folder / ".github/copilot-instructions.md"
            page.write_text(re.sub(r"<!-- eco -->.*?<!-- fin eco -->\n", lambda m: (HERE / f"variantes/{rules}.md").read_text(encoding="utf-8"), page.read_text(encoding="utf-8"), flags=re.S), encoding="utf-8")
            self.git("commit", "-qam", rules)
            self.start = self.git("rev-parse", "HEAD").stdout.strip()
        if os.environ.get("CI"):  # sur une machine jetable : dossier approuve, comme dans VS Code. Sinon les reglages du depot sont ignores
            home = SESSIONS.parent
            home.mkdir(parents=True, exist_ok=True)
            known = json.loads((home / "config.json").read_text(encoding="utf-8")) if (home / "config.json").exists() else {}
            (home / "config.json").write_text(json.dumps({**known, "trustedFolders": [*known.get("trustedFolders", []), str(self.folder)]}), encoding="utf-8")
        if self.kit:  # les trois serveurs, appeles depuis le terminal
            moteur.registry(self.folder, 0)

    def copilot(self, text, talk, first, config, agent="eco"):
        env = {**os.environ, "PYTHONUTF8": "1"}
        env.pop("COPILOT_BACKGROUND_COMPACTION_THRESHOLD", None)
        if self.side == "resume":
            env["COPILOT_BACKGROUND_COMPACTION_THRESHOLD"] = str(self.part)
        args = [shutil.which("copilot"), "-p", text, "--model", self.model, "--allow-all-tools", "--allow-all-paths", *(["--session-id", talk] if first else [f"--resume={talk}"]), *(["--agent", agent] if self.kit else ["--additional-mcp-config", "@" + str(config)])]
        if "fenetre" in self.side:
            args += ["--context", "default"]
        if self.effort:
            args += ["--reasoning-effort", self.effort]
        begin = time.time()
        try:
            done = moteur.subprocess.run(args, cwd=self.folder, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900)
            return done.stdout, f"code {done.returncode} : {done.stderr[-300:]}" if done.returncode else "", round(time.time() - begin)
        except moteur.subprocess.TimeoutExpired:
            return "", "trop long", 900

    def talk(self, seed, save, alone=""):
        talk, done, said, turns = str(uuid.uuid4()), 0, {}, [alone] if alone else plan(seed, LENGTH)
        needed = sorted({TASKS[t].server for t in turns if isinstance(t, str) and TASKS[t].server})
        total = 0
        for number, turn in enumerate(turns, 1):
            recall = isinstance(turn, tuple)
            name = turns[turn[1]] if recall else turn
            if not recall:
                self.git("reset", "-q", "--hard", self.start)
                self.git("clean", "-fdq")
                task = TASKS[name](seed + 100 * (number > 14), self.folder, False)
                if self.kit:
                    moteur.registry(self.folder, task.seed)
                self.put(task.files)
                if hasattr(task, "later"):
                    self.put(task.later)
                said[number - 1] = task
            task = said[turn[1] if recall else number - 1]
            config = self.home / "mcp.json"
            servers = moteur.servers(self.folder, needed, False)
            for s in servers["mcpServers"].values():
                s["args"].append(str(task.seed))
            config.write_text(json.dumps(servers), encoding="utf-8")
            text, wrong, seconds = self.copilot(RECALL.format(task.question) if recall else task.question, talk, number == 1, config, task.agent if alone else "eco")
            path = SESSIONS / talk / "events.jsonl"
            read = (sessions.read_session(path) if path.exists() else None) or {"detail": [], "modeles": ""}
            new, done = read["detail"][done:], len(read["detail"])
            cuts = [json.loads(x)["data"] for x in path.read_text(encoding="utf-8", errors="replace").splitlines() if '"session.compaction_complete"' in x[:200]] if path.exists() else []
            tools = next((len(json.loads(x)["data"].get("tools") or []) for x in path.read_text(encoding="utf-8", errors="replace").splitlines() if '"session.tool_baseline"' in x[:200]), 0) if path.exists() else 0
            bad = [wrong] if wrong else judge(task, text)
            row = {"sorte": "seule" if alone else "longue", "graine": seed, "bras": self.side, "part": self.part, "modele": self.model, "vrai_modele": read["modeles"], "tour": number, "demande": ("rappel " if recall else "") + name, "defauts": bad, "secondes": seconds,
                   "appels": [[c["lus"], c["cache"], c["ecrits"], round(c["credits"], 4)] for c in new], "credits": round(sum(c["credits"] for c in new), 4), "resumes": len(cuts), "taille": new[-1]["lus"] if new else 0, "outils": tools, "fenetre": max(map(int, re.findall(r'"(?:tokenLimit|contextWindow|maxPromptTokens|promptTokenLimit)":(\d+)', path.read_text(encoding="utf-8", errors="replace"))), default=0) if path.exists() else 0, "reponse": text[-3000:]}
            save(row)
            total += row["credits"]
            print(f"{time.strftime('%H:%M')}  {self.model:<20}{seed} {self.side:<7}{number:>3}  {row['demande']:<24}{'juste' if not bad else 'RATE '} {row['credits']:.3f} credit, {total:.2f} depuis le debut, {len(cuts)} resume(s)  {'; '.join(bad)[:120]}", flush=True)
            if not new and number == 1:
                sys.exit("Aucun credit lu. Verifier que `copilot` marche seul, connecte a votre compte, avec ce modele. Rien d'autre n'est lance.\n" + wrong)
        return total


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--modele", required=True)
    p.add_argument("--fois", type=int, default=1, help="nombre de conversations, de chaque cote")
    p.add_argument("--debut", type=int, default=901)
    p.add_argument("--bras", nargs="+", default=["sans", "avec", "resume"])
    p.add_argument("--seules", nargs="+", choices=list(TASKS), help="des demandes seules, au lieu de longues conversations")
    p.add_argument("--part", type=float, default=0.4)
    p.add_argument("--longueur", type=int, default=28)
    p.add_argument("--max-credits", type=float, default=20)
    p.add_argument("--sortie", default=HERE / "conversations.jsonl")
    p = p.parse_args()
    global LENGTH
    LENGTH = p.longueur
    if not shutil.which("copilot"):
        sys.exit("Copilot en ligne de commande est introuvable. L'installer (winget install GitHub.Copilot), puis `copilot login`.")
    base, spent = Path(tempfile.mkdtemp(prefix="conversations-")), 0
    sides = {}
    for side in p.bras:
        (base / side).mkdir()
        sides[side] = Talk(base, side, p.modele, p.part)

    def save(row):
        with open(p.sortie, "a", encoding="utf-8") as file:
            file.write(json.dumps(row, ensure_ascii=False) + "\n")
    jobs = [(seed, name) for seed in range(p.debut, p.debut + p.fois) for name in p.seules or [""]]
    for i, (seed, name) in enumerate(jobs):
        for side in p.bras[i % len(p.bras):] + p.bras[:i % len(p.bras)]:  # chacun passe en premier a son tour
            if spent >= p.max_credits:
                return print(f"Limite de {p.max_credits} credits atteinte.")
            spent += sides[side].talk(seed, save, name)
    print(f"Termine. {spent:.1f} credits.")


if __name__ == "__main__":
    main()
