"""Cent variantes de chaque demande des metiers, dans le vrai Copilot CLI, avec et sans la boite a outils. Aucun credit.

  python simulation/essais_metiers.py Journal PageWeb --fois 100 --sortie resultats.json
  python simulation/essais_metiers.py ChercherTicket --graine 17 -v       une seule variante, en detail
  python simulation/essais_metiers.py PageWeb Journal --fois 100 --reel gpt-6-luna --max-credits 100
        les memes essais avec un VRAI modele, sur votre compte Copilot : depense de vrais credits, s'arrete a la limite

Pour chaque essai : la reponse ou les fichiers sont controles, et chaque appel au modele est mesure.
"""
import argparse, json, os, re, shutil, sys, tempfile, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import faux_modele, moteur
from demandes import SHELL, TASKS, TEST

KIT = "python .github/eco/mcp_econome.py"


def heard(messages):
    """Tout ce que Copilot a envoye depuis la derniere reponse du modele."""
    last = max((i for i, m in enumerate(messages) if m["role"] == "assistant"), default=-1)
    texts = []
    for m in messages[last + 1:]:
        c = m.get("content")
        texts.append(c if isinstance(c, str) else "\n".join(p.get("text", "") for p in c or [] if isinstance(p, dict)))
    return "\n".join(texts).replace("\r\n", "\n")


def player(task):
    """Fait jouer la demande : un generateur pour l'agent, un pour le sous-agent. Un meme appel, repete par Copilot, recoit la meme reponse."""
    going, given = {}, {}

    def answer(request, number):
        messages = request["messages"]
        marks = [m for x in messages if x["role"] == "user" for m in re.findall(r"\[D:(\w+)\]", moteur.content(x))]
        if not marks:
            return {"text": "Fini.", "out": 20}
        who, index = marks[-1], sum(m["role"] == "assistant" for m in messages)
        if (who, index) in given:
            return given[who, index]
        try:
            if who not in going:
                going[who] = task.sub() if who == "sous" else task.play()
                step = next(going[who])
            else:
                step = going[who].send(heard(messages))
            out, text, tools = step
            if who != "sous" and not tools and not task.said:
                task.said = text
            elif who != "sous" and not tools:
                task.after = text
        except StopIteration:
            out, text, tools = 20, "Fini.", []
        given[who, index] = {"text": text, "tools": tools, "out": out}
        return given[who, index]
    return answer


def command(name, args):
    """L'appel d'un outil MCP, ecrit comme une commande."""
    if name.endswith("-search_saved_answer"):
        return f"{KIT} fouiller {args['ref']} " + " ".join('"' + w.replace('"', "").replace("|", "").strip() + '"' for w in [args.get("query", "")] if w)
    server, tool = name.split("-", 1)
    show = lambda v: ",".join(map(str, v)) if isinstance(v, list) else str(v)
    return f"{KIT} appel {server} {tool} " + " ".join(f'"{k}={show(v)}"' for k, v in args.items())


def terminal(play):
    """Le meme modele, mais il appelle les serveurs MCP depuis le terminal."""
    def answer(request, number):
        a = play(request, number)
        return {**a, "tools": [(SHELL, {"command": command(n, x), "description": "Serveur"}) if re.match(r"(tickets|wiki|pipelines)-", n) else (n, x) for n, x in a.get("tools", [])]}
    return answer


def compact(calls):
    """[(0 pour l'agent, 1 pour le sous-agent), tokens nouveaux, tokens ecrits] pour chaque appel, et le nombre d'outils."""
    _, rows = moteur.bill(calls)
    sub = [bool(re.search(r"\[D:sous\]", " ".join(moteur.content(m) for m in c["request"]["messages"] if m["role"] == "user"))) for c in calls]
    return [[int(s), r["nouveau"], r["ecrit"]] for s, r in zip(sub, rows)], [max([r["outils"] for s, r in zip(sub, rows) if s == who], default=0) for who in (False, True)], rows


def judge(task, said):
    """Controle d'un vrai modele : le test du projet, ou les mots attendus dans la reponse."""
    wanted = task.truth()
    if wanted is None:
        done = moteur.run([sys.executable, *TEST.split()[1:]], cwd=task.folder)
        return [] if done.returncode == 0 else ["le test du projet echoue"]
    flat = " ".join(said.replace("\u00a0", " ").replace("\u202f", "").replace("`", "").replace("*", "").split())
    lost = [w for w in wanted if not re.search(rf"(?<![\w-]){re.escape(w)}(?!\w)", flat)]
    return [f"absent de la reponse : {', '.join(lost[:4])}"] if lost else []


