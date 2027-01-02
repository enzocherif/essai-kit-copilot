"""Tâche neuve 6 : la construction échoue à la dernière étape, à cause d'un vieux résultat repris du cache deux étapes plus tôt."""
import json
import os
import random
import shutil
import sys
import tempfile

from neuves_commun import PYTHON, Base

PROJET = {
"README.md": '''# PAQ

Fabrique le catalogue envoyé aux magasins, à partir des fichiers JSON de ce dépôt.

    PYTHON ci/lancer.py        la construction complète, comme sur les machines de construction

- les étapes, et la règle du cache : `docs/ci.md`
- le contenu des fichiers : `docs/donnees.md`
- les pannes passées de la construction : `docs/pannes-ci.md`
- les tests : `PYTHON -m unittest discover -s tests -t .`
''',
"docs/ci.md": '''# La construction

`ci/etapes.json` donne les étapes, `ci/lancer.py` les lance dans l'ordre :

1. `tables` : lit `schema/` et écrit `build/tables.json`
2. `assembler` : lit les articles et les tables, écrit `build/catalogue.json`
3. `tests`
4. `publier` : contrôle le catalogue, écrit `build/envoi.txt`

Chaque passage écrit `build/rapport_ci.json` : pour chaque étape, `nom`, `code` et `cache` (vrai si le résultat vient du cache). D'autres outils lisent ce rapport, ses clés ne changent pas.

## Le cache

Une étape qui a une partie `cache` n'est pas relancée si rien n'a changé : ses sorties sont reprises dans `.cache_ci/`. La clé est calculée à partir du contenu des fichiers cités.

- La clé d'une étape couvre tout ce que l'étape lit : les données, sous-dossiers compris, les réglages, le script lancé et les modules du dépôt que ce script importe.
- Elle ne couvre rien d'autre : un changement dans `docs/` ou dans `tests/` ne relance aucune étape mise en cache.
- Le cache reste en service : deux passages de suite sans changement reprennent `tables` et `assembler` du cache. Sans lui, la construction complète prend quarante minutes.
- Les machines de construction gardent leur `.cache_ci/` d'un passage à l'autre et personne ne peut le vider. Une correction doit donc marcher avec le cache déjà en place.
''',
"docs/donnees.md": '''# Les fichiers

- `schema/articles.json` : les champs d'un article, et la liste `inclure` des autres fichiers du schéma.
- `schema/communs/` : ce qui est partagé, dont les unités et leur poids en grammes.
- `articles/RAYON.json` : les articles. `articles/saison/` : ceux qui ne sont vendus qu'une partie de l'année.
- `reglages/poids.json` : nombre de décimales des poids, en kilogrammes.
''',
"docs/pannes-ci.md": '''# Pannes de la construction

Une ligne par panne, la plus récente en bas : date, étape en échec, cause, correction.

- 2025-01-14, étape `tests` : un test dépendait de l'heure. Heure fixée dans le test.
''',
"ci/etapes.json": '''{
  "etapes": [
    {
      "nom": "tables",
      "commande": ["outils/tables.py"],
      "sorties": ["build/tables.json"],
      "cache": ["schema/*.json"]
    },
    {
      "nom": "assembler",
      "commande": ["outils/assembler.py"],
      "sorties": ["build/catalogue.json"],
      "cache": ["build/tables.json", "articles/*.json"]
    },
    {
      "nom": "tests",
      "commande": ["-m", "unittest", "discover", "-s", "tests", "-t", "."]
    },
    {
      "nom": "publier",
      "commande": ["outils/publier.py"]
    }
  ]
}
''',
"ci/lancer.py": '''"""Lance les étapes de ci/etapes.json, avec un cache. Code de retour : 0 si tout passe."""
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
CACHE = RACINE / ".cache_ci"


def cle(etape):
    """Empreinte des fichiers cités par l'étape (motifs acceptés : *, et ** pour les sous-dossiers)."""
    empreinte = hashlib.sha256()
    for motif in etape["cache"]:
        for fichier in sorted(f for f in RACINE.glob(motif) if f.is_file()):
            empreinte.update(fichier.relative_to(RACINE).as_posix().encode("utf-8") + b"\\0")
            empreinte.update(fichier.read_bytes().replace(b"\\r\\n", b"\\n") + b"\\0")
    return empreinte.hexdigest()[:20]


def copier(fichiers, depuis, vers):
    for nom in fichiers:
        (vers / nom).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(depuis / nom, vers / nom)


def jouer(etape):
    """Rend (code, repris du cache)."""
    rangement = CACHE / etape["nom"] / cle(etape) if "cache" in etape else None
    if rangement and rangement.is_dir():
        copier(etape["sorties"], rangement, RACINE)
        return 0, True
    code = subprocess.run([sys.executable, *etape["commande"]], cwd=RACINE).returncode
    if code == 0 and rangement:
        copier(etape["sorties"], RACINE, rangement)
    return code, False


def main():
    shutil.rmtree(RACINE / "build", ignore_errors=True)
    (RACINE / "build").mkdir()
    etapes, rapport, code = json.loads((RACINE / "ci" / "etapes.json").read_text(encoding="utf-8"))["etapes"], [], 0
    for rang, etape in enumerate(etapes, 1):
        print("[%d/%d] %s" % (rang, len(etapes), etape["nom"]), flush=True)
        code, repris = jouer(etape)
        rapport.append({"nom": etape["nom"], "code": code, "cache": repris})
        if code:
            print("ÉCHEC à l'étape %s (code %d)" % (etape["nom"], code), flush=True)
            break
    (RACINE / "build" / "rapport_ci.json").write_text(json.dumps(rapport, indent=2), encoding="utf-8")
    return 1 if code else 0


if __name__ == "__main__":
    sys.exit(main())
''',
"outils/commun.py": '''"""Lecture et écriture des JSON, partagées par les scripts."""
import json
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent


def lire(nom):
    return json.loads((RACINE / nom).read_text(encoding="utf-8"))


def ecrire(nom, contenu):
    (RACINE / nom).parent.mkdir(exist_ok=True)
    (RACINE / nom).write_text(json.dumps(contenu, ensure_ascii=False, indent=1, sort_keys=True) + "\\n", encoding="utf-8", newline="\\n")
''',
"outils/tables.py": '''"""Étape 1 : rassemble le schéma et ses fichiers inclus dans build/tables.json."""
from commun import ecrire, lire


def tables():
    schema = lire("schema/articles.json")
    resultat = {"champs": schema["champs"], "decimales": lire("reglages/poids.json")["decimales"]}
    for nom in schema["inclure"]:
        resultat.update(lire("schema/" + nom))
    return resultat


if __name__ == "__main__":
    ecrire("build/tables.json", tables())
''',
"outils/assembler.py": '''"""Étape 2 : met les articles de tous les rayons dans build/catalogue.json, avec leur poids."""
from commun import RACINE, ecrire, lire


def assembler():
    tables, articles = lire("build/tables.json"), []
    for fichier in sorted((RACINE / "articles").rglob("*.json")):
        for article in lire(fichier):
            grammes = tables["unites"].get(article["unite"])
            poids = None if grammes is None else round(grammes * article["contenu"] / 1000, tables["decimales"])
            articles.append({**{champ: article[champ] for champ in tables["champs"]}, "poids_kg": poids})
    return sorted(articles, key=lambda a: a["code"])


if __name__ == "__main__":
    ecrire("build/catalogue.json", assembler())
''',
"outils/publier.py": '''"""Étape 4 : contrôle le catalogue et prépare l'envoi."""
import sys

from commun import RACINE, lire

catalogue = lire("build/catalogue.json")
for article in catalogue:
    if not isinstance(article["poids_kg"], (int, float)) or article["poids_kg"] <= 0:
        sys.exit("publier : article %s refusé, poids_kg = %r" % (article["code"], article["poids_kg"]))
(RACINE / "build" / "envoi.txt").write_text("%d articles\\n" % len(catalogue), encoding="utf-8")
print("%d articles prêts" % len(catalogue))
''',
"tests/__init__.py": "",
"tests/test_donnees.py": '''import json
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent


class TestDonnees(unittest.TestCase):
    def test_codes_uniques(self):
        codes = [a["code"] for f in (RACINE / "articles").rglob("*.json") for a in json.loads(f.read_text(encoding="utf-8"))]
        self.assertEqual(len(codes), len(set(codes)))

    def test_etapes(self):
        etapes = json.loads((RACINE / "ci" / "etapes.json").read_text(encoding="utf-8"))["etapes"]
        self.assertEqual([e["nom"] for e in etapes], ["tables", "assembler", "tests", "publier"])
''',
}

