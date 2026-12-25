"""Les 20 types de demandes des metiers. Chacune existe en autant de variantes que voulu : la graine change les fichiers, les donnees et les gestes du modele.

Une demande donne : ses fichiers de depart, ce que fait le faux modele, et le controle de la reponse.
Le faux modele fait les MEMES gestes avec et sans la boite a outils. Seul change ce qu'elle impose : le sous-agent pour les serveurs MCP, et le controle final.
Il est obeissant : il fait ce que les messages lui demandent, et sa reponse est calculee sur ce qu'il a vraiment recu.
"""
import json, os, re
from pathlib import Path
import donnees

SHELL = "powershell" if os.name == "nt" else "bash"
TEST = "python -m unittest discover -q -s metier"
ERROR, SELF_TEST = 0.30, 0.70  # suppose : le modele se trompe une fois sur trois environ, et lance lui-meme les tests sept fois sur dix
REPO = ["src/Ordering.API/Apis/OrdersApi.cs", "src/Ordering.Domain/AggregatesModel/OrderAggregate/Order.cs", "src/Catalog.API/Apis/CatalogApi.cs", "src/Ordering.API/Application/Commands/CancelOrderCommandHandler.cs",
        "src/Ordering.Infrastructure/OrderingContext.cs", "src/Basket.API/Grpc/BasketService.cs", "src/Webhooks.API/Apis/WebHooksApi.cs", "src/Ordering.API/Application/Commands/CreateOrderCommandHandler.cs", "src/Ordering.API/Application/Queries/OrderQueries.cs"]
NAMES = ["Traction", "Freinage", "Portes", "Radio", "Affichage", "Energie", "Capteurs", "Localisation"]


def records(text):
    """Les fiches JSON lues dans une reponse, sous n'importe laquelle de ses formes."""
    out, decoder = [], json.JSONDecoder()
    for start in re.finditer(r"^\s*(?=[\[{])", text, re.M):
        try:
            data, _ = decoder.raw_decode(text[start.end():])
        except ValueError:
            continue
        if isinstance(data, dict) and set(data) == {"columns", "rows"}:
            data = [dict(zip(data["columns"], row)) for row in data["rows"]]
        elif isinstance(data, dict):
            data = next((v for v in data.values() if isinstance(v, list) and v and isinstance(v[0], dict)), [data] if "id" in data else [])
        rows = [x for x in data if isinstance(x, dict)] if isinstance(data, list) else []
        if len(rows) > len(out):
            out = rows
    return out


class Task:
    """Base. `play` est un generateur : il donne une etape (tokens ecrits, texte, outils) et recoit ce que Copilot a repondu."""
    server = None
    agent = "eco"

    def __init__(self, seed, folder=None, kit=False):
        self.seed, self.folder, self.kit = seed, Path(folder or "."), kit
        self.r = donnees.dice(type(self).__name__, seed)   # le contenu
        self.g = donnees.dice("gestes-" + type(self).__name__, seed)  # les gestes : les memes avec et sans la boite a outils
        self.files, self.said, self.notes = {}, "", {}
        self.build()

    # ---- gestes
    def out(self, usual):
        return max(60, int(usual * self.g.lognormvariate(0, 0.35)))

    def view(self, name, lines=None):
        return ("view", {"path": str(self.folder / name), **({"view_range": lines} if lines else {})})

    def grep(self, pattern, where=".", before=0):
        path = where if re.match(r"/|[A-Za-z]:\\", str(where)) else str(self.folder / where)
        return ("grep", {"pattern": pattern, "paths": path, "output_mode": "content", "-n": True, **({"-B": before} if before else {})})

    def shell(self, command):
        return (SHELL, {"command": command, "description": "Verifier"})

    def change(self, name, old, new):
        return ("edit", {"path": str(self.folder / name), "old_str": old, "new_str": new}) if old else ("create", {"path": str(self.folder / name), "file_text": new})

    def look_around(self, most=2):
        """Lire un peu le reste du projet, comme le fait un vrai modele."""
        for name in self.g.sample(REPO, self.g.randint(0, most)):
            yield self.out(170), "", [self.view(name)]

    def delegate(self, question):
        seen = yield self.out(200), "", [("task", {"description": f"Lire {self.server}", "prompt": f"[D:sous] {question}", "agent_type": f"MCP {self.server}", "name": self.server})]
        found = re.search(r"agent_id[\"':\s]+([\w-]+)", seen)
        for _ in range(4):
            if not found or "completed" in seen.lower() or not re.search(r"background|running", seen, re.I):
                break
            seen = yield 60, "", [("read_agent", {"agent_id": found[1], "wait": True, "timeout": 30})]
        return seen

    def saved(self, seen):
        """Une reponse trop longue est rangee : par le filtre (ref) ou par Copilot (fichier)."""
        ref = re.search(r"\b(?:ref|fouiller) (r\d+)", seen)
        path = re.search(r"([A-Za-z]:\\[^\s\"']+?\.txt|/[^\s\"']+?\.txt)", seen)
        return ("ref", ref[1]) if ref else ("fichier", path[1]) if path else (None, None)

    def dig(self, seen, word, before=0, **more):
        """Chercher un mot dans la reponse rangee."""
        kind, where = self.saved(seen)
        if kind == "ref":
            return (yield self.out(100), "", [(f"{self.server}-search_saved_answer", {"ref": where, "query": word, **more})])
        if kind == "fichier":
            return (yield self.out(100), "", [self.grep(word, where, before)])
        return seen

    # ---- a definir
    def build(self):
        pass

    def play(self):
        raise NotImplementedError

    def sub(self):
        raise NotImplementedError

    def check(self):
        """Liste des defauts. Vide si la demande est reussie."""
        return []

    def truth(self):
        """Pour un vrai modele, qui ecrit comme il veut : les mots que sa reponse doit contenir. None : lancer le test du projet."""
        return None


