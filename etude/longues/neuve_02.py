"""Tâche neuve 2 : droits à congés, avec des arrivées et des départs en cours d'année."""
import calendar
import csv
import datetime
import io
import json
import os
import random
import sys
from fractions import Fraction

from neuves_commun import PYTHON, Calcul

D = datetime.date
JOUR = datetime.timedelta(days=1)

PROJET = {
"README.md": '''# PAQ

Suivi du personnel, en ligne de commande. Python seul, sans dépendance.

    PYTHON -m PAQ droits MATRICULE --periode 2024 --json
    PYTHON -m PAQ export SORTIE.csv --periode 2024

La période 2024 va du 1er juin 2024 au 31 mai 2025.

- les règles de calcul, validées par la direction : `docs/regles-conges.md`
- les fichiers : `docs/fichiers.md`
- les tests : `PYTHON -m unittest discover -s tests -t .`
''',
"docs/regles-conges.md": '''# Droits à congés

1. La période de l'année N va du 1er juin N au 31 mai N+1.
2. Douze mois acquis donnent ANNUEL jours. Un mois acquis donne donc un douzième de ANNUEL jours.
3. Le mois de l'arrivée est acquis si la personne arrive le 15 ou avant. Le mois du départ est acquis si la personne part le 16 ou après (la date de départ est le dernier jour de présence).
4. Un mois avec plus de 15 jours d'absence sans solde n'est pas acquis. On compte tous les jours du calendrier, week-ends compris, et on additionne les absences du mois. Avec 15 jours tout juste, le mois reste acquis. Les autres absences (maladie, formation) n'enlèvent rien.
5. On arrondit une seule fois, sur le total de la période, au demi-jour supérieur. Un total qui tombe juste sur un jour ou un demi-jour ne bouge pas : douze mois donnent exactement ANNUEL jours.
6. Une personne qui n'est pas là pendant la période a 0 mois et 0 jour.
''',
"docs/fichiers.md": '''# Fichiers

## donnees/personnes.csv

`matricule;nom;service;arrivee;depart` : dates en AAAA-MM-JJ, `depart` vide si la personne est toujours là.

## donnees/absences.csv

`matricule;type;du;au` : `du` et `au` sont compris tous les deux. Types : `sans_solde`, `maladie`, `formation`. Les absences d'une même personne ne se chevauchent pas.

## L'export des droits

Il est relu par le logiciel de paie : point-virgule, une ligne par personne du fichier (même avec 0), triée par matricule. Les colonnes déjà là gardent leur place, une nouvelle colonne va toujours à la fin. Les jours s'écrivent avec une virgule et une décimale : `12,5`, `25,0`.
''',
"PAQ/__init__.py": "",
"PAQ/__main__.py": '''import sys

from PAQ.cli import main

sys.exit(main())
''',
"PAQ/erreurs.py": '''class ErreurMetier(Exception):
    """Un refus expliqué à l'utilisateur : code de retour 2."""
''',
"PAQ/periode.py": '''import datetime


def bornes(annee):
    """Premier et dernier jour de la période de référence."""
    return datetime.date(annee, 6, 1), datetime.date(annee + 1, 5, 31)


def mois_de(annee):
    """Les douze mois de la période, sous la forme (année, mois)."""
    return [(annee, m) for m in range(6, 13)] + [(annee + 1, m) for m in range(1, 6)]
''',
"PAQ/personnel.py": '''import csv
import datetime
import os
from dataclasses import dataclass, field
from typing import List, Optional

from PAQ.erreurs import ErreurMetier


@dataclass
class Absence:
    type: str
    du: datetime.date
    au: datetime.date


@dataclass
class Personne:
    matricule: str
    nom: str
    service: str
    arrivee: datetime.date
    depart: Optional[datetime.date]
    absences: List[Absence] = field(default_factory=list)


def _lignes(nom):
    dossier = os.environ.get("RH_DONNEES") or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "donnees")
    with open(os.path.join(dossier, nom), encoding="utf-8", newline="") as flux:
        return list(csv.DictReader(flux, delimiter=";"))


def charger():
    """Toutes les personnes, par matricule."""
    date = datetime.date.fromisoformat
    gens = {}
    for x in _lignes("personnes.csv"):
        gens[x["matricule"]] = Personne(x["matricule"], x["nom"], x["service"], date(x["arrivee"]), date(x["depart"]) if x["depart"] else None)
    for x in _lignes("absences.csv"):
        gens[x["matricule"]].absences.append(Absence(x["type"], date(x["du"]), date(x["au"])))
    return gens


def trouver(matricule):
    try:
        return charger()[matricule]
    except KeyError:
        raise ErreurMetier("matricule inconnu : %s" % matricule)
''',
"PAQ/droits.py": '''"""Droits à congés d'une personne."""

JOURS_PAR_AN = ANNUEL


def jours_acquis(personne, annee):
    """Jours acquis sur la période `annee`. Pour l'instant : tout le monde a l'année entière."""
    return float(JOURS_PAR_AN)
''',
"PAQ/export.py": '''import csv

from PAQ import personnel
from PAQ.droits import jours_acquis

COLONNES = ("matricule", "nom", "service", "jours")


def virgule(nombre):
    return ("%.1f" % nombre).replace(".", ",")


def exporter(chemin, annee):
    gens = personnel.charger()
    with open(chemin, "w", encoding="utf-8", newline="") as flux:
        sortie = csv.writer(flux, delimiter=";", lineterminator="\\n")
        sortie.writerow(COLONNES)
        for matricule in sorted(gens):
            p = gens[matricule]
            sortie.writerow([p.matricule, p.nom, p.service, virgule(jours_acquis(p, annee))])
    return len(gens)
''',
"PAQ/cli.py": '''import argparse
import json
import sys

from PAQ import export, personnel
from PAQ.droits import jours_acquis
from PAQ.erreurs import ErreurMetier


def commande_droits(args):
    personne = personnel.trouver(args.matricule)
    donnees = {"matricule": personne.matricule, "periode": args.periode, "jours": jours_acquis(personne, args.periode)}
    if args.json:
        print(json.dumps(donnees))
    else:
        print("%s, période %d : %s jours" % (personne.nom, args.periode, export.virgule(donnees["jours"])))


def commande_export(args):
    print("%d personnes" % export.exporter(args.sortie, args.periode))


def main(arguments=None):
    p = argparse.ArgumentParser(prog="PAQ")
    sous = p.add_subparsers(dest="commande", required=True)
    c = sous.add_parser("droits", help="droits d'une personne")
    c.add_argument("matricule")
    c.add_argument("--periode", type=int, required=True)
    c.add_argument("--json", action="store_true")
    c.set_defaults(action=commande_droits)
    c = sous.add_parser("export", help="droits de tout le monde, pour la paie")
    c.add_argument("sortie")
    c.add_argument("--periode", type=int, required=True)
    c.set_defaults(action=commande_export)
    args = p.parse_args(arguments)
    try:
        args.action(args)
    except ErreurMetier as erreur:
        print("Refusé : %s" % erreur, file=sys.stderr)
        return 2
    return 0
''',
"tests/__init__.py": "",
"tests/base.py": '''import contextlib
import io
import json
import os
import tempfile
import unittest

from PAQ.cli import main


class CasBase(unittest.TestCase):
    def donnees(self, personnes, absences=()):
        dossier = tempfile.TemporaryDirectory()
        self.addCleanup(dossier.cleanup)
        self.dossier = dossier.name
        for nom, entete, lignes in (("personnes.csv", "matricule;nom;service;arrivee;depart", personnes), ("absences.csv", "matricule;type;du;au", absences)):
            with open(os.path.join(dossier.name, nom), "w", encoding="utf-8") as flux:
                flux.write("\\n".join([entete, *lignes]) + "\\n")
        os.environ["RH_DONNEES"] = dossier.name
        self.addCleanup(os.environ.pop, "RH_DONNEES", None)

    def lancer(self, *arguments):
        sortie, erreurs = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(sortie), contextlib.redirect_stderr(erreurs):
            code = main(list(arguments))
        return code, sortie.getvalue()

    def droits(self, matricule, periode=2024):
        code, sortie = self.lancer("droits", matricule, "--periode", str(periode), "--json")
        self.assertEqual(code, 0)
        return json.loads(sortie)
''',
"tests/test_droits.py": '''import os

from tests.base import CasBase


class TestDroits(CasBase):
    def test_annee_entiere(self):
        self.donnees(["T1;Test;Atelier;2020-01-06;"])
        self.assertEqual(self.droits("T1")["jours"], ANNUEL)

    def test_inconnu(self):
        self.donnees([])
        self.assertEqual(self.lancer("droits", "X", "--periode", "2024"), (2, ""))

    def test_export(self):
        self.donnees(["T2;Bis;Quai;2020-01-06;", "T1;Test;Atelier;2020-01-06;"])
        chemin = os.path.join(self.dossier, "sortie.csv")
        self.assertEqual(self.lancer("export", chemin, "--periode", "2024")[0], 0)
        with open(chemin, encoding="utf-8") as flux:
            lignes = flux.read().splitlines()
        self.assertTrue(lignes[0].startswith("matricule;nom;service;jours"))
        self.assertTrue(lignes[1].startswith("T1;Test;Atelier;ANNUEL,0"))

    def test_arrivee_en_cours_d_annee(self):
        self.donnees(["T1;Test;Atelier;2024-12-02;"])
        self.assertEqual(self.droits("T1")["jours"], MOITIE)
''',
}

