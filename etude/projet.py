"""Le projet de chaque essai : une vraie application .NET (dotnet/eShop, licence MIT, 22 Mo), un petit projet Python et web, et un gros journal.

Il existe en plusieurs versions, qui ne different que par la boite a outils : sans, complete, ou complete moins une piece.
"""
import json, os, re, shutil, signal, subprocess, sys, tempfile, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ESHOP = "f75cb1d7f56b6a65dbe0eb578a3e8317a542d6bd"
SERVERS = {"tickets": "lister_tickets,lire_ticket", "wiki": "chercher_pages,lire_page", "pipelines": "lister_executions,lire_journal"}
PIECES = ("liste", "regles", "controle", "filtre")


def run(args, **kw):
    return subprocess.run([str(a) for a in args], capture_output=True, text=True, encoding="utf-8", errors="replace", **{"timeout": 300, **kw})


def copilot():
    """Le programme a lancer. Sous Windows, `copilot` est un .cmd, qui coupe un message au premier retour a la ligne : on lance donc Node directement."""
    found = shutil.which("copilot")
    if found and found.lower().endswith((".cmd", ".ps1", ".bat")):
        package = Path(found).parent / "node_modules/@github/copilot"
        start = json.loads((package / "package.json").read_text(encoding="utf-8"))["bin"]
        return [shutil.which("node"), str(package / (start if isinstance(start, str) else start["copilot"]))]
    return [found]


def clean_env():
    """L'environnement, sans ce qui menerait Copilot au programme de l'etude."""
    return {k: v for k, v in os.environ.items() if not k.startswith(("GITHUB_", "RUNNER_", "ACTIONS_", "INPUT_"))}


def bounded(args, limit, watch=None, **kw):
    """Lance un programme et tout ce qu'il lance. Au bout de `limit` secondes, ou quand `watch` rend vrai, tout est arrete, aussi sous Windows ou `copilot` est un .cmd."""
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        p = subprocess.Popen([str(a) for a in args], stdin=subprocess.DEVNULL, stdout=out, stderr=err, start_new_session=os.name != "nt", **kw)
        end, code = time.time() + limit, None
        while code is None and time.time() < end and not (watch and watch()):
            try:
                code = p.wait(min(15 if watch else limit, max(.1, end - time.time())))
            except subprocess.TimeoutExpired:
                pass
        if code is None:
            if os.name == "nt":
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True, timeout=60)
            else:
                os.killpg(p.pid, signal.SIGKILL)
            p.wait(60)
        texts = []
        for file in (out, err):
            file.seek(0)
            texts.append(file.read().decode("utf-8", "replace"))
    return code, texts[0], texts[1]