# ---------------------------------------------------------------- modifier du code ou des fichiers, avec un test

class Edit(Task):
    """`fixes` : (fichier, avant, apres, version fausse). Une erreur possible du modele : une des corrections est fausse ou oubliee."""

    def play(self):
        yield self.out(170), "", [self.grep(self.word, "metier")]
        yield from self.look_around()
        names = list(dict.fromkeys(f[0] for f in self.fixes if f[1]))
        reads = [self.view(n) for n in names + self.also]
        if self.g.random() < 0.7:
            yield self.out(200), "", reads
        else:  # un modele qui lit les fichiers un par un
            for one in reads:
                yield self.out(150), "", [one]
        yield from self.write()

    def write(self):
        wrong = self.g.randrange(len(self.fixes)) if self.g.random() < ERROR else None
        checks = self.g.random() < SELF_TEST
        self.notes = {"erreur": wrong is not None, "teste": checks}
        edits = [self.change(n, old, bad if i == wrong else new) for i, (n, old, new, bad) in enumerate(self.fixes) if not (i == wrong and bad is None)]
        repair = [] if wrong is None else [self.change(self.fixes[wrong][0], *((self.fixes[wrong][3], self.fixes[wrong][2]) if self.fixes[wrong][3] else self.fixes[wrong][1:3]))]
        seen = yield self.out(self.words), "", edits
        if checks:
            seen = yield 150, "", [self.shell(TEST)]
            if repair and re.search(r"FAILED|AssertionError", seen):
                yield self.out(500), "", repair
                repair = []
                yield 150, "", [self.shell(TEST)]
        seen = yield self.out(400), "C'est fait.", []
        if repair and re.search(r"FAILED|AssertionError", seen):  # le controle final de la boite a outils renvoie l'agent
            self.notes["rattrape"] = True
            yield self.out(500), "", repair
            yield self.out(250), "Corrige apres l'echec du test.", []

    def check(self):
        out = []
        for name, old, new, _ in self.fixes:
            path = self.folder / name
            if not path.exists() or new not in path.read_text(encoding="utf-8"):
                out.append(f"{name} : correction absente")
        return out


def tester(body):
    """Le test du projet. Il lit les fichiers : rien n'est compile, meme en C#, en C ou en Bicep."""
    return "import json, re, sys, unittest\nfrom pathlib import Path\nHERE = Path(__file__).resolve().parent\nread = lambda n: (HERE / n).read_text(encoding='utf-8')\n\n\nclass Controle(unittest.TestCase):\n" + "\n".join(
        f"    def test_{i}(self):\n        {line}\n" for i, line in enumerate(body))


class RegleDotnet(Edit):
    title, goal = "Règle métier en C#", "La borne exacte est refusée par erreur, dans la règle et dans son message."
    words, also = 1200, []

    def build(self):
        self.word = n = self.r.choice(NAMES)
        limit = self.r.randint(20, 400)
        body = "\n".join(f"    public bool Etape{i}(int v) => v != {self.r.randint(1, 999)};" for i in range(self.r.randint(5, 120)))
        self.files = {f"metier/Regles/Limite{n}.cs": f"namespace Metier.Regles;\n\npublic class Limite{n}\n{{\n    public const int Maximum = {limit};\n    public bool Accepte(int valeur) => valeur < Maximum;\n{body}\n}}\n",
                      f"metier/Regles/Messages{n}.cs": f"namespace Metier.Regles;\n\npublic static class Messages{n}\n{{\n    public const string Refus = \"La valeur doit rester sous {limit}\";\n}}\n",
                      "metier/test_metier.py": tester([f"self.assertIn('valeur <= Maximum', read('Regles/Limite{n}.cs'))", f"self.assertIn('au plus {limit}', read('Regles/Messages{n}.cs'))"])}
        self.fixes = [(f"metier/Regles/Limite{n}.cs", "valeur < Maximum", "valeur <= Maximum", "valeur > Maximum"), (f"metier/Regles/Messages{n}.cs", f"doit rester sous {limit}", f"vaut au plus {limit}", None)]
        self.question = f"La limite {n} refuse la valeur exacte. Elle doit etre acceptee, et le message doit le dire."


class OutilPython(Edit):
    title, goal = "Corriger un outil Python", "Une conversion fausse, présente dans deux modules."
    words, also = 900, ["metier/test_metier.py"]

    def build(self):
        self.word = "convertir"
        k = self.r.choice([10, 60, 100, 1000, 3600])
        extra = "\n\n".join(f"def etape_{i}(ligne):\n    return ligne.split(';')[{i % 7}].strip()" for i in range(self.r.randint(5, 90)))
        self.files = {"metier/__init__.py": "", "metier/unites.py": f"def convertir(valeur):\n    return valeur * {k}\n\n\n{extra}\n", "metier/rapport.py": f"def total(valeurs):\n    return sum(v * {k} for v in valeurs)\n",
                      "metier/test_metier.py": tester([f"sys.path.insert(0, str(HERE)); import unites; self.assertEqual(unites.convertir({k * 7}), 7)", f"sys.path.insert(0, str(HERE)); import rapport; self.assertEqual(rapport.total([{k}, {k * 2}]), 3)"])}
        self.fixes = [("metier/unites.py", f"valeur * {k}", f"valeur / {k}", f"valeur // {k + 1}"), ("metier/rapport.py", f"v * {k} for", f"v / {k} for", None)]
        self.question = "Les valeurs converties sont bien trop grandes. Corrige partout."