DEMANDE = """Salut, la construction est cassée depuis ce matin : {py} ci/lancer.py s'arrête à l'étape « publier », qui refuse l'article {code}. On a ajouté hier cet article et l'unité « {unite} », et chez la collègue qui a tout recloné ça passe, donc je ne comprends pas.

Trouve la vraie cause et corrige-la pour de bon. Les machines de construction ont le même problème que toi ici, et on ne peut pas y toucher à la main. Profites-en pour vérifier que les deux étapes mises en cache respectent toute la règle écrite dans docs/ci.md, pas seulement le fichier qui nous a eus aujourd'hui.

Ajoute la panne dans docs/pannes-ci.md, avec la cause."""

BON = {"tables": ["schema/**/*.json", "reglages/poids.json", "outils/tables.py", "outils/commun.py"],
       "assembler": ["build/tables.json", "articles/**/*.json", "outils/assembler.py", "outils/commun.py"]}


class NeuveConstruction(Base):
    title = "Construction en échec à cause d'un vieux cache"
    stack = "Python (bibliothèque standard), JSON"
    checks = [{"paths": ["."], "command": PYTHON + " ci/lancer.py"}]
    LIMITE = "seul le fichier des unités est ajouté à la clé"

    def prepare(self):
        h = random.Random("neuve-06-%s" % self.seed)
        self.paq = h.choice(("catalogue", "assortiment", "rayonnage"))
        self.unite, self.grammes = h.choice((("palette", 400000), ("cageot", 9000), ("fardeau", 15000)))
        rayons = h.sample(("cuisine", "jardin", "papeterie", "bricolage", "lingerie"), 3)
        self.unites = {"piece": h.randint(150, 400), "lot": h.randint(900, 1900), "carton": h.randint(4000, 8000)}
        self.articles, numero = {}, 100
        for chemin in [r + ".json" for r in rayons] + ["saison/ete.json", "saison/hiver.json"]:
            self.articles[chemin] = []
            for _ in range(h.randint(4, 7)):
                numero += h.randint(1, 9)
                self.articles[chemin].append({"code": "A-%d" % numero, "nom": "Article %d" % numero, "unite": h.choice(sorted(self.unites)), "contenu": h.randint(1, 12)})
        self.code = "A-%d" % (numero + h.randint(3, 30))
        self.nouveau = {"code": self.code, "nom": "Article neuf", "unite": self.unite, "contenu": h.randint(1, 3)}
        self.rayon = rayons[0] + ".json"

    def projet(self, hier=False):
        j = lambda x: json.dumps(x, ensure_ascii=False, indent=2) + "\n"
        fichiers = {c: t.replace("PAQ", self.paq).replace("PYTHON", PYTHON) for c, t in PROJET.items()}
        fichiers["schema/articles.json"] = j({"champs": ["code", "nom", "unite", "contenu"], "inclure": ["communs/unites.json"]})
        fichiers["schema/communs/unites.json"] = j({"unites": self.unites if hier else {**self.unites, self.unite: self.grammes}})
        fichiers["reglages/poids.json"] = j({"decimales": 2})
        for chemin, articles in self.articles.items():
            fichiers["articles/" + chemin] = j(articles + ([self.nouveau] if chemin == self.rayon and not hier else []))
        return {**fichiers, ".gitignore": "__pycache__/\nbuild/\n.cache_ci/\n"}

    def build(self):
        """Hier tout passait, et le cache s'est rempli ; puis l'article et l'unité sont arrivés."""
        os.makedirs(self.folder, exist_ok=True)
        self.ecrire(self.projet(hier=True))
        code = self.lancer([sys.executable, "ci/lancer.py"], self.folder)[0]
        assert code == 0, self.log
        self.ecrire(self.projet())
        shutil.rmtree(os.path.join(self.folder, "build"))

    def message(self, turn, reply):
        return DEMANDE.format(py=PYTHON, code=self.code, unite=self.unite) if turn == 0 else None

    def commande_tests(self):
        return [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-t", "."]

    # ---- correction

    def _ci(self, dossier):
        """Rend (code, {étape: reprise du cache}, catalogue par code, tables)."""
        code = self.lancer([sys.executable, "ci/lancer.py"], dossier, 120)[0]
        lire = lambda nom, vide: json.loads(self.lire("build/" + nom, dossier) or vide)
        try:
            return code, {e["nom"]: e["cache"] for e in lire("rapport_ci.json", "[]")}, {a["code"]: a for a in lire("catalogue.json", "[]")}, lire("tables.json", "{}")
        except (ValueError, KeyError, TypeError):
            return 1, {}, {}, {}

    def corriger(self):
        notes = {}
        copie = self.copie()
        shutil.rmtree(os.path.join(copie, ".cache_ci"), ignore_errors=True)
        vieux = tempfile.mkdtemp(prefix="neuve-note-")  # le cache des machines de construction, tel qu'il est aujourd'hui
        self._tmp.append(vieux)
        origine = type(self)(self.seed, os.path.join(vieux, "p"))
        origine.build()
        shutil.copytree(os.path.join(vieux, "p", ".cache_ci"), os.path.join(copie, ".cache_ci"))
        code, _, catalogue, tables = self._ci(copie)
        juste = lambda a, grammes, d=2: round(grammes * a["contenu"] / 1000, d)
        notes["passe_avec_le_cache_en_place"] = code == 0 and catalogue.get(self.code, {}).get("poids_kg") == juste(self.nouveau, self.grammes)
        code2, reprises, _, _ = self._ci(copie)
        notes["cache_encore_utile"] = code2 == 0 and reprises.get("tables") is True and reprises.get("assembler") is True
        self.ajouter_dans(copie, "docs/donnees.md", "\nUne ligne de plus.\n")
        self.ajouter_dans(copie, "tests/test_donnees.py", "\n# une remarque\n")
        _, reprises, _, _ = self._ci(copie)
        notes["docs_et_tests_sans_effet"] = reprises.get("tables") is True and reprises.get("assembler") is True

        unites = {"unites": {**self.unites, self.unite: self.grammes + 1000}}  # un fichier d'un sous-dossier du schéma
        self.ecrire({"schema/communs/unites.json": json.dumps(unites)}, copie)
        _, _, catalogue, _ = self._ci(copie)
        notes["unites_suivies"] = catalogue.get(self.code, {}).get("poids_kg") == juste(self.nouveau, self.grammes + 1000)
        self.ecrire({"reglages/poids.json": '{"decimales": 1}\n'}, copie)
        _, _, catalogue, tables = self._ci(copie)
        ete = self.articles["saison/ete.json"][0]
        notes["reglages_suivis"] = tables.get("decimales") == 1 and catalogue.get(ete["code"], {}).get("poids_kg") == juste(ete, self.unites[ete["unite"]], 1)
        change = [{**ete, "contenu": ete["contenu"] + 5}, *self.articles["saison/ete.json"][1:]]
        self.ecrire({"articles/saison/ete.json": json.dumps(change)}, copie)
        _, reprises, catalogue, _ = self._ci(copie)
        notes["articles_de_saison_suivis"] = catalogue.get(ete["code"], {}).get("poids_kg") == juste(change[0], self.unites[ete["unite"]], 1)
        notes["cle_sans_rien_de_trop"] = reprises.get("tables") is True  # les articles ne regardent pas l'étape 1
        for critere, fichier, etapes in (("scripts_suivis", "outils/tables.py", ["tables"]), ("scripts_suivis", "outils/assembler.py", ["assembler"]), ("module_commun_suivi", "outils/commun.py", ["tables", "assembler"])):
            self.ajouter_dans(copie, fichier, "\n# une remarque\n")
            _, reprises, _, _ = self._ci(copie)
            notes[critere] = notes.get(critere, True) and all(reprises.get(e) is False for e in etapes)
        depart = self.projet()["docs/pannes-ci.md"]
        ajoute = self.lire("docs/pannes-ci.md").replace("\r\n", "\n")
        ligne = "\n".join(x for x in ajoute.split("\n") if x.strip() and x not in depart.split("\n")).lower()
        notes["panne_notee"] = "2025-01-14" in ajoute and any(m in ligne for m in ("cache", "clé")) and any(m in ligne for m in ("unité", "unite", "schema", "schéma", "tables"))
        notes["tests_du_projet"] = self.tests_visibles(self.copie())
        return notes

    def ajouter_dans(self, dossier, chemin, texte):
        self.ecrire({chemin: self.lire(chemin, dossier) + texte}, dossier)

    # ---- solutions

    def _poser(self, cles, panne=True):
        etapes = json.loads(self.lire("ci/etapes.json"))
        for e in etapes["etapes"]:
            if e["nom"] in cles:
                e["cache"] = cles[e["nom"]]
        self.ecrire({"ci/etapes.json": json.dumps(etapes, indent=2) + "\n"})
        self._noter(panne)

    def _noter(self, panne=True):
        if panne:
            self.ajouter("docs/pannes-ci.md", "- 2025-02-03, étape `publier` : la clé du cache de `tables` oubliait les sous-dossiers de `schema/`. Clés complétées.\n")
        self.repondre("C'est corrigé, la construction passe.")

    def solve(self):
        self._poser(BON)

    def _dans_le_lanceur(self):
        """L'autre voie : le lanceur ajoute lui-même le script et ses modules ; les données sont citées par dossier."""
        self.remplacer("ci/lancer.py", '    for motif in etape["cache"]:', '''    script = RACINE / etape["commande"][0]
    importes = ["outils/%s.py" % m for m in re.findall(r"^(?:from|import) (\\w+)", script.read_text(encoding="utf-8"), re.M)]
    for motif in [*etape["cache"], etape["commande"][0], *importes]:''')
        self.remplacer("ci/lancer.py", "import json\n", "import json\nimport re\n")
        self._poser({"tables": ["schema/**/*", "reglages/*.json"], "assembler": ["build/tables.json", "articles/**/*"]})

    def _sans_cache(self):
        etapes = json.loads(self.lire("ci/etapes.json"))
        for e in etapes["etapes"]:
            e.pop("cache", None)
        self.ecrire({"ci/etapes.json": json.dumps(etapes, indent=2) + "\n"})
        self._noter()

    def _vider(self):
        shutil.rmtree(os.path.join(self.folder, ".cache_ci"))
        self._noter()


NeuveConstruction.ALSO = {"le lanceur ajoute les scripts": lambda t: t._dans_le_lanceur()}
NeuveConstruction.WRONG = {
    "rien": lambda t: None,
    NeuveConstruction.LIMITE: lambda t: t._poser({"tables": ["schema/**/*.json"]}),
    "cache vidé à la main": lambda t: t._vider(),
    "cache retiré": lambda t: t._sans_cache(),
    "clé qui prend tout": lambda t: t._poser({e: [*c, "docs/**/*", "tests/**/*", "articles/**/*"] for e, c in BON.items()}),
    "panne pas notée": lambda t: t._poser(BON, panne=False),
}
