"""L'etude : les memes cas, avec la boite a outils a laquelle on retire ou ajoute une piece a la fois. Vrai Copilot CLI.

  python simulation/etude.py --bras normal court boite --demandes ChercherTicket --fois 100 --sortie x.json       faux modele, aucun credit
  python simulation/etude.py --bras court boite --vrai http://127.0.0.1:8080/v1 --fois 20                          un vrai modele, servi sur ce PC

Les bras :
  normal        Copilot normal, tout branche : 76 outils de VS Code et 3 serveurs MCP
  peu           Copilot normal, seulement le serveur utile : le meilleur cas sans la boite a outils
  court         une liste d'outils courte, et les outils bruts du serveur utile
  filtre        court, avec le filtre MCP devant le serveur (2 ou 3 outils, reponses allegees)
  sous          court, avec un sous-agent, sans filtre
  boite         la boite a outils v8.6 : liste courte, sous-agent, filtre, consignes, controle final
  direct        candidat : boite, sans sous-agent. Les outils filtres des 3 serveurs sont dans la liste de l'agent
  terminal      la boite a outils actuelle, telle qu'elle est livree : les 3 serveurs MCP sont appeles depuis le terminal
  sanscontrole  terminal, sans le controle final
  sansconsigne  terminal, sans les regles generales (les lignes sur les serveurs restent)

  --suite 10    enchaine 10 demandes dans une seule conversation, et note le cout apres chacune
"""
import argparse, json, os, random, re, shutil, sys, tempfile, time, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import demandes, essais_metiers, faux_modele, moteur
from essais_metiers import Bench, compact, heard, judge, player, terminal

ARMS = ["normal", "peu", "court", "filtre", "sous", "boite", "sanscontrole", "sansconsigne", "direct", "terminal"]
NOW = {"terminal", "sanscontrole", "sansconsigne"}
CHAIN = ["ChercherTicket", "OutilPython", "Journal", "ParametreSites", "CompterTickets", "PageWeb", "MajDocument", "CodeEmbarque", "EcartsConfig", "AjoutTests"]
ONLY_MCP = {"filtre", "sous"}  # sans serveur MCP, ces bras sont les memes que « court » ou « boite »