class Project:
    """Un dossier Git, remis a zero avant chaque cas. `without` : la piece retiree de la boite a outils."""

    def __init__(self, base, name, kit, without=""):
        assert without in ("", *PIECES)
        self.folder, self.kit, self.without, self.seed = Path(base) / name, kit, without, Path(base) / f"graine-{name}.txt"
        self.seed.write_text("1", encoding="utf-8")
        shutil.copytree(self.eshop(), self.folder, ignore=shutil.ignore_patterns(".git", "img", ".github"))
        for file, text in json.loads((HERE / "boutique.json").read_text(encoding="utf-8")).items():
            self.write(file, text)
        self.write("journaux/exploitation.log", "".join(f"2026-12-{1 + i // 1500:02d} {i // 60 % 24:02d}:{i % 60:02d} {'ERROR' if i % 997 == 0 else 'INFO '} module={i % 23} vehicule=V{i % 310} message=position recue\n" for i in range(40000)))
        self.git("init", "-q")
        if kit:
            self.install()
        self.git("add", "-A", "-f")
        self.git("commit", "-qm", "depart")
        self.start = self.git("rev-parse", "HEAD").stdout.strip()

    @staticmethod
    def eshop():
        source = Path(tempfile.gettempdir()) / f"eshop-{ESHOP[:8]}"
        if not source.exists():
            for args in (["init", "-q", source], ["-C", source, "fetch", "-q", "--depth", "1", "https://github.com/dotnet/eShop", ESHOP], ["-C", source, "checkout", "-q", "FETCH_HEAD"]):
                subprocess.run(["git", *map(str, args)], check=True)
        return source

    def install(self):
        """L'installateur, comme chez vous, puis le retrait de la piece etudiee."""
        self.write(".github/eco/config.json", json.dumps({"tests": [{"paths": ["metier"], "command": "python -m unittest discover -q -s metier"}, {"paths": ["boutique", "tests"], "command": "python -m unittest -q"}]}))
        home = self.folder.parent / "maison"  # vos propres reglages Copilot ne changent pas
        home.mkdir(exist_ok=True)
        done = run([sys.executable, "-X", "utf8", ROOT / "kit/installer.py", self.folder], env={**os.environ, "HOME": str(home), "USERPROFILE": str(home)})
        assert not done.returncode, done.stdout + done.stderr
        hub = self.folder / ".github"
        if self.without != "filtre":
            self.write(".vscode/mcp.json", json.dumps({"servers": {s: {"command": sys.executable, "args": self.server(s)} for s in SERVERS}}))
            for name, tools in SERVERS.items():
                done = run([sys.executable, "-X", "utf8", ".github/eco/mcp_econome.py", "brancher", name, "--outils", tools], cwd=self.folder)
                assert not done.returncode, done.stdout + done.stderr
        if self.without == "liste":
            for path in (hub / "agents").glob("*.agent.md"):
                path.write_text(re.sub(r"\ntools: .*", "", path.read_text(encoding="utf-8")), encoding="utf-8")
        if self.without == "filtre":  # les serveurs restent branches a Copilot, avec tout leur catalogue
            for name in ("eco", "donnees"):
                path = hub / f"agents/{name}.agent.md"
                text = path.read_text(encoding="utf-8")
                path.write_text(re.sub(r"\n\nFor data behind.*", "\n", text, flags=re.S).replace("'execute']", "'execute', " + ", ".join(f"'{s}/*'" for s in SERVERS) + "]"), encoding="utf-8")
        if self.without == "regles":
            path = hub / "copilot-instructions.md"
            path.write_text(re.sub(r"<!-- eco -->.*?<!-- fin eco -->\n", "", path.read_text(encoding="utf-8"), flags=re.S), encoding="utf-8")
        if self.without == "controle":
            shutil.rmtree(hub / "hooks")

    def write(self, name, text):
        path = self.folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))

    def git(self, *a):
        return run(["git", "-C", self.folder, "-c", "user.name=essai", "-c", "user.email=essai@example.com", "-c", "core.autocrlf=false", "-c", "gc.auto=0", *a])

    def server(self, name):
        return ["-X", "utf8", str(HERE / "serveur.py"), name, "@" + str(self.seed)]

    def ready(self, task):
        """Remet le projet a zero, puis pose les fichiers du cas."""
        self.git("reset", "-q", "--hard", self.start)
        self.git("clean", "-fdxq")
        self.seed.write_text(str(task.seed), encoding="utf-8")
        for files in filter(None, (task.files, task.later)):
            for name, text in files.items():
                self.write(name, text)
            self.git("add", "-A", "-f")
            self.git("commit", "-qm", "variante", "--allow-empty")

    def changes(self):
        """Ce que Copilot a change dans les fichiers."""
        self.git("add", "-A")
        return self.git("diff", "--cached", "HEAD").stdout[:20000]

    def attached(self, needed):
        """Les serveurs branches directement a Copilot : ceux qu'il faut, sans la boite a outils ou sans son filtre."""
        names = [] if self.kit and self.without != "filtre" else needed
        return {"mcpServers": {s: {"type": "local", "command": sys.executable, "args": self.server(s), "tools": ["*"]} for s in names}}