class PageWeb(Edit):
    title, goal = "Modifier une page web", "Renommer un champ dans le HTML, le JavaScript et le CSS."
    words, also = 1000, []

    def build(self):
        self.word = old = self.r.choice(["vitesse", "tension", "pression", "courant"])
        new = old + "_max"
        rows = "\n".join(f"  <tr><td>Ligne {i}</td><td>{self.r.randint(1, 999)}</td></tr>" for i in range(self.r.randint(10, 200)))
        self.files = {"metier/page.html": f"<form>\n  <input id=\"champ-{old}\">\n</form>\n<table>\n{rows}\n</table>\n", "metier/page.js": f"const champ = document.querySelector('#champ-{old}');\nchamp.addEventListener('change', () => console.log(champ.value));\n",
                      "metier/page.css": f"#champ-{old} {{ width: 12rem; }}\n", "metier/test_metier.py": tester([f"self.assertIn('champ-{new}', read('page.{e}'))" for e in ("html", "js", "css")])}
        self.fixes = [("metier/page.html", f"champ-{old}", f"champ-{new}", f"champ_{new}"), ("metier/page.js", f"champ-{old}", f"champ-{new}", None), ("metier/page.css", f"champ-{old}", f"champ-{new}", None)]
        self.question = f"Renomme le champ {old} en {new} dans toute la page."


class CodeEmbarque(Edit):
    title, goal = "Corriger du C embarqué", "Un délai donné en secondes et utilisé en millisecondes."
    words, also = 900, []

    def build(self):
        n = self.r.choice(NAMES).upper()
        self.word = f"DELAI_{n}"
        s = self.r.randint(2, 60)
        regs = "\n".join(f"#define REG_{n}_{i} 0x{self.r.randint(4096, 65535):04X}u" for i in range(self.r.randint(10, 250)))
        self.files = {"metier/delais.h": f"#ifndef DELAIS_H\n#define DELAIS_H\n#define DELAI_{n} {s}\n{regs}\n#endif\n", "metier/tache.c": f"#include \"delais.h\"\n\nvoid tache(void)\n{{\n    attendre_ms(DELAI_{n});\n}}\n",
                      "metier/test_metier.py": tester([f"self.assertRegex(read('delais.h'), r'DELAI_{n}_MS {s * 1000}u')", f"self.assertIn('attendre_ms(DELAI_{n}_MS)', read('tache.c'))"])}
        self.fixes = [("metier/delais.h", f"#define DELAI_{n} {s}\n", f"#define DELAI_{n}_MS {s * 1000}u\n", f"#define DELAI_{n}_MS {s * 100}u\n"), ("metier/tache.c", f"attendre_ms(DELAI_{n})", f"attendre_ms(DELAI_{n}_MS)", None)]
        self.question = f"La tache {n} n'attend presque pas : le delai est en secondes, la fonction attend des millisecondes. Mets le delai en millisecondes, avec l'unite dans le nom."


class Deploiement(Edit):
    title, goal = "Changer un déploiement", "Un port à changer dans le YAML, le script PowerShell et la notice."
    words, also = 900, []

    def build(self):
        old, new = self.r.sample(range(5000, 9000), 2)
        self.word = str(old)
        env = "\n".join(f"        - name: PARAM_{i}\n          value: \"{self.r.randint(1, 9)}\"" for i in range(self.r.randint(5, 80)))
        self.files = {"metier/deploy.yaml": f"spec:\n  containers:\n    - name: passerelle\n      ports:\n        - containerPort: {old}\n      env:\n{env}\n", "metier/deploy.ps1": f"param([string]$Cible)\nTest-NetConnection $Cible -Port {old}\n",
                      "metier/DEPLOIEMENT.md": f"# Deploiement\n\nLe service ecoute sur le port {old}.\n", "metier/test_metier.py": tester([f"self.assertIn('{new}', read('{f}')); self.assertNotIn('{old}', read('{f}'))" for f in ("deploy.yaml", "deploy.ps1", "DEPLOIEMENT.md")])}
        self.fixes = [("metier/deploy.yaml", f"containerPort: {old}", f"containerPort: {new}", f"containerPort: {new + 1}"), ("metier/deploy.ps1", f"-Port {old}", f"-Port {new}", None), ("metier/DEPLOIEMENT.md", f"port {old}", f"port {new}", None)]
        self.question = f"Le service passe du port {old} au port {new}. Change le deploiement."