def summing(play):
    """Quand Copilot demande le resume de la conversation, en ecrire un. Sinon, suivre le scenario, sans compter ces resumes."""
    asked = []

    def answer(request, number):
        if os.environ.get("SONDE") and number < 40:
            print("      >", number, len(request["messages"]), len(json.dumps(request)) // 4, json.dumps(request["messages"][-1])[:160], flush=True)
        if "summary of the conversation" in json.dumps(request["messages"][-1])[:3000]:
            asked.append(number)
            return {"text": "<overview>Resume de la conversation.</overview> " + "fait " * SUMMARY, "out": SUMMARY}
        return play(request, number - len(asked))
    return answer


SUMMARY = 1500  # tokens ecrits par resume


class Arm(Bench):
    def __init__(self, base, arm, endpoint=""):
        self.arm, self.endpoint, self.chained = arm, endpoint, False
        kit = arm not in ("normal", "peu")
        super().__init__(base / arm, kit, old=arm not in NOW)
        self.kit = arm in ("boite", "sous")  # le modele delegue au sous-agent
        if kit and arm != "terminal":  # « terminal » est la boite a outils telle qu'elle est livree
            self.adapt() if arm not in NOW else self.without()
            self.git("add", "-A")
            self.git("commit", "-qm", "bras " + arm)
            self.start = self.git("rev-parse", "HEAD").stdout.strip()

    def without(self):
        """La boite a outils actuelle, moins une piece."""
        hub = self.folder / ".github"
        if self.arm == "sanscontrole":
            shutil.rmtree(hub / "hooks")
        else:
            file = hub / "copilot-instructions.md"
            file.write_text(re.sub(r"<!-- eco -->.*?<!-- fin eco -->\n", "", file.read_text(encoding="utf-8"), flags=re.S), encoding="utf-8")

    def adapt(self):
        hub = self.folder / ".github"
        if self.arm in ("court", "filtre", "sous"):
            shutil.rmtree(hub / "hooks", ignore_errors=True)
        if self.arm in ("court", "filtre", "sous"):
            (hub / "copilot-instructions.md").unlink(missing_ok=True)
        self.agents = {}
        body = (hub / "agents/eco.agent.md").read_text(encoding="utf-8").split("---", 2)[2]
        for server, tools in moteur.MCP.items():
            mine = f"'{server}/*'" if self.arm == "court" else ", ".join(f"'{server}/{t}'" for t in [*tools.split(","), "search_saved_answer"])
            if self.arm in ("court", "filtre"):
                self.write(f"etude-{server}", ["read", "search", "edit", "execute"], "\nWork on the request.\n", mine)
            if self.arm == "sous":
                path = hub / f"agents/mcp-{server}.agent.md"
                path.write_text(re.sub(r"tools: \[.*?\]", f"tools: ['read', 'search', '{server}/*']", path.read_text(encoding="utf-8")), encoding="utf-8")
        base = re.sub(r"\nFor data behind.*", "", body, flags=re.S)
        if self.arm == "direct":
            self.write("eco", ["read", "search", "edit", "execute"], base, ", ".join(f"'{s}/{t}'" for s, names in moteur.MCP.items() for t in [*names.split(","), "search_saved_answer"]))
        if self.arm == "direct":
            for old in (hub / "agents").glob("mcp-*.agent.md"):
                old.unlink()
        self.write("etude", ["read", "search", "edit", "execute"] + (["agent"] if self.arm == "sous" else []), "\nWork on the request.\n", "")

    def write(self, name, tools, body, more):
        listed = ", ".join([f"'{t}'" for t in tools] + ([more] if more else []))
        (self.folder / f".github/agents/{name}.agent.md").write_text(f"---\nname: {name}\ndescription: Etude\ntools: [{listed}]\n---\n{body}", encoding="utf-8")

    def patience(self, task):
        """La premiere conversation remplit le cache du modele : sur un simple processeur, cela peut prendre une demi-heure."""
        key = task.server if self.arm == "peu" else ""
        self.warm = getattr(self, "warm", set())
        new = key not in self.warm
        self.warm.add(key)
        return 3600 if new else 1800

    def agent(self, task):
        if self.arm in ("normal", "peu"):
            return []
        if self.arm in ("boite", *NOW):
            return ["--agent", "eco" if self.chained else task.agent]
        if self.arm == "direct":
            return ["--agent", "eco"]
        if self.chained and self.arm == "court":
            return ["--agent", "etude-tickets"]
        return ["--agent", f"etude-{task.server}" if task.server and self.arm != "sous" else "etude"]

    def chain(self, seed, length):
        """Des demandes differentes, a la suite dans la meme conversation. Le cout est celui de la conversation entiere."""
        names = [n for part in range((length + 9) // 10) for n in random.Random(seed + 1000 * part).sample(CHAIN, min(10, length - 10 * part))]
        calls, marks, wrong = [], [], []
        for i, name in enumerate(names):
            row = self.one(name, seed, follow=i > 0)
            calls += self.last_calls
            marks.append(len(calls))
            print(f"      {seed} {self.arm} {i + 1} {name} : {len(self.last_calls)} appels, {row.get('credits')}, {row['defauts'][:1]}", flush=True)
            wrong += [f"{name} : {d}" for d in row["defauts"]]
        done, _, rows = compact(calls)
        spent = [round(sum(r["credits"] for r in rows[:m]), 4) for m in marks]
        return {"graine": seed, "bras": self.arm, "suite": names, "appels": done, "fins": marks, "credits": spent, "defauts": wrong}

    def one(self, name, seed, verbose=False, follow=False):
        self.git("reset", "-q", "--hard", self.start)
        self.git("clean", "-fdq")
        task = demandes.TASKS[name](seed, self.folder, self.kit)
        if self.arm in NOW:
            moteur.registry(self.folder, task.seed)
        self.put(task.files)
        if hasattr(task, "later"):
            self.put(task.later)
        names = {"normal": [*moteur.MCP, "vscode"], "peu": [task.server] if task.server else [], **{a: [] for a in NOW}}.get(self.arm, list(moteur.MCP))
        if self.chained and self.arm in ("peu", "court"):
            names = ["tickets"]  # une conversation garde ses serveurs du debut a la fin
        servers = moteur.servers(self.folder, names, self.arm not in ("normal", "peu", "court", "sous"))
        for s in servers["mcpServers"].values():
            s["args"].append(str(task.seed))
        config = self.home / "mcp.json"
        config.write_text(json.dumps(servers), encoding="utf-8")
        play = summing(player(task))
        if self.arm in NOW:
            play = terminal(play)
        server = faux_modele.Server(play) if not self.endpoint else Relay(self.endpoint)
        env = {**os.environ, "COPILOT_PROVIDER_BASE_URL": server.url, "COPILOT_MODEL": "gpt-5", "COPILOT_OFFLINE": "true", "COPILOT_HOME": str(self.home), "PYTHONUTF8": "1"}
        mark = "" if self.endpoint else "[D:demande] "
        args = [shutil.which("copilot"), "-p", mark + task.question, "--allow-all-tools", "--allow-all-paths", "--disable-builtin-mcps", "--additional-mcp-config", "@" + str(config), *self.agent(task), *(["--continue"] if follow else [])]
        begin, late = time.time(), False
        try:
            done = moteur.subprocess.run(args, cwd=self.folder, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=self.patience(task) if self.endpoint else 300)
            code, out, err = done.returncode, done.stdout, done.stderr
        except moteur.subprocess.TimeoutExpired:
            code, out, err, late = 1, "", "trop long", True
        self.last_calls = server.calls
        server.shutdown()
        server.server_close()
        row = {"graine": seed, "bras": self.arm, **({"modele": os.environ.get("MODELE", "")} if self.endpoint else {})}
        if self.endpoint:
            why = judge(task, out) if not late else ["trop long"]
            row.update(appels=server.usage(), duree=round(time.time() - begin), outils=[server.most, 0], reponse=out.strip()[-400:])
        else:
            calls, tools, rows = compact(server.calls) if server.calls else ([], [0, 0], [])
            why = task.check()
            sizes = [round(sum(len(json.dumps(m, ensure_ascii=False)) for m in c["request"]["messages"] if m["role"] in ("system", "developer")) / moteur.CHARS) for c in server.calls[:1]]
            row.update(appels=calls, outils=tools, catalogue=rows[0]["catalogue"] if rows else 0, consignes=sizes[0] if sizes else 0, credits=round(sum(r["credits"] for r in rows), 4), **({"notes": task.notes} if task.notes else {}))
        if code:
            why.append(f"code {code} : {err[-200:]}")
        if verbose:
            for c in server.calls:
                print("   ", len(c["request"].get("tools") or []), "outils |", heard(c["request"]["messages"])[-600:].replace("\n", " / "), "=>", str(c.get("answer"))[:300])
            print(out[-400:], err[-300:])
        return {**row, "defauts": why}


class Relay(faux_modele.Server):
    """Entre Copilot et un vrai modele : transmet tout, et note les tokens comptes par le modele."""

    def __init__(self, target):
        self.target, self.most, self.slow, self.limit = target.rstrip("/"), 0, True, 20
        super().__init__(self.forward)

    def forward(self, request, number):
        self.most = max(self.most, len(request.get("tools") or []))
        if number >= self.limit:
            return {"text": "Abandon : trop d'etapes.", "usage": {}}
        body = {**request, "stream": False, "temperature": 0.2, "seed": 7, "max_tokens": 1500}
        body.pop("max_completion_tokens", None)
        body.pop("stream_options", None)
        ask = urllib.request.Request(self.target + "/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
        try:
            data = json.loads(urllib.request.urlopen(ask, timeout=1400).read())
        except urllib.error.HTTPError as exc:
            return {"text": "", "error": exc.read(300).decode("utf-8", "replace"), "usage": {}}
        message = data["choices"][0]["message"]
        print(f"      appel {number} : {data.get('usage', {}).get('prompt_tokens')} tokens, {(data.get('usage', {}).get('prompt_tokens_details') or {}).get('cached_tokens')} du cache, {data.get('usage', {}).get('completion_tokens')} ecrits, {round(sum((data.get('timings') or {}).get(k, 0) for k in ('prompt_ms', 'predicted_ms')) / 1000)} s", flush=True)
        tools = []
        for c in message.get("tool_calls") or []:
            try:
                tools.append((c["function"]["name"], json.loads(c["function"]["arguments"] or "{}")))
            except ValueError:
                tools.append((c["function"]["name"], {}))
        return {"text": message.get("content") or "", "tools": tools, "usage": data.get("usage") or {}, "timings": data.get("timings") or {}, "pensee": len(message.get("reasoning_content") or "")}

    def usage(self):
        """[sous-agent ?, tokens envoyes, tokens ecrits, dont lus du cache du serveur]"""
        out = []
        for c in self.calls:
            u = (c.get("answer") or {}).get("usage") or {}
            system = " ".join(moteur.content(m) for m in c["request"]["messages"] if m["role"] in ("system", "developer"))
            out.append([int("You answer one question with the" in system), u.get("prompt_tokens", 0), u.get("completion_tokens", 0), (u.get("prompt_tokens_details") or {}).get("cached_tokens", 0)])
        return out


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--bras", nargs="+", choices=ARMS, default=ARMS)
    parser.add_argument("--demandes", nargs="+", choices=list(demandes.TASKS), default=list(demandes.TASKS))
    parser.add_argument("--fois", type=int, default=100)
    parser.add_argument("--debut", type=int, default=201, help="premiere variante. L'etude utilise 201 a 300, jamais vues avant")
    parser.add_argument("--vrai", default="", metavar="URL", help="adresse d'un vrai modele, compatible OpenAI")
    parser.add_argument("--minutes", type=float, default=300, help="s'arreter apres ce temps")
    parser.add_argument("--resume", default="", help="part de la fenetre du modele a partir de laquelle Copilot resume la conversation (0.2 = 20 %%)")
    parser.add_argument("--sortie", default="")
    parser.add_argument("--suite", type=int, default=0)
    parser.add_argument("-v", action="store_true")
    p = parser.parse_args()
    base, begin, results = Path(tempfile.mkdtemp()), time.time(), []
    if p.resume:
        os.environ["COPILOT_BACKGROUND_COMPACTION_THRESHOLD"] = p.resume
    arms = {}
    for a in p.bras:
        (base / a).mkdir()
        arms[a] = Arm(base, a, p.vrai)
    if p.suite:
        for seed in range(p.debut, p.debut + p.fois):
            for a, arm in arms.items():
                arm.chained = True
                results.append(arm.chain(seed, p.suite))
                results[-1]["resume"] = p.resume
                print(seed, a, results[-1]["credits"], results[-1]["defauts"][:3], flush=True)
        if p.sortie:
            Path(p.sortie).write_text(json.dumps(results, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
        return
    try:
        for seed in range(p.debut, p.debut + p.fois):
            for name in p.demandes:
                for a, arm in arms.items():
                    if a in ONLY_MCP and not demandes.TASKS[name].server:
                        continue
                    if time.time() - begin > p.minutes * 60:
                        raise TimeoutError
                    try:
                        row = {"demande": name, **arm.one(name, seed, p.v)}
                    except Exception as exc:  # un essai casse est un echec, pas la fin de la serie
                        row = {"demande": name, "graine": seed, "bras": a, "appels": [], "outils": [0, 0], "defauts": [f"banc : {type(exc).__name__} {exc}"[:200]]}
                    results.append(row)
                    if p.vrai and p.sortie:  # une machine peut s'arreter avant la fin
                        Path(p.sortie).write_text(json.dumps(results, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
                    if p.vrai or row["defauts"]:
                        print(f"{seed} {name:<16}{a:<13}{'rate  ' if row['defauts'] else 'reussi'} {row.get('duree', '')} s {row['appels'][:12]} {row['defauts'][:2]} {row.get('notes', '')}", flush=True)
    except TimeoutError:
        print("Temps ecoule.")
    for name in p.demandes:
        for a in p.bras:
            rows = [r for r in results if r["demande"] == name and r["bras"] == a]
            if rows:
                print(f"BILAN {name:<16}{a:<13}{sum(not r['defauts'] for r in rows):>4} reussis sur {len(rows)}   {sum(r.get('credits', 0) for r in rows) / len(rows):.3f} credit   {sum(len(r['appels']) for r in rows) / len(rows):.1f} appels")
    if p.sortie:
        Path(p.sortie).write_text(json.dumps(results, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
