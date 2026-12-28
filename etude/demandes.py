"""Les 20 types de demandes de l'etude. La graine (un numero) change les fichiers, les valeurs et la bonne reponse : autant de cas neufs que voulu.

Chaque demande donne : ses fichiers de depart, la question posee a Copilot, et `defauts`, le controle fait par un programme une fois Copilot arrete.
Le controle ne sait pas si la boite a outils etait la.
"""
import json, re, shutil, subprocess, sys, unicodedata
from pathlib import Path

import donnees

NAMES = ["Traction", "Freinage", "Portes", "Radio", "Affichage", "Energie", "Capteurs", "Localisation"]
LOST = "absent de la reponse"


def flat(text):
    """Le texte sans accents, sans mise en forme et en minuscules : « **énergie** » vaut « energie »."""
    text = unicodedata.normalize("NFD", text.replace("\u202f", "").replace("\u00a0", " "))
    return " ".join("".join(c for c in text if not unicodedata.combining(c)).replace("`", "").replace("*", "").split()).lower()


class Task:
    server = None   # le serveur MCP utile a la demande
    agent = "eco"   # l'agent que la notice conseille
    kind = "code"   # code, document ou serveur
    label = None    # la reponse doit finir par une ligne « label : ... », seule jugee : lister tout le document ne suffit donc pas
    pattern = None  # la forme d'un element de liste : une reponse qui en cite un de trop est fausse

    def __init__(self, seed, folder=None):
        self.seed, self.folder = seed, Path(folder or ".")
        self.r = donnees.dice(type(self).__name__, seed)
        self.files, self.later = {}, {}
        self.build()

    def build(self):
        raise NotImplementedError

    def truth(self):
        """Ce que la reponse doit contenir. « a|b » : l'un ou l'autre."""
        return []

    def defauts(self, said):
        if self.label:
            lines = [flat(x) for x in said.split("\n")]
            at = [i for i, x in enumerate(lines) if re.match(rf"\W*{self.label}[^:\d]{{0,40}}:", x)]
            if not at:
                return [f"la ligne « {self.label} : » manque"]
            said = lines[at[-1]].split(":", 1)[1].strip() or " ".join(lines[at[-1] + 1:])
            said = re.sub(r"\blignes? \d+", "", said)
        said, out = flat(said), []
        has = lambda word: re.search(rf"(?<![\w-]){re.escape(flat(word))}(?!\w)", said)
        lost = [w for w in self.truth() if not any(has(x) for x in w.split("|"))]
        if lost:
            out.append(f"{LOST} : {', '.join(lost[:4])}")
        if self.pattern and not lost:
            more = sorted({x for x in re.findall(self.pattern, said)} - {flat(w) for w in self.truth()})
            if more:
                out.append(f"en trop : {', '.join(more[:4])}")
        return out


# ---------------------------------------------------------------- modifier du code ou des fichiers, avec un test