class Infrastructure(Edit):
    title, goal = "Changer l'infrastructure Azure", "Une taille de machine, dans le modèle Bicep et deux fichiers de paramètres."
    words, also = 900, ["metier/main.bicep"]

    def build(self):
        old, new = self.r.sample(["B1", "S1", "P0v3", "P1v3", "P2v3"], 2)
        self.word = "taille"
        res = "\n".join(f"resource stockage{i} 'Microsoft.Storage/storageAccounts@2023-05-01' existing = {{\n  name: 'st{self.r.randint(1000, 9999)}{i}'\n}}" for i in range(self.r.randint(1, 60)))
        self.files = {"metier/main.bicep": f"param taille string\n\nresource plan 'Microsoft.Web/serverfarms@2023-12-01' = {{\n  name: 'plan-metier'\n  location: resourceGroup().location\n  sku: {{ name: taille }}\n}}\n{res}\n",
                      **{f"metier/{e}.bicepparam": f"using './main.bicep'\nparam taille = '{old}'\n" for e in ("recette", "production")}, "metier/test_metier.py": tester([f"self.assertIn(\"taille = '{new}'\", read('{e}.bicepparam'))" for e in ("recette", "production")])}
        self.fixes = [("metier/recette.bicepparam", f"'{old}'", f"'{new}'", f"'{new}-x'"), ("metier/production.bicepparam", f"'{old}'", f"'{new}'", None)]
        self.question = f"Passe le plan App Service de {old} a {new}, en recette et en production."


class ParametreSites(Edit):
    title, goal = "Changer un paramètre sur plusieurs sites", "Tous les sites changent, sauf ceux qui ont une dérogation."
    words, also = 1100, []

    def build(self):
        self.word = key = self.r.choice(["periode_ms", "seuil_alarme", "nb_reprises", "delai_radio"])
        old, new = self.r.sample(range(10, 900), 2)
        sites = self.r.sample(range(1, 60), self.r.randint(3, 8))
        spared = set(self.r.sample(sites, self.r.randint(1, len(sites) - 2)))
        self.fixes, tests = [], []
        for s in sites:
            name = f"metier/sites/site-{s:02d}.json"
            fields = {f"option_{i}": self.r.randint(0, 99) for i in range(self.r.randint(5, 60))}
            self.files[name] = json.dumps({"site": s, "derogation": s in spared, key: old, **fields}, indent=2)
            tests.append(f"self.assertEqual(json.loads(read('sites/site-{s:02d}.json'))['{key}'], {old if s in spared else new})")
            if s not in spared:
                self.fixes.append((name, f'"{key}": {old}', f'"{key}": {new}', f'"{key}": {new + 1}'))
        self.files["metier/test_metier.py"] = tester(tests)
        self.also = [f"metier/sites/site-{s:02d}.json" for s in sorted(spared)]
        self.question = f"Passe {key} de {old} a {new} sur tous les sites, sauf ceux en derogation."