def real_credits(home, begin):
    """Credits des conversations commencees depuis `begin`, lus dans les fichiers de Copilot."""
    sys.path.insert(0, str(moteur.ROOT / "kit"))
    import sessions
    found = [sessions.read_session(p) for p in (home / "session-state").glob("*/events.jsonl") if p.stat().st_mtime >= begin]
    return sum(s["credits"] for s in found if s)


class Bench:
    def __init__(self, base, kit, real="", old=False):
        self.real, self.old = real, old
        self.kit, self.folder, self.home = kit, base / ("avec" if kit else "sans"), base / f"home-{kit}"
        moteur.company(self.folder, kit, old)
        if kit:
            config = json.loads((self.folder / ".github/eco/config.json").read_text(encoding="utf-8-sig"))
            config["tests"] = [{"paths": ["metier"], "command": TEST}]
            (self.folder / ".github/eco/config.json").write_text(json.dumps(config), encoding="utf-8")
        self.git("add", "-A")
        self.git("commit", "-qm", "metiers")
        self.start = self.git("rev-parse", "HEAD").stdout.strip()
        self.home.mkdir()
        mine = Path.home() / ".copilot/config.json"
        known = json.loads(re.sub(r"^\s*//.*$", "", mine.read_text(encoding="utf-8-sig"), flags=re.M)) if real and mine.exists() else {}  # le compte deja connecte
        (self.home / "config.json").write_text(json.dumps({**known, "trustedFolders": [str(self.folder)], "banner": "never"}), encoding="utf-8")

    def git(self, *a):
        return moteur.run(["git", "-C", str(self.folder), "-c", "user.name=essai", "-c", "user.email=essai@example.com", "-c", "core.autocrlf=false", "-c", "gc.auto=0", *a])

    def put(self, files):
        for name, text in files.items():
            path = self.folder / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(text.encode("utf-8"))
        self.git("add", "-A")
        self.git("commit", "-qm", "variante", "--allow-empty")

    def run(self, name, seed, verbose=False):
        self.git("reset", "-q", "--hard", self.start)
        self.git("clean", "-fdq")
        task = TASKS[name](seed, self.folder, self.old)
        if self.kit and not self.old:
            moteur.registry(self.folder, task.seed)
        self.put(task.files)
        if hasattr(task, "later"):
            self.put(task.later)
        config = self.home / "mcp.json"
        servers = moteur.servers(self.folder, [] if self.kit and not self.old else list(moteur.MCP) if self.kit else [task.server] if task.server else [], self.kit)
        for s in servers["mcpServers"].values():
            s["args"].append(str(task.seed))
        config.write_text(json.dumps(servers), encoding="utf-8")
        if self.real:
            return self.run_real(task, config)
        play = player(task)
        server = faux_modele.Server(terminal(play) if self.kit and not self.old else play)
        env = {**os.environ, "COPILOT_PROVIDER_BASE_URL": server.url, "COPILOT_MODEL": "gpt-5", "COPILOT_OFFLINE": "true", "COPILOT_HOME": str(self.home), "PYTHONUTF8": "1"}
        args = [shutil.which("copilot"), "-p", f"[D:demande] {task.question}", "--allow-all-tools", "--allow-all-paths", "--disable-builtin-mcps", "--additional-mcp-config", "@" + str(config)] + (["--agent", task.agent] if self.kit else [])
        done = moteur.run(args, cwd=self.folder, env=env)
        server.shutdown()
        server.server_close()
        calls, tools, rows = compact(server.calls) if server.calls else ([], [0, 0], [])
        try:
            why = task.check()
        except Exception as exc:
            why = [f"controle impossible : {type(exc).__name__} {exc}"]
        if done.returncode:
            why.append(f"Copilot a rendu le code {done.returncode} : {done.stderr[-200:]}")
        if self.kit and tools[0] > 16:
            why.append(f"{tools[0]} outils envoyes par l'agent")
        if verbose:
            for c, r in zip(server.calls, rows):
                print("  ", r, "|", heard(c["request"]["messages"])[-500:].replace("\n", " / "), "=>", [(t[0], str(t[1])[:120]) for t in c["answer"].get("tools", [])] or c["answer"].get("text", "")[:100])
            print(done.stdout[-300:], done.stderr[-300:])
        return {"graine": seed, "defauts": why, "appels": calls, "outils": tools, "catalogue": rows[0]["catalogue"] if rows else 0, "credits": round(sum(r["credits"] for r in rows), 4), **({"notes": task.notes} if task.notes else {})}


    def run_real(self, task, config):
        begin = time.time()
        args = [shutil.which("copilot"), "-p", task.question, "--model", self.real, "--allow-all-tools", "--allow-all-paths", "--disable-builtin-mcps", "--additional-mcp-config", "@" + str(config)] + (["--agent", task.agent] if self.kit else [])
        done = moteur.run(args, cwd=self.folder, env={**os.environ, "COPILOT_HOME": str(self.home), "PYTHONUTF8": "1"})
        why = [f"Copilot a rendu le code {done.returncode} : {done.stderr[-300:]}"] if done.returncode else judge(task, done.stdout)
        return {"graine": task.seed, "defauts": why, "appels": [], "credits": round(real_credits(self.home, begin), 4)}