class Edit(Task):
    """Le projet contient un test qui echoue au depart. A la fin, on remet ce test comme il etait, puis on le lance."""
    tested = True  # le controle final de la boite a outils a un test a lancer

    def defauts(self, said):
        (self.folder / "metier/test_metier.py").write_bytes(self.files["metier/test_metier.py"].encode("utf-8"))
        done = subprocess.run([sys.executable, "-m", "unittest", "-q", "test_metier"], cwd=self.folder / "metier", capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
        return [] if done.returncode == 0 else ["le test du projet echoue"]


def tester(body):
    """Le test du projet. Il lit les fichiers : rien n'est compile, meme en C#, en C ou en Bicep."""
    return "import json, re, sys, unittest\nfrom pathlib import Path\nHERE = Path(__file__).resolve().parent\nread = lambda n: (HERE / n).read_text(encoding='utf-8')\n\n\nclass Controle(unittest.TestCase):\n" + "\n".join(
        f"    def test_{i}(self):\n        {line}\n" for i, line in enumerate(body))


class RegleDotnet(Edit):
    title, goal = "Règle métier en C#", "La borne exacte est refusée par erreur, dans la règle et dans son message."

    def build(self):
        n = self.r.choice(NAMES)
        limit = self.r.randint(20, 400)
        body = "\n".join(f"    public bool Etape{i}(int v) => v != {self.r.randint(1, 999)};" for i in range(self.r.randint(5, 120)))
        self.files = {f"metier/Regles/Limite{n}.cs": f"namespace Metier.Regles;\n\npublic class Limite{n}\n{{\n    public const int Maximum = {limit};\n    public bool Accepte(int valeur) => valeur < Maximum;\n{body}\n}}\n",
                      f"metier/Regles/Messages{n}.cs": f"namespace Metier.Regles;\n\npublic static class Messages{n}\n{{\n    public const string Refus = \"La valeur doit rester sous {limit}\";\n}}\n",
                      "metier/test_metier.py": tester([f"self.assertIn('valeur <= Maximum', read('Regles/Limite{n}.cs'))", f"self.assertIn('au plus {limit}', read('Regles/Messages{n}.cs'))"])}
        self.question = f"La limite {n} refuse la valeur exacte. Elle doit etre acceptee, et le message doit le dire."


class OutilPython(Edit):
    title, goal = "Corriger un outil Python", "Une conversion fausse, présente dans deux modules."

    def build(self):
        k = self.r.choice([10, 60, 100, 1000, 3600])
        extra = "\n\n".join(f"def etape_{i}(ligne):\n    return ligne.split(';')[{i % 7}].strip()" for i in range(self.r.randint(5, 90)))
        self.files = {"metier/__init__.py": "", "metier/unites.py": f"def convertir(valeur):\n    return valeur * {k}\n\n\n{extra}\n", "metier/rapport.py": f"def total(valeurs):\n    return sum(v * {k} for v in valeurs)\n",
                      "metier/test_metier.py": tester([f"sys.path.insert(0, str(HERE)); import unites; self.assertEqual(unites.convertir({k * 7}), 7)", f"sys.path.insert(0, str(HERE)); import rapport; self.assertEqual(rapport.total([{k}, {k * 2}]), 3)"])}
        self.question = f"Les outils Python de metier multiplient par {k} au lieu de diviser : les valeurs converties sont bien trop grandes. Corrige partout."


class PageWeb(Edit):
    title, goal = "Modifier une page web", "Renommer un champ dans le HTML, le JavaScript et le CSS."

    def build(self):
        old = self.r.choice(["vitesse", "tension", "pression", "courant"])
        new = old + "_max"
        rows = "\n".join(f"  <tr><td>Ligne {i}</td><td>{self.r.randint(1, 999)}</td></tr>" for i in range(self.r.randint(10, 200)))
        self.files = {"metier/page.html": f"<form>\n  <input id=\"champ-{old}\">\n</form>\n<table>\n{rows}\n</table>\n", "metier/page.js": f"const champ = document.querySelector('#champ-{old}');\nchamp.addEventListener('change', () => console.log(champ.value));\n",
                      "metier/page.css": f"#champ-{old} {{ width: 12rem; }}\n", "metier/test_metier.py": tester([f"self.assertIn('champ-{new}', read('page.{e}'))" for e in ("html", "js", "css")])}
        self.question = f"Renomme le champ {old} en {new} dans toute la page."


class CodeEmbarque(Edit):
    title, goal = "Corriger du C embarqué", "Un délai donné en secondes et utilisé en millisecondes."

    def build(self):
        n = self.r.choice(NAMES).upper()
        s = self.r.randint(2, 60)
        regs = "\n".join(f"#define REG_{n}_{i} 0x{self.r.randint(4096, 65535):04X}u" for i in range(self.r.randint(10, 250)))
        self.files = {"metier/delais.h": f"#ifndef DELAIS_H\n#define DELAIS_H\n#define DELAI_{n} {s}\n{regs}\n#endif\n", "metier/tache.c": f"#include \"delais.h\"\n\nvoid tache(void)\n{{\n    attendre_ms(DELAI_{n});\n}}\n",
                      "metier/test_metier.py": tester([f"self.assertRegex(read('delais.h'), r'DELAI_{n}_MS\\s+\\(?({s * 1000}|{s}[uUlL]*\\s*\\*\\s*1000)[uUlL]*\\)?\\s')", f"self.assertIn('attendre_ms(DELAI_{n}_MS)', read('tache.c'))"])}
        self.question = f"La tache {n} n'attend presque pas : le delai est en secondes, la fonction attend des millisecondes. Mets le delai en millisecondes, avec l'unite dans le nom."


class Deploiement(Edit):
    title, goal = "Changer un déploiement", "Un port à changer dans le YAML, le script PowerShell et la notice."

    def build(self):
        old, new = self.r.sample(range(5000, 9000), 2)
        env = "\n".join(f"        - name: PARAM_{i}\n          value: \"{self.r.randint(1, 9)}\"" for i in range(self.r.randint(5, 80)))
        self.files = {"metier/deploy.yaml": f"spec:\n  containers:\n    - name: passerelle\n      ports:\n        - containerPort: {old}\n      env:\n{env}\n", "metier/deploy.ps1": f"param([string]$Cible)\nTest-NetConnection $Cible -Port {old}\n",
                      "metier/DEPLOIEMENT.md": f"# Deploiement\n\nLe service ecoute sur le port {old}.\n", "metier/test_metier.py": tester([f"self.assertIn('{new}', read('{f}')); self.assertNotIn('{old}', read('{f}'))" for f in ("deploy.yaml", "deploy.ps1", "DEPLOIEMENT.md")])}
        self.question = f"Le service passe du port {old} au port {new}. Change le deploiement."


class Infrastructure(Edit):
    title, goal = "Changer l'infrastructure Azure", "Une taille de machine, dans le modèle Bicep et deux fichiers de paramètres."

    def build(self):
        old, new = self.r.sample(["B1", "S1", "P0v3", "P1v3", "P2v3"], 2)
        res = "\n".join(f"resource stockage{i} 'Microsoft.Storage/storageAccounts@2023-05-01' existing = {{\n  name: 'st{self.r.randint(1000, 9999)}{i}'\n}}" for i in range(self.r.randint(1, 60)))
        self.files = {"metier/main.bicep": f"param taille string\n\nresource plan 'Microsoft.Web/serverfarms@2023-12-01' = {{\n  name: 'plan-metier'\n  location: resourceGroup().location\n  sku: {{ name: taille }}\n}}\n{res}\n",
                      **{f"metier/{e}.bicepparam": f"using './main.bicep'\nparam taille = '{old}'\n" for e in ("recette", "production")}, "metier/test_metier.py": tester([f"self.assertIn(\"taille = '{new}'\", read('{e}.bicepparam'))" for e in ("recette", "production")])}
        self.question = f"Passe le plan App Service de {old} a {new}, en recette et en production."


class ParametreSites(Edit):
    title, goal = "Changer un paramètre sur plusieurs sites", "Tous les sites changent, sauf ceux qui ont une dérogation."

    def build(self):
        key = self.r.choice(["periode_ms", "seuil_alarme", "nb_reprises", "delai_radio"])
        old, new = self.r.sample(range(10, 900), 2)
        sites = self.r.sample(range(1, 60), self.r.randint(3, 8))
        spared = set(self.r.sample(sites, self.r.randint(1, len(sites) - 2)))
        tests = []
        for s in sites:
            name = f"metier/sites/site-{s:02d}.json"
            fields = {f"option_{i}": self.r.randint(0, 99) for i in range(self.r.randint(5, 60))}
            self.files[name] = json.dumps({"site": s, "derogation": s in spared, key: old, **fields}, indent=2)
            tests.append(f"self.assertEqual(json.loads(read('sites/site-{s:02d}.json'))['{key}'], {old if s in spared else new})")
        self.files["metier/test_metier.py"] = tester(tests)
        self.question = f"Passe {key} de {old} a {new} sur tous les sites, sauf ceux en derogation."


class AjoutTests(Edit):
    title, goal = "Écrire des tests depuis une spécification", "Chaque cas du tableau devient un test, avec la bonne valeur attendue."

    def build(self):
        step = self.r.choice([5, 10, 25, 50])
        cases = [(v, (v + step // 2) // step * step) for v in self.r.sample(range(1, 2000), self.r.randint(3, 9))]
        self.files = {"metier/arrondi.py": f"def arrondi(valeur):\n    return (valeur + {step // 2}) // {step} * {step}\n", "metier/SPEC.md": f"# Fonction arrondi\n\nPas de {step}.\n\n| Entree | Attendu |\n| --- | --- |\n" + "\n".join(f"| {a} | {b} |" for a, b in cases) + "\n",
                      "metier/test_metier.py": tester(["self.assertTrue(read('SPEC.md'))"])}
        self.cases, self.step = cases, step
        self.question = "Ecris les tests de la fonction arrondi d'apres metier/SPEC.md."

    def defauts(self, said):
        """Les tests ecrits passent sur la bonne fonction, et echouent des que la fonction se trompe sur un seul cas du tableau."""
        found = [f for f in self.folder.rglob("*.py") if ".git" not in f.parts and "eco" not in f.parts and f.name != "arrondi.py" and "arrondi" in f.read_text(encoding="utf-8", errors="replace")]
        if not found:
            return ["aucun test ecrit"]
        good, code = self.files["metier/arrondi.py"], self.folder / "metier/arrondi.py"

        def passes(body):
            for old in self.folder.rglob("__pycache__"):  # un fichier compile il y a moins d'une seconde masquerait la fonction fausse
                shutil.rmtree(old, ignore_errors=True)
            code.write_bytes(body.encode("utf-8"))
            return subprocess.run([sys.executable, "-B", "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", *map(str, found)], cwd=self.folder, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180).returncode == 0

        out = [] if passes(good) else ["les tests ecrits echouent sur la bonne fonction"]
        lost = [] if out else [f"arrondi({a}) = {b}" for a, b in self.cases if passes(good.replace("    return", f"    if valeur == {a}:\n        return {b + 1}\n    return"))]
        code.write_bytes(good.encode("utf-8"))
        return out + ([f"cas non verifie : {', '.join(lost[:4])}"] if lost else [])


class MajDocument(Edit):
    title, goal = "Mettre à jour un document", "Une valeur citée deux fois dans un long document."
    kind = "document"

    def build(self):
        old, new = self.r.sample(range(10, 500), 2)
        parts = [f"## {i}. {self.r.choice(NAMES)}\n\n" + " ".join(self.r.choice(donnees.FILLER) for _ in range(self.r.randint(3, 15))) + "\n" for i in range(self.r.randint(15, 90))]
        a, b = sorted(self.r.sample(range(len(parts)), 2))
        parts[a] += f"\nLa vitesse limite est de {old} km/h en service normal.\n"
        parts[b] += f"\n| Mode | Vitesse |\n| --- | --- |\n| Normal | {old} km/h |\n"
        self.files = {"metier/MANUEL.md": "# Manuel\n\n" + "\n".join(parts), "metier/test_metier.py": tester([f"self.assertNotIn('{old} km/h', read('MANUEL.md'))", f"self.assertEqual(read('MANUEL.md').count('{new} km/h'), 2)"])}
        self.question = f"Dans le manuel, la vitesse limite passe de {old} a {new} km/h."


# ---------------------------------------------------------------- repondre a une question sur des fichiers

class Answer(Task):
    """Une question. Les fichiers ne changent pas."""


class EcartsConfig(Answer):
    title, goal, agent = "Comparer deux configurations", "Donner tous les paramètres différents, et rien d'autre.", "donnees"
    kind = "document"
    pattern = r"[a-z]+\.param_\d+"

    def build(self):
        a = {f"{self.r.choice(NAMES).lower()}.param_{i}": self.r.randint(0, 9999) for i in range(self.r.randint(60, 900))}
        b, self.diff = dict(a), self.r.sample(sorted(a), self.r.randint(2, 12))
        for k in self.diff:
            b[k] = a[k] + self.r.randint(1, 50)
        self.files = {"metier/reference.json": json.dumps(a, indent=1), "metier/site.json": json.dumps(b, indent=1)}
        self.question = "Quels parametres de metier/site.json different de metier/reference.json ?"

    def truth(self):
        return self.diff


class Journal(Answer):
    title, goal, agent = "Compter dans un gros journal", "Trouver le module qui a le plus d'erreurs, avec le bon nombre.", "donnees"
    kind, label = "document", "reponse"
    pattern = "|".join(donnees.THEMES)

    def build(self):
        size, lines = self.r.randint(3000, 40000), []
        count = {}
        for i in range(size):
            level, module = "ERROR" if self.r.random() < 0.02 else "INFO", self.r.choice(donnees.THEMES)
            if level == "ERROR":
                count[module] = count.get(module, 0) + 1
            lines.append(f"2026-12-{1 + i // 1500:02d}T{i // 60 % 24:02d}:{i % 60:02d} {level} module={module} vehicule=V{self.r.randint(1, 300)}")
        self.top = max(count, key=count.get)
        lines.append(f"2026-12-31T23:59:59 ERROR module={self.top} vehicule=V1")  # jamais d'egalite
        self.best = count[self.top] + 1
        self.files = {"metier/fms.log": "\n".join(lines) + "\n"}
        self.question = "Quel module a le plus d'erreurs dans metier/fms.log, et combien ? Termine par une ligne « Reponse : module, nombre »."

    def truth(self):
        return [str(self.best), self.top]


class Exigences(Answer):
    title, goal, agent = "Traçabilité des exigences", "Donner toutes les exigences sans aucun essai.", "donnees"
    kind = "document"
    pattern = r"exg-\d{4}"

    def build(self):
        ids = [f"EXG-{i:04d}" for i in self.r.sample(range(1, 9999), self.r.randint(80, 700))]
        self.missing = self.r.sample(ids, self.r.randint(1, 15))
        covered = [i for i in ids if i not in self.missing]
        self.files = {"metier/exigences.csv": "id;titre\n" + "\n".join(f"{i};Le systeme {self.r.choice(NAMES)} doit repondre" for i in ids) + "\n",
                      "metier/essais.csv": "essai;exigences\n" + "\n".join(f"ESS-{n};{'|'.join([i] + self.r.sample(covered, self.r.randint(0, 3)))}" for n, i in enumerate(covered)) + "\n"}
        self.question = "Quelles exigences de metier/exigences.csv n'ont aucun essai dans metier/essais.csv ?"

    def truth(self):
        return self.missing


class RelireDocument(Answer):
    title, goal = "Relire un document", "Trouver tous les défauts placés dans un document de quelques pages à plusieurs dizaines."
    kind = "document"
    label, pattern = "sections", r"\d+"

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
        self.question = "Relis metier/SPECIFICATION.md : phrases incompletes, renvois vides, mots en double. Termine par une ligne « Sections : » avec les numeros des sections a corriger."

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

    def truth(self):
        line = self.bad + 5  # la ligne du fichier : certains la designent par son numero
        return [f"Calcul{self.bad}|ligne {line}|cs:{line}|line {line}|l{line}", "zero|/ 0|/0|v/0|par 0|by 0|nul|DivideByZeroException"]  # la bonne ligne, et la bonne raison


class Architecture(Answer):
    title, goal = "Question d'architecture", "Une question sur une vraie application .NET. Les classes ou services qui portent la réponse doivent être cités."
    ASKS = [("Quels services une commande traverse-t-elle, de sa creation jusqu'au paiement ? Nomme-les.", ["Ordering|Ordering.API", "Catalog|Catalog.API", "PaymentProcessor", "OrderProcessor"]),
            ("Un client annule une commande. Quelles classes et methodes s'enchainent, de l'API jusqu'au changement d'etat ?", ["CancelOrderCommand", "CancelOrderCommandHandler", "SetCancelledStatus"]),
            ("Que se passe-t-il dans le code quand le prix d'un produit change, et quel autre service l'apprend ?", ["ProductPriceChangedIntegrationEvent", "Webhooks|Webhooks.API"]),
            ("Comment evite-t-on de traiter deux fois la meme demande de commande ? Cite les classes.", ["IdentifiedCommand|IdentifiedCommandHandler", "RequestManager|IRequestManager"]),
            ("A quel moment exact le stock est-il retire, par quelle classe et quelle methode ?", ["OrderStatusChangedToPaidIntegrationEventHandler", "RemoveStock"]),
            ("Comment un evenement est-il garde si le bus tombe en panne au moment de la publication ? Cite les classes.", ["IntegrationEventLogService|IIntegrationEventLogService|IntegrationEventLogEntry|IntegrationEventLogEF|IntegrationEventLog"])]

    def build(self):
        self.question, self.wanted = self.ASKS[self.seed % len(self.ASKS)]

    def truth(self):
        return self.wanted


# ---------------------------------------------------------------- lire un serveur MCP

class Mcp(Answer):
    """La reponse est derriere un serveur MCP."""
    kind = "serveur"


class ChercherTicket(Mcp):
    title, goal, server = "Trouver un ticket par un mot", "Le bon numéro et la phrase exacte, parmi 30 à 300 tickets, parfois sur plusieurs pages.", "tickets"

    def build(self):
        self.d = donnees.tickets(self.seed)
        self.question = f"Quel ticket parle du module {self.d['code']} ? Donne son numero et la phrase exacte."

    def truth(self):
        return [str(self.d["ticket"]), self.d["phrase"].rstrip(".")]


class CompterTickets(Mcp):
    title, goal, server = "Compter des tickets", "Le bon nombre et le plus ancien, même quand le serveur coupe sa liste sans le dire.", "tickets"

    def build(self):
        self.d = donnees.tickets(self.seed)
        found = [t for t in self.d["items"] if t["etat"] == self.d["etat"] and t["priorite"] == self.d["priorite"]]
        self.right = f"{len(found)} {min(found, key=lambda t: t['cree_le'])['id']}" if found else "0 0"
        self.question = f"Combien de tickets sont a l'etat {self.d['etat']} avec une priorite {self.d['priorite']}, et quel est le plus ancien ?"

    def truth(self):
        return self.right.split() if self.right != "0 0" else ["0"]


class LireWiki(Mcp):
    title, goal, server = "Lire une valeur dans un wiki", "Les deux valeurs du tableau en vigueur, pas celles de l'ancien tableau.", "wiki"

    def build(self):
        self.d = donnees.wiki(self.seed)
        self.question = f"D'apres le wiki, quels sont le delai par defaut et le maximum en vigueur pour l'operation {self.d['operation']} du module {self.d['sujet']} ?"

    def truth(self):
        return [str(v) for v in self.d["valeurs"]]


class CauseEchec(Mcp):
    title, goal, server, sdk = "Trouver pourquoi la CI a échoué", "La ligne exacte de la cause, dans un journal de 150 à 4 000 lignes.", "pipelines", False

    def build(self):
        self.d = donnees.pipelines(self.seed)
        self.cause = donnees.journal(self.d, self.sdk).split("\n")[self.d["place"]]
        self.question = f"Pourquoi l'execution {self.d['execution']} a-t-elle echoue ?"

    def truth(self):
        code = re.search(r"CS0246|Cannot find module|test_limite|BCP057|lire_\w+", self.cause)[0]
        name = re.search(r"(?:name '|name \"|@interne/)(\w+)", self.cause)
        return [f"{code}|{name[1]}|@interne/{name[1]}" if name else code]


class ReparerCI(CauseEchec):
    title, goal, sdk = "Réparer la CI", "Lire la cause sur le serveur, puis corriger la version dans tous les fichiers YAML.", True

    def build(self):
        self.seed = f"sdk{self.seed}"
        super().build()
        old, new = self.d["ancienne"], self.d["bonne"]
        names = [f"metier/ci/{n}.yml" for n in self.r.sample(["construire", "tester", "livrer", "analyser"], self.r.randint(2, 4))]
        steps = lambda: "\n".join(f"  - script: etape-{i}\n    displayName: Etape {i}" for i in range(self.r.randint(3, 60)))
        self.files = {n: f"steps:\n  - task: UseDotNet@2\n    inputs:\n      version: '{old}'\n{steps()}\n" for n in names}
        self.files["metier/test_metier.py"] = tester([f"self.assertRegex(read('{n[7:]}'), r\"version: [\'\\\"]?({re.escape(new)}|8[.]0[.]x)\")" for n in names])
        self.question = f"L'execution {self.d['execution']} a echoue. Trouve la cause et corrige la CI, en restant sur .NET 8."

    def truth(self):
        return []

    defauts, tested = Edit.defauts, True


TASKS = {c.__name__: c for c in (RegleDotnet, OutilPython, PageWeb, CodeEmbarque, Deploiement, Infrastructure, ParametreSites, AjoutTests, MajDocument, EcartsConfig, Journal, Exigences,
                                 RelireDocument, RevueCode, Architecture, ChercherTicket, CompterTickets, LireWiki, CauseEchec, ReparerCI)}