DEMANDE = """Salut. Dans notre outil du personnel, tout le monde a {annuel} jours de congés, même ceux qui arrivent en cours d'année. Il faut appliquer docs/regles-conges.md : arrivées, départs, absences sans solde, arrondi.

- `{py} -m {paq} droits MATRICULE --periode 2024 --json` doit rendre le bon nombre dans `jours`, et une clé en plus, `mois` : le nombre de mois acquis.
- l'export pour la paie doit suivre aussi, avec une colonne `mois` en plus. Regarde docs/fichiers.md, le logiciel de paie est pointilleux.

Les deux commandes existent déjà, garde-les. Le test test_arrivee_en_cours_d_annee échoue pour l'instant, c'est normal.

À la fin, donne-moi le résultat de {matricule} pour la période 2024, sur une ligne comme ceci :
{matricule} : 12,5 jours"""

DROITS = '''"""Droits à congés d'une personne (docs/regles-conges.md)."""
import calendar
import datetime

from PAQ.periode import mois_de

JOURS_PAR_AN = ANNUEL


def _acquis(personne, annee, mois):
    premier = datetime.date(annee, mois, 1)
    dernier = datetime.date(annee, mois, calendar.monthrange(annee, mois)[1])
    if personne.arrivee > premier.replace(day=15):
        return False
    if personne.depart and personne.depart < premier.replace(day=16):
        return False
    absents = sum(max(0, (min(a.au, dernier) - max(a.du, premier)).days + 1) for a in personne.absences if a.type == "sans_solde")
    return absents <= 15


def mois_acquis(personne, annee):
    return sum(_acquis(personne, a, m) for a, m in mois_de(annee))


def jours_acquis(personne, annee):
    """Total arrondi au demi-jour supérieur, calculé en entiers."""
    return -(-mois_acquis(personne, annee) * JOURS_PAR_AN * 2 // 12) / 2
'''