def series(p, benches):
    """Vrais essais, un avec et un sans a chaque tour : si la limite coupe la serie, les deux cotes ont le meme nombre d'essais."""
    spent, rows = 0, {}
    for seed in range(p.debut, p.debut + p.fois):
        for name in p.demandes or TASKS:
            for setting, bench in benches.items():
                row = bench.run(name, seed)
                rows.setdefault(name, {}).setdefault(setting, []).append(row)
                spent += row["credits"]
                print(f"{seed:>4} {name:<16}{setting:<8}{'reussi' if not row['defauts'] else 'RATE  '} {row['credits']:.3f} credit   total {spent:.1f}   {'; '.join(row['defauts'])[:120]}", flush=True)
                if row["defauts"] and row["credits"] == 0:
                    sys.exit("Aucun credit lu : verifier que `copilot` marche seul, connecte a votre compte, avec ce modele. Rien d'autre n'est lance.")
            if spent >= p.max_credits:
                break
        if p.sortie:
            Path(p.sortie).write_text(json.dumps(rows, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        if spent >= p.max_credits:
            print(f"Limite de {p.max_credits} credits atteinte.")
            break
    for name, both in rows.items():
        for setting, done in both.items():
            print(f"{name:<16}{setting:<8}{sum(not r['defauts'] for r in done):>4} reussis sur {len(done)}   {sum(r['credits'] for r in done) / len(done):.3f} credit")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("demandes", nargs="*", choices=[*TASKS, []], help="toutes par defaut")
    parser.add_argument("--fois", type=int, default=100)
    parser.add_argument("--debut", type=int, default=601, help="premiere variante (601 : la serie publiee. 1 a 500 ont servi a la mise au point et aux versions precedentes)")
    parser.add_argument("--graine", type=int)
    parser.add_argument("--sortie", default="")
    parser.add_argument("--reel", default="", metavar="MODELE", help="un vrai modele : depense vos credits")
    parser.add_argument("--max-credits", type=float, default=20, help="avec --reel : s'arreter la (20)")
    parser.add_argument("-v", action="store_true")
    p = parser.parse_args()
    base = Path(tempfile.mkdtemp())
    benches = {"normal": Bench(base, False, p.reel), "boite": Bench(base, True, p.reel)}
    if p.reel:
        return series(p, benches)
    results = {}
    for name in p.demandes or TASKS:
        for setting, bench in benches.items():
            begin = time.time()
            rows = [bench.run(name, s, p.v) for s in ([p.graine] if p.graine is not None else range(p.debut, p.debut + p.fois))]
            results.setdefault(name, {})[setting] = rows
            bad = [r for r in rows if r["defauts"]]
            print(f"{name:<16}{setting:<8}{len(rows) - len(bad):>4} reussis sur {len(rows)}   {sum(r['credits'] for r in rows) / len(rows):.3f} credit   {(time.time() - begin) / len(rows):.1f} s par essai", flush=True)
            for r in bad[:6]:
                print("     graine", r["graine"], r["defauts"][:2], r.get("notes", ""), r["appels"][:8], flush=True)
    if p.sortie:
        Path(p.sortie).write_text(json.dumps(results, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