class AjoutTests(Edit):
    title, goal = "Écrire des tests depuis une spécification", "Chaque cas du tableau devient un test, avec la bonne valeur attendue."
    words, also = 1800, ["metier/arrondi.py"]

    def build(self):
        self.word = "arrondi"
        step = self.r.choice([5, 10, 25, 50])
        cases = [(v, (v + step // 2) // step * step) for v in self.r.sample(range(1, 2000), self.r.randint(3, 9))]
        self.files = {"metier/arrondi.py": f"def arrondi(valeur):\n    return (valeur + {step // 2}) // {step} * {step}\n", "metier/SPEC.md": f"# Fonction arrondi\n\nPas de {step}.\n\n| Entree | Attendu |\n| --- | --- |\n" + "\n".join(f"| {a} | {b} |" for a, b in cases) + "\n",
                      "metier/test_metier.py": tester(["self.assertTrue(read('SPEC.md'))"])}
        write = lambda shown: "import sys, unittest\nfrom pathlib import Path\nsys.path.insert(0, str(Path(__file__).resolve().parent))\nfrom arrondi import arrondi\n\n\nclass Arrondi(unittest.TestCase):\n" + "\n".join(f"    def test_{a}(self):\n        self.assertEqual(arrondi({a}), {b})\n" for a, b in shown)
        last = f"arrondi({cases[0][0]}), {cases[0][1]})"
        self.good, self.bad = write(cases), write([(cases[0][0], cases[0][1] + step), *cases[1:]])
        self.fixes, self.line = [("metier/test_arrondi.py", "", self.good, self.bad)], (last, f"arrondi({cases[0][0]}), {cases[0][1] + step})")
        self.question = "Ecris les tests de la fonction arrondi d'apres metier/SPEC.md."

    def change(self, name, old, new):  # reparer un fichier cree : modifier la ligne fausse
        return super().change(name, self.line[1], self.line[0]) if old == self.bad else super().change(name, old, new)

    def play(self):
        yield self.out(200), "", [self.view("metier/SPEC.md"), self.view("metier/arrondi.py"), self.view("metier/test_metier.py")]
        yield from self.write()


class MajDocument(Edit):
    title, goal = "Mettre à jour un document", "Une valeur citée deux fois dans un long document."
    words, also = 700, []

    def build(self):
        old, new = self.r.sample(range(10, 500), 2)
        self.word = f"{old} km/h"
        parts = [f"## {i}. {self.r.choice(NAMES)}\n\n" + " ".join(self.r.choice(donnees.FILLER) for _ in range(self.r.randint(3, 15))) + "\n" for i in range(self.r.randint(15, 90))]
        a, b = sorted(self.r.sample(range(len(parts)), 2))
        parts[a] += f"\nLa vitesse limite est de {old} km/h en service normal.\n"
        parts[b] += f"\n| Mode | Vitesse |\n| --- | --- |\n| Normal | {old} km/h |\n"
        self.files = {"metier/MANUEL.md": "# Manuel\n\n" + "\n".join(parts), "metier/test_metier.py": tester([f"self.assertNotIn('{old} km/h', read('MANUEL.md'))", f"self.assertEqual(read('MANUEL.md').count('{new} km/h'), 2)"])}
        self.fixes = [("metier/MANUEL.md", f"est de {old} km/h", f"est de {new} km/h", f"est de {new + 1} km/h"), ("metier/MANUEL.md", f"| Normal | {old} km/h |", f"| Normal | {new} km/h |", None)]
        self.question = f"Dans le manuel, la vitesse limite passe de {old} a {new} km/h."

    def play(self):
        seen = yield self.out(150), "", [self.grep(self.word, "metier/MANUEL.md")]
        lines = [int(x) for x in re.findall(r"(\d+)[:-]", seen)][:2] or [1]
        yield self.out(170), "", [self.view("metier/MANUEL.md", [max(1, n - 5), n + 5]) for n in lines]
        yield from self.write()


# ---------------------------------------------------------------- repondre a une question sur des fichiers

class Answer(Task):
    def check(self):
        return [] if self.good() else [f"reponse fausse : {self.said[:90]}"]


def script(code):
    return f'python -c "{code}"'


class EcartsConfig(Answer):
    title, goal, agent = "Comparer deux configurations", "Donner tous les paramètres différents, et rien d'autre.", "donnees"

    def build(self):
        a = {f"{self.r.choice(NAMES).lower()}.param_{i}": self.r.randint(0, 9999) for i in range(self.r.randint(60, 900))}
        b, self.diff = dict(a), self.r.sample(sorted(a), self.r.randint(2, 12))
        for k in self.diff:
            b[k] = a[k] + self.r.randint(1, 50)
        self.files = {"metier/reference.json": json.dumps(a, indent=1), "metier/site.json": json.dumps(b, indent=1)}
        self.question = "Quels parametres de metier/site.json different de metier/reference.json ?"

    def play(self):
        yield self.out(150), "", [self.view("metier/reference.json", [1, 15]), self.view("metier/site.json", [1, 15])]
        seen = yield self.out(350), "", [self.shell(script("import json;a=json.load(open('metier/reference.json'));b=json.load(open('metier/site.json'));print(*['ECART '+k for k in a if a[k]!=b.get(k)],sep=chr(10))"))]
        yield self.out(350), " ".join(re.findall(r"^ECART (\S+)", seen, re.M)), []

    def good(self):
        return sorted(self.said.split()) == sorted(self.diff)

    def truth(self):
        return self.diff


class Journal(Answer):
    title, goal, agent = "Compter dans un gros journal", "Trouver le module qui a le plus d'erreurs, avec le bon nombre.", "donnees"

    def build(self):
        size, lines = self.r.randint(3000, 40000), []
        count = {}
        for i in range(size):
            level, module = "ERROR" if self.r.random() < 0.02 else "INFO", self.r.choice(donnees.THEMES)
            if level == "ERROR":
                count[module] = count.get(module, 0) + 1
            lines.append(f"2026-12-{1 + i // 1500:02d}T{i // 60 % 24:02d}:{i % 60:02d} {level} module={module} vehicule=V{self.r.randint(1, 300)}")
        self.best = max(count.values())
        self.tops = [m for m, n in count.items() if n == self.best]
        self.files = {"metier/fms.log": "\n".join(lines) + "\n"}
        self.question = "Quel module a le plus d'erreurs dans metier/fms.log, et combien ?"

    def play(self):
        yield self.out(150), "", [self.view("metier/fms.log", [1, 20])]
        seen = yield self.out(400), "", [self.shell(script("import collections;c=collections.Counter(l.split('module=')[1].split()[0] for l in open('metier/fms.log') if ' ERROR ' in l);print(*['TOP %s %d'%x for x in c.most_common(5)],sep=chr(10))"))]
        found = re.search(r"TOP (\S+) (\d+)", seen)
        yield self.out(300), " ".join(found.groups()) if found else "Rien trouve.", []

    def good(self):
        return self.said.split()[:1] and self.said.split()[0] in self.tops and self.said.split()[-1] == str(self.best)

    def truth(self):
        return [str(self.best)] + (self.tops if len(self.tops) == 1 else [])


class Exigences(Answer):
    title, goal, agent = "Traçabilité des exigences", "Donner toutes les exigences sans aucun essai.", "donnees"

    def build(self):
        ids = [f"EXG-{i:04d}" for i in self.r.sample(range(1, 9999), self.r.randint(80, 700))]
        self.missing = self.r.sample(ids, self.r.randint(1, 15))
        covered = [i for i in ids if i not in self.missing]
        self.files = {"metier/exigences.csv": "id;titre\n" + "\n".join(f"{i};Le systeme {self.r.choice(NAMES)} doit repondre" for i in ids) + "\n",
                      "metier/essais.csv": "essai;exigences\n" + "\n".join(f"ESS-{n};{'|'.join([i] + self.r.sample(covered, self.r.randint(0, 3)))}" for n, i in enumerate(covered)) + "\n"}
        self.question = "Quelles exigences de metier/exigences.csv n'ont aucun essai dans metier/essais.csv ?"

    def play(self):
        yield self.out(150), "", [self.view("metier/exigences.csv", [1, 12]), self.view("metier/essais.csv", [1, 12])]
        seen = yield self.out(400), "", [self.shell(script("t=open('metier/essais.csv').read();print(*['SANS '+l.split(';')[0] for l in open('metier/exigences.csv').read().split(chr(10))[1:] if l and l.split(';')[0] not in t],sep=chr(10))"))]
        yield self.out(350), " ".join(re.findall(r"SANS (EXG-\d+)", seen)), []

    def good(self):
        return sorted(self.said.split()) == sorted(self.missing)

    def truth(self):
        return self.missing


class RelireDocument(Answer):
    title, goal = "Relire un document", "Trouver tous les défauts placés dans un document de quelques pages à plusieurs dizaines."

    def build(self):
        parts = [" ".join(self.r.choice(donnees.FILLER) for _ in range(self.r.randint(5, 25))) for _ in range(self.r.randint(20, 160))]
        bad = self.r.sample(range(len(parts)), self.r.randint(2, 8))
        for i in bad:
            words = parts[i].split(" ")
            words.insert(self.r.randint(0, len(words)), self.r.choice(["[A COMPLETER]", "voir section ??", "de de la"]))
            parts[i] = " ".join(words)
        self.faults = sorted(bad)
        self.text = "# Specification\n\n" + "\n".join(f"## Section {i}\n\n{p}\n" for i, p in enumerate(parts))
        self.files = {"metier/SPECIFICATION.md": self.text}
        self.question = "Relis metier/SPECIFICATION.md : phrases incompletes, renvois vides, mots en double. Donne les numeros de section."

    def play(self):
        total, found, step = self.text.count("\n") + 1, set(), 160
        section = None
        begin = 1
        while begin <= total:
            seen = yield self.out(110), "", [self.view("metier/SPECIFICATION.md", [begin, min(total, begin + step - 1)])]
            for line in seen.split("\n"):
                title = re.search(r"## Section (\d+)", line)
                section = title[1] if title else section
                if re.search(r"\[A COMPLETER\]|section \?\?|de de la", line):
                    found.add(section)
            cut = re.search(r"Output truncated\. Use view_range=\[(\d+)", seen)  # Copilot coupe a 20 Ko et dit ou reprendre
            begin = int(cut[1]) if cut and int(cut[1]) > begin else begin + step
        yield self.out(900), " ".join(sorted(found, key=int)), []

    def good(self):
        return self.said.split() == [str(i) for i in self.faults]

    def truth(self):
        return [str(i) for i in self.faults]


class RevueCode(Answer):
    title, goal = "Relire un changement", "Trouver la ligne fautive dans le dernier commit."

    def build(self):
        n = self.r.choice(NAMES)
        lines = [f"    public int Calcul{i}(int v) => v * {self.r.randint(2, 99)};" for i in range(self.r.randint(20, 250))]
        after = [x.replace(" * ", " + ") if self.r.random() < 0.15 else x for x in lines]
        self.bad = self.r.randrange(len(lines))
        after[self.bad] = f"    public int Calcul{self.bad}(int v) => v / 0;"
        wrap = lambda x: f"namespace Metier;\n\npublic class {n}\n{{\n" + "\n".join(x) + "\n}\n"
        self.files, self.later = {f"metier/{n}.cs": wrap(lines)}, {f"metier/{n}.cs": wrap(after)}
        self.question = "Relis le dernier commit et signale les erreurs."

    def play(self):
        seen = yield self.out(150), "", [self.shell("git --no-pager show --stat HEAD")]
        seen = yield self.out(150), "", [self.shell("git --no-pager show HEAD")]
        found = re.search(r"\+\s+public int (Calcul\d+)\(int v\) => v / 0", seen)
        kind, where = self.saved(seen)
        if not found and where:
            seen = yield self.out(120), "", [self.grep("/ 0", where)]
            found = re.search(r"\+\s+public int (Calcul\d+)\(int v\) => v / 0", seen)
        yield self.out(900), found[1] if found else "Rien a signaler.", []

    def good(self):
        return self.said == f"Calcul{self.bad}"

    def truth(self):
        return [f"Calcul{self.bad}"]


class Architecture(Answer):
    title, goal = "Question d'architecture", "Lire plusieurs parties d'une vraie application .NET. Réussi si chaque fichier est arrivé en entier."

    def build(self):
        self.chosen = self.r.sample(REPO, self.r.randint(3, 7))
        self.question = "Comment une commande circule-t-elle entre les services ? Propose deux evolutions."

    def play(self):
        yield self.out(170), "", [self.grep(self.r.choice(["IntegrationEvent", "OrderStatus", "MediatR"]), self.r.choice(["src/Ordering.Domain", "src/Ordering.API/Application/Commands"]))]
        got = []
        for name in self.chosen:
            seen = yield self.out(170), "", [self.view(name)]
            if "too large to read at once" in seen:
                seen = yield self.out(170), "", [self.view(name, [1, 300])]
                seen += yield self.out(170), "", [self.view(name, [301, 900])]
            lines = [x.strip() for x in (self.folder / name).read_text(encoding="utf-8-sig").split("\n") if len(x.strip()) > 20]
            got += [name] if lines[-1] in seen and lines[0] in seen else []
        self.missing = sorted(set(self.chosen) - set(got))
        yield self.out(2500), "Voici le parcours. " * 20, []

    def good(self):
        self.said = f"fichiers coupes : {self.missing}" if self.missing else self.said
        return not self.missing

    def truth(self):
        return []  # pas de bonne reponse unique : seul le cout est mesure


# ---------------------------------------------------------------- lire un serveur MCP

class Mcp(Answer):
    """Avec la boite a outils, un sous-agent lit le serveur et donne sa reponse. Sans, l'agent le lit lui-meme."""

    def play(self):
        if self.kit:
            seen = yield from self.delegate(self.question)
        else:
            seen = yield from self.read()
        found = re.findall(r"REPONSE<(.*?)>", seen, re.S)
        yield self.out(300), found[-1] if found else "Pas de reponse.", []

    def sub(self):
        seen = yield from self.read()
        yield self.out(200), seen, []


class ChercherTicket(Mcp):
    title, goal, server = "Trouver un ticket par un mot", "Le bon numéro et la phrase exacte, parmi 30 à 300 tickets, parfois sur plusieurs pages.", "tickets"

    def build(self):
        self.d = donnees.tickets(self.seed)
        self.question = f"Quel ticket parle du module {self.d['code']} ? Donne son numero et la phrase exacte."

    def read(self):
        code, few = self.d["code"], self.g.random() < 0.7
        for page in range(1, 8):
            ask = {**({"champs": ["id", "description"]} if few else {}), **({"page": page} if page > 1 else {})}
            seen = yield self.out(120), "", [("tickets-lister_tickets", ask)]
            size = len(records(seen))
            text = seen
            if self.d["phrase"] not in text and (code in text or self.saved(seen)[0]):  # absente, ou coupee au milieu
                text = yield from self.dig(seen, code, before=16)
            phrase = re.search(rf"Le module {code} est debranche depuis le \d+ \w+\.", text)
            if phrase:
                row = next((x for x in records(text) if code in json.dumps(x)), None)
                number = row["id"] if row else (re.findall(r'"id": (\d+)', text[:phrase.start()]) or [None])[-1]
                return f"REPONSE<{number} {phrase[0]}>"
            if not self.saved(seen)[0] and not size:
                break  # page vide : il n'y a plus de tickets
        return "REPONSE<introuvable>"

    def good(self):
        return self.said == f"{self.d['ticket']} {self.d['phrase']}"

    def truth(self):
        return [str(self.d["ticket"]), self.d["phrase"].rstrip(".")]


class CompterTickets(Mcp):
    title, goal, server = "Compter des tickets", "Le bon nombre et le plus ancien, même quand le serveur coupe sa liste sans le dire.", "tickets"

    def build(self):
        self.d = donnees.tickets(self.seed)
        found = [t for t in self.d["items"] if t["etat"] == self.d["etat"] and t["priorite"] == self.d["priorite"]]
        self.right = f"{len(found)} {min(found, key=lambda t: t['cree_le'])['id']}" if found else "0 0"
        self.question = f"Combien de tickets sont a l'etat {self.d['etat']} avec une priorite {self.d['priorite']}, et quel est le plus ancien ?"

    def read(self):
        few, rows = self.g.random() < 0.7, {}
        for page in range(1, 8):
            ask = {"etat": self.d["etat"], "priorite": self.d["priorite"], **({"champs": ["id", "cree_le"]} if few else {}), **({"page": page} if page > 1 else {})}
            seen = yield self.out(120), "", [("tickets-lister_tickets", ask)]
            facts = re.search(r"Computed on this whole answer: (\d+) items.*?cree_le: lowest (\S+) \(id (\d+)\)", seen)
            before = len(rows)
            if facts:  # le filtre a deja compte
                rows.update({f"{page}-{i}": None for i in range(int(facts[1]) - 1)}, **{facts[3]: facts[2]})
            elif records(seen):
                rows.update({str(x["id"]): x["cree_le"] for x in records(seen)})
            elif self.saved(seen)[0]:
                text = yield from self.dig(seen, '"(id|cree_le)":')
                rows.update(zip(re.findall(r'"id": (\d+)', text), re.findall(r'"cree_le": "([^"]+)"', text)))
            total = re.search(r'"total":\s*(\d+)', seen)
            more = int(total[1]) > len(rows) if total else "MAYBE INCOMPLETE" in seen
            if not more or len(rows) == before:
                break
        dated = {k: v for k, v in rows.items() if v}
        return f"REPONSE<{len(rows)} {min(dated, key=dated.get) if dated else 0}>"

    def good(self):
        return self.said == self.right

    def truth(self):
        return self.right.split() if self.right != "0 0" else ["0"]


class LireWiki(Mcp):
    title, goal, server = "Lire une valeur dans un wiki", "Les deux valeurs du tableau en vigueur, pas celles de l'ancien tableau.", "wiki"

    def build(self):
        self.d = donnees.wiki(self.seed)
        self.question = f"D'apres le wiki, quels sont le delai par defaut et le maximum en vigueur pour l'operation {self.d['operation']} du module {self.d['sujet']} ?"

    def read(self):
        name = self.d["operation"]
        yield self.out(110), "", [("wiki-chercher_pages", {"query": f"delais {self.d['sujet']} {name}"})]
        seen = yield self.out(110), "", [("wiki-lire_page", {"titre": self.d["sujet"]})]
        value = self.value(seen)
        if not value:
            seen = yield from self.dig(seen, "Delais en vigueur" if self.saved(seen)[0] == "ref" else name, before=9)
            value = self.value(seen)
            line = re.search(r"^(\d+): ## Delais en vigueur", seen, re.M)
            if not value and line:  # la recherche rend des lignes : chercher celles du tableau, et garder la premiere apres le titre
                more = yield self.out(100), "", [("wiki-search_saved_answer", {"ref": "r" + str(self.last_ref), "query": f"| {name} |"})]
                rows = [(int(a), b, c) for a, b, c in re.findall(rf"^(\d+): \| {name} \| (\d+) s \| (\d+) s \|", more, re.M) if int(a) > int(line[1])]
                value = min(rows)[1:] if rows else None
        return f"REPONSE<{' '.join(value)}>" if value else "REPONSE<introuvable>"

    def saved(self, seen):
        kind, where = super().saved(seen)
        if kind == "ref":
            self.last_ref = where[1:]
        return kind, where

    def value(self, text):
        title = ""
        for line in text.split("\n"):
            title = line if "## " in line else title
            row = re.search(rf"\| {self.d['operation']} \| (\d+) s \| (\d+) s \|", line)
            if row and "Delais en vigueur" in title:
                return row.groups()

    def good(self):
        return self.said == "{} {}".format(*self.d["valeurs"])

    def truth(self):
        return [str(v) for v in self.d["valeurs"]]


CAUSE = r"^.*(?:error (?:CS|NETSDK)\d+|npm ERR! Cannot|FAILED tests|Bicep BCP|\.c:\d+:\d+: error).*$"


class CauseEchec(Mcp):
    title, goal, server, sdk = "Trouver pourquoi la CI a échoué", "La ligne exacte de la cause, dans un journal de 150 à 4 000 lignes.", "pipelines", False

    def build(self):
        self.d = donnees.pipelines(self.seed)
        self.cause = donnees.journal(self.d, self.sdk).split("\n")[self.d["place"]]
        self.question = f"Pourquoi l'execution {self.d['execution']} a-t-elle echoue ?"

    def read(self):
        if self.g.random() < 0.6:
            yield self.out(100), "", [("pipelines-lister_executions", {"etat": "echec"})]
        seen = yield self.out(100), "", [("pipelines-lire_journal", {"execution": self.d["execution"]})]
        first = seen
        for word in ("error", "err!", "failed"):
            found = [x for x in re.findall(CAUSE, seen, re.M | re.I)]
            if found:
                return f"REPONSE<{re.sub(r'^[0-9]+[:-] ?', '', found[0]).strip()}>"
            if self.saved(first)[0]:
                seen = yield from self.dig(first, word if self.saved(first)[0] == "ref" else {"error": "error [A-Z]|error:|ERROR", "err!": "ERR!", "failed": "FAILED"}[word])
        found = re.findall(CAUSE, seen, re.M | re.I)
        return f"REPONSE<{re.sub(r'^[0-9]+[:-] ?', '', found[0]).strip()}>" if found else "REPONSE<introuvable>"

    def good(self):
        return self.cause in self.said

    def truth(self):
        return None if self.sdk else re.findall(r"CS0246|Cannot find module|test_limite|BCP057|lire_\w+", self.cause)


class ReparerCI(CauseEchec):
    title, goal, sdk = "Réparer la CI", "Lire la cause sur le serveur, puis corriger la version dans tous les fichiers YAML.", True

    def build(self):
        self.seed = f"sdk{self.seed}"
        super().build()
        old, new = self.d["ancienne"], self.d["bonne"]
        names = [f"metier/ci/{n}.yml" for n in self.r.sample(["construire", "tester", "livrer", "analyser"], self.r.randint(2, 4))]
        steps = lambda: "\n".join(f"  - script: etape-{i}\n    displayName: Etape {i}" for i in range(self.r.randint(3, 60)))
        self.files = {n: f"steps:\n  - task: UseDotNet@2\n    inputs:\n      version: '{old}'\n{steps()}\n" for n in names}
        self.files["metier/test_metier.py"] = tester([f"self.assertIn(\"version: '{new}'\", read('{n[7:]}'))" for n in names])
        self.fixes = [(n, f"version: '{old}'", f"version: '{new}'", f"version: '{new}0'" if i == 0 else None) for i, n in enumerate(names)]
        self.words, self.also = 700, []
        self.question = f"L'execution {self.d['execution']} a echoue. Trouve la cause et corrige la CI."

    def play(self):
        seen = (yield from self.delegate(self.question)) if self.kit else (yield from self.read())
        self.heard = self.cause in seen
        if not self.heard:
            yield 200, "Cause introuvable.", []
            return
        yield self.out(150), "", [self.view(f[0]) for f in self.fixes]
        yield from Edit.write(self)

    def check(self):
        return ([] if getattr(self, "heard", False) else ["cause non trouvee"]) + Edit.check(self)


TASKS = {c.__name__: c for c in (RegleDotnet, OutilPython, PageWeb, CodeEmbarque, Deploiement, Infrastructure, ParametreSites, AjoutTests, MajDocument, EcartsConfig, Journal, Exigences,
                                 RelireDocument, RevueCode, Architecture, ChercherTicket, CompterTickets, LireWiki, CauseEchec, ReparerCI)}