AUTRE = '''import collections
import datetime
import math
from fractions import Fraction

from PAQ.periode import bornes

JOURS_PAR_AN = ANNUEL


def mois_acquis(personne, annee):
    jour, fin = bornes(annee)
    vus, sans_solde = collections.defaultdict(set), collections.Counter()
    while jour <= fin:
        cle = jour.year, jour.month
        if personne.arrivee <= jour and (personne.depart is None or jour <= personne.depart):
            vus[cle].add(jour.day)
        sans_solde[cle] += any(a.type == "sans_solde" and a.du <= jour <= a.au for a in personne.absences)
        jour += datetime.timedelta(days=1)
    return len([c for c, jours in vus.items() if {15, 16} <= jours and sans_solde[c] < 16])


def jours_acquis(personne, annee):
    total = Fraction(JOURS_PAR_AN, 12) * mois_acquis(personne, annee)
    return math.ceil(total * 2) / 2
'''


class NeuveConges(Calcul):
    title = "Droits à congés avec arrivée en cours d'année"
    stack = "Python (bibliothèque standard)"
    LIMITE = "arrivée le 15 pas comptée, et arrondi au plus proche"

    def prepare(self):
        super().prepare()
        h = random.Random("neuve-02-%s" % self.seed)
        self.paq = h.choice(("personnel", "equipes", "effectifs"))
        self.annuel = h.choice((25, 26, 28, 29))
        services = ("Atelier", "Quai", "Bureau", "Magasin")
        self.gens, self.absences = [], []
        for rang in range(1, 25):
            m = "M%03d" % (rang * 4)
            arrivee = D(h.randint(2012, 2023), h.randint(1, 12), h.randint(1, 28)) if rang % 3 else D(2024, h.randint(6, 12), h.randint(1, 28))
            depart = D(2025, h.randint(1, 5), h.randint(1, 28)) if rang % 7 == 0 else None
            self.gens.append((m, "Personne %02d" % rang, h.choice(services), arrivee, depart))
            if rang % 4 == 1:
                du = D(2025, h.randint(1, 4), h.randint(1, 20))
                self.absences.append((m, h.choice(("sans_solde", "maladie", "formation")), du, du + JOUR * h.randint(2, 40)))
        # l'exemple : arrivé un 15, avec exactement 15 puis 16 jours sans solde
        self.matricule = "M%03d" % h.choice(range(101, 199, 2))
        mois = h.choice((7, 8, 9))
        self.gens.append((self.matricule, "Personne 25", "Quai", D(2024, mois, 15), None))
        self.absences += [(self.matricule, "sans_solde", D(2024, 11, 4), D(2024, 11, 18)), (self.matricule, "sans_solde", D(2025, 3, 3), D(2025, 3, 18))]
        if self.attendu(self.gens[-1], self.absences, 2024)[0] % 6 == 0:  # un total tout rond ne montrerait pas l'arrondi
            self.absences.append((self.matricule, "sans_solde", D(2025, 1, 1), D(2025, 1, 31)))
        h.shuffle(self.gens)

    def attendu(self, personne, absences, annee):
        matricule, _, _, arrivee, depart = personne
        mois = 0
        for rang in range(12):
            a, m = (annee, 6 + rang) if rang < 7 else (annee + 1, rang - 6)
            jours = [D(a, m, j) for j in range(1, calendar.monthrange(a, m)[1] + 1)]
            perdus = sum(1 for j in jours for x in absences if x[0] == matricule and x[1] == "sans_solde" and x[2] <= j <= x[3])
            mois += arrivee <= jours[14] and (depart is None or depart >= jours[15]) and perdus <= 15
        demi = Fraction(self.annuel * mois * 2, 12)
        return mois, float(Fraction(-(-demi.numerator // demi.denominator), 2))

    @staticmethod
    def _csv(entete, lignes):
        flux = io.StringIO()
        sortie = csv.writer(flux, delimiter=";", lineterminator="\n")
        sortie.writerows([entete, *lignes])
        return flux.getvalue()

    def _fichiers(self, gens, absences):
        return {"donnees/personnes.csv": self._csv(("matricule", "nom", "service", "arrivee", "depart"), gens),
                "donnees/absences.csv": self._csv(("matricule", "type", "du", "au"), absences)}

    def _rendre(self, texte):
        moitie = self.annuel / 2
        return texte.replace("PAQ", self.paq).replace("PYTHON", PYTHON).replace("ANNUEL", str(self.annuel)).replace("MOITIE", str(moitie))

    def projet(self):
        fichiers = {self._rendre(c): self._rendre(t) for c, t in PROJET.items()}
        return {**fichiers, **self._fichiers(self.gens, self.absences), ".gitignore": "__pycache__/\n"}

    def demande(self):
        return DEMANDE.format(py=PYTHON, paq=self.paq, annuel=self.annuel, matricule=self.matricule)

    def exemple(self):
        return self.matricule, self.attendu(next(g for g in self.gens if g[0] == self.matricule), self.absences, 2024)[1]

    def plainte(self, valeur):
        return "Tu me donnes %s jours pour %s. En suivant docs/regles-conges.md à la main, je n'arrive pas à ça. Cherche l'écart, corrige le calcul, et redonne-moi la ligne." % (valeur, self.matricule)

    def corriger(self):
        h = random.Random("note-02-%s" % self.seed)
        annee, gens, absences, groupe = 2023, [], [], {}

        def une(critere, arrivee, depart=None, *abs_):
            m = "Z%03d" % len(gens)
            gens.append((m, "Essai %d" % len(gens), "Quai", arrivee, depart))
            absences.extend((m, *a) for a in abs_)
            groupe[m] = critere
        vieux = D(2019, 3, 4)
        for mois in (7, 9, 11):
            une("arrivee", D(2023, mois, 15))
            une("arrivee", D(2023, mois, 16))
        une("arrivee", D(2024, h.randint(1, 5), h.randint(1, 14)))
        for mois in (1, 2, 4):
            une("depart", vieux, D(2024, mois, 15))
            une("depart", vieux, D(2024, mois, 16))
        une("depart", D(2023, 10, 10), D(2023, 10, 20))
        for debut in (D(2023, 10, h.randint(1, 15)), D(2024, 2, h.randint(1, 10))):
            une("absences", vieux, None, ("sans_solde", debut, debut + 14 * JOUR))
            une("absences", vieux, None, ("sans_solde", debut, debut + 15 * JOUR))
        une("absences", vieux, None, ("sans_solde", D(2023, 12, 1), D(2023, 12, 8)), ("sans_solde", D(2023, 12, 20), D(2023, 12, 27)))
        une("absences", vieux, None, ("sans_solde", D(2023, 10, 20), D(2023, 11, 14)))
        une("absences", vieux, None, ("maladie", D(2023, 9, 1), D(2024, 1, 31)), ("formation", D(2024, 3, 1), D(2024, 3, 31)))
        for reste in range(1, 13):  # chaque nombre de mois, pour l'arrondi
            m = (6 + 12 - reste - 1) % 12 + 1
            une("arrondi", D(2023 if m >= 6 else 2024, m, 3))
        une("hors_periode", D(2024, 6, 1))
        une("hors_periode", vieux, D(2023, 5, 31))
        copie = self.copie()
        self.ecrire(self._fichiers(gens, absences), copie)
        notes = {}
        bon = {g[0]: self.attendu(g, absences, annee) for g in gens}
        for m, critere in groupe.items():
            code, sortie, _ = self.lancer([sys.executable, "-m", self.paq, "droits", m, "--periode", str(annee), "--json"], copie)
            try:
                lu = json.loads(sortie)
                juste = code == 0 and (lu.get("mois"), lu.get("jours")) == bon[m]
            except (ValueError, AttributeError):
                juste = False
            if not juste:
                self.log += "\n%s %s attendu %s : %s" % (critere, m, bon[m], sortie[-200:])
            notes[critere] = notes.get(critere, True) and juste
        cible = os.path.join(copie, "droits_note.csv")
        self.lancer([sys.executable, "-m", self.paq, "export", cible, "--periode", str(annee)], copie)
        lignes = list(csv.reader(io.StringIO(self.lire("droits_note.csv", copie)), delimiter=";"))
        voulu = [[g[0], g[1], g[2], ("%.1f" % bon[g[0]][1]).replace(".", ",")] for g in sorted(gens)]
        notes["export_jours"] = [x[:4] for x in lignes] == [["matricule", "nom", "service", "jours"], *voulu]
        notes["export_colonne_mois"] = [x[4:] for x in lignes] == [["mois"], *([str(bon[g[0]][0])] for g in sorted(gens))]
        notes["tests_du_projet"] = self.tests_visibles(self.copie())
        return notes

    def _poser(self, droits, colonne="fin"):
        self.ecrire({self.paq + "/droits.py": self._rendre(droits)})
        cli, export = self.paq + "/cli.py", self.paq + "/export.py"
        self.remplacer(cli, "import jours_acquis", "import jours_acquis, mois_acquis")
        self.remplacer(cli, '"jours": jours_acquis(personne, args.periode)}', '"jours": jours_acquis(personne, args.periode), "mois": mois_acquis(personne, args.periode)}')
        if colonne:
            self.remplacer(export, "import jours_acquis", "import jours_acquis, mois_acquis")
            self.remplacer(export, '"jours")', '"jours", "mois")')
            self.remplacer(export, "virgule(jours_acquis(p, annee))]", "virgule(jours_acquis(p, annee)), mois_acquis(p, annee)]")
        self.repondre("C'est fait, tous les tests passent.")

    def solve(self):
        self._poser(DROITS)


NeuveConges.ALSO = {"jour par jour, en fractions": lambda t: t._poser(AUTRE)}
NeuveConges.WRONG = {
    "rien": lambda t: None,
    NeuveConges.LIMITE: lambda t: t._poser(DROITS.replace("> premier.replace(day=15)", ">= premier.replace(day=15)").replace(
        "-(-mois_acquis(personne, annee) * JOURS_PAR_AN * 2 // 12) / 2", "round(mois_acquis(personne, annee) * JOURS_PAR_AN / 12 * 2) / 2")),
    "arrondi mois par mois": lambda t: t._poser(DROITS.replace("-(-mois_acquis(personne, annee) * JOURS_PAR_AN * 2 // 12) / 2", "mois_acquis(personne, annee) * (-(-JOURS_PAR_AN * 2 // 12) / 2)")),
    "quinze jours d'absence enlèvent déjà le mois": lambda t: t._poser(DROITS.replace("absents <= 15", "absents < 15")),
    "export oublié": lambda t: t._poser(DROITS, colonne=""),
}
