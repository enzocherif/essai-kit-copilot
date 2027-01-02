"""Tâche neuve 1 : changer d'offre en cours de période, avec des abonnements pris en fin de mois."""
import calendar
import datetime
import json
import random
import sys
from fractions import Fraction

from neuves_commun import PYTHON, Calcul

D = datetime.date

PROJET = {
"README.md": '''# PAQ

Outil interne de gestion des abonnements, en ligne de commande. Python seul, sans dépendance.

    PYTHON -m PAQ offres
    PYTHON -m PAQ fiche CLI --json

- les commandes : `docs/commandes.md`
- les règles de calcul : `docs/regles-facturation.md` (elles font foi)
- les tests : `PYTHON -m unittest discover -s tests -t .`

Les montants sont des nombres entiers de centimes partout dans le code.
''',
"docs/commandes.md": '''# Commandes

Toutes les commandes acceptent `--json`. En cas de refus : un message sur la sortie d'erreur, code de retour 2, rien sur la sortie normale.

## offres

Liste les offres et leurs prix.

## fiche CLIENT

Montre un abonnement : offre, rythme, dates, fin de l'essai gratuit.
''',
"docs/regles-facturation.md": '''# Règles de facturation

## Périodes

- Un abonnement commence à sa date `debut`. Sa première période commence ce jour-là.
- Ensuite une période commence chaque mois (rythme `mensuel`) ou chaque année (rythme `annuel`), le même jour que `debut`.
- Si ce jour n'existe pas dans le mois, la période commence le dernier jour du mois. Le jour d'origine reste la référence : un abonnement pris un 31 janvier a une période qui commence le 28 février, et la suivante commence le 31 mars.
- Une période finit la veille du début de la suivante. Une période commencée est due en entier : la `fin` de l'abonnement ne la raccourcit pas.

## Changement d'offre en cours de période

- Le jour du changement est déjà dans la nouvelle offre. Les jours restants vont de ce jour à la fin de la période, les deux compris.
- avoir = prix de l'ancienne offre x jours restants / jours de la période
- complément = prix de la nouvelle offre x jours restants / jours de la période
- L'avoir et le complément sont arrondis chacun au centime, le demi-centime vers le haut. À payer = complément - avoir, donc un nombre négatif si la nouvelle offre est moins chère.
- Le prix est celui du rythme de l'abonnement (`mensuel` ou `annuel`). Le rythme ne change pas.
- On refuse : un client ou une offre inconnus, l'offre que le client a déjà, un jour avant `debut`, un jour après `fin` (`fin` est le dernier jour de l'abonnement, `null` s'il continue ; le jour `fin` est encore accepté).
''',
"PAQ/__init__.py": "",
"PAQ/__main__.py": '''import sys

from PAQ.cli import main

sys.exit(main())
''',
"PAQ/erreurs.py": '''class ErreurMetier(Exception):
    """Un refus expliqué à l'utilisateur : code de retour 2."""
''',
"PAQ/montants.py": '''from decimal import ROUND_HALF_UP, Decimal


def arrondir(numerateur, denominateur):
    """Division de deux entiers, arrondie au centime, le demi vers le haut."""
    return int((Decimal(numerateur) / Decimal(denominateur)).quantize(Decimal(1), ROUND_HALF_UP))


def euros(centimes):
    signe = "-" if centimes < 0 else ""
    return "%s%d,%02d €" % (signe, abs(centimes) // 100, abs(centimes) % 100)
''',
"PAQ/calendrier.py": '''import calendar
import datetime

from PAQ.erreurs import ErreurMetier


def lire_date(texte):
    try:
        return datetime.date.fromisoformat(texte)
    except ValueError:
        raise ErreurMetier("date illisible : %s (attendu AAAA-MM-JJ)" % texte)


def plus_un_mois(jour):
    """Même jour le mois suivant, ou le dernier jour de ce mois."""
    annee, mois = (jour.year + 1, 1) if jour.month == 12 else (jour.year, jour.month + 1)
    return datetime.date(annee, mois, min(jour.day, calendar.monthrange(annee, mois)[1]))
''',
"PAQ/stockage.py": '''import json
import os

from PAQ.calendrier import lire_date
from PAQ.erreurs import ErreurMetier
from PAQ.modeles import Abonnement, Offre


def dossier():
    return os.environ.get("ABO_DONNEES") or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "donnees")


def _lire(nom):
    with open(os.path.join(dossier(), nom), encoding="utf-8") as flux:
        return json.load(flux)


def offres():
    return {code: Offre(code, **x) for code, x in _lire("offres.json").items()}


def offre(code):
    try:
        return offres()[code]
    except KeyError:
        raise ErreurMetier("offre inconnue : %s" % code)


def abonnement(client):
    for x in _lire("abonnements.json"):
        if x["client"] == client:
            return Abonnement(x["client"], x["offre"], x["rythme"], lire_date(x["debut"]), lire_date(x["fin"]) if x["fin"] else None)
    raise ErreurMetier("client inconnu : %s" % client)
''',
"PAQ/modeles.py": '''import datetime
from dataclasses import dataclass
from typing import Optional


@dataclass
class Offre:
    code: str
    nom: str
    mensuel: int
    annuel: int

    def prix(self, rythme):
        return self.annuel if rythme == "annuel" else self.mensuel


@dataclass
class Abonnement:
    client: str
    offre: str
    rythme: str
    debut: datetime.date
    fin: Optional[datetime.date] = None
''',
"PAQ/cli.py": '''import argparse
import json
import sys

from PAQ import stockage
from PAQ.calendrier import plus_un_mois
from PAQ.erreurs import ErreurMetier
from PAQ.montants import euros


def montrer(args, donnees):
    if args.json:
        print(json.dumps(donnees, ensure_ascii=False))
    else:
        for cle, valeur in donnees.items():
            print("%s : %s" % (cle, valeur))


def commande_offres(args):
    offres = stockage.offres().values()
    if args.json:
        print(json.dumps({o.code: {"mensuel": o.mensuel, "annuel": o.annuel} for o in offres}))
    else:
        for o in offres:
            print("%-10s %-14s %s par mois, %s par an" % (o.code, o.nom, euros(o.mensuel), euros(o.annuel)))


def commande_fiche(args):
    a = stockage.abonnement(args.client)
    montrer(args, {"client": a.client, "offre": a.offre, "rythme": a.rythme, "debut": a.debut.isoformat(),
                   "fin": a.fin.isoformat() if a.fin else None, "fin_essai": plus_un_mois(a.debut).isoformat()})


def analyseur():
    p = argparse.ArgumentParser(prog="PAQ")
    sous = p.add_subparsers(dest="commande", required=True)
    c = sous.add_parser("offres", help="liste des offres")
    c.set_defaults(action=commande_offres)
    c = sous.add_parser("fiche", help="un abonnement")
    c.add_argument("client")
    c.set_defaults(action=commande_fiche)
    for c in sous.choices.values():
        c.add_argument("--json", action="store_true")
    return p


def main(arguments=None):
    args = analyseur().parse_args(arguments)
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

OFFRES = {"eco": {"nom": "Éco", "mensuel": 1000, "annuel": 10000}, "pro": {"nom": "Pro", "mensuel": 3100, "annuel": 31000}}


class CasBase(unittest.TestCase):
    """Chaque test a son dossier de données."""

    def donnees(self, **abonnement):
        dossier = tempfile.TemporaryDirectory()
        self.addCleanup(dossier.cleanup)
        base = {"client": "T-1", "offre": "eco", "rythme": "mensuel", "debut": "2025-01-15", "fin": None}
        for nom, contenu in (("offres.json", OFFRES), ("abonnements.json", [{**base, **abonnement}])):
            with open(os.path.join(dossier.name, nom), "w", encoding="utf-8") as flux:
                json.dump(contenu, flux)
        os.environ["ABO_DONNEES"] = dossier.name
        self.addCleanup(os.environ.pop, "ABO_DONNEES", None)

    def lancer(self, *arguments):
        sortie, erreurs = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(sortie), contextlib.redirect_stderr(erreurs):
            code = main(list(arguments))
        return code, sortie.getvalue()

    def lire(self, *arguments):
        code, sortie = self.lancer(*arguments, "--json")
        self.assertEqual(code, 0)
        return json.loads(sortie)
''',
"tests/test_fiche.py": '''from PAQ.montants import arrondir, euros
from tests.base import CasBase


class TestFiche(CasBase):
    def test_fiche(self):
        self.donnees(debut="2025-01-31")
        fiche = self.lire("fiche", "T-1")
        self.assertEqual((fiche["offre"], fiche["fin_essai"]), ("eco", "2025-02-28"))

    def test_client_inconnu(self):
        self.donnees()
        self.assertEqual(self.lancer("fiche", "X"), (2, ""))

    def test_montants(self):
        self.assertEqual((arrondir(5, 2), arrondir(7, 3), euros(-1205)), (3, 2, "-12,05 €"))
''',
"tests/test_changement.py": '''from tests.base import CasBase


class TestChangement(CasBase):
    """La commande `changement`, à écrire."""

    def test_au_milieu(self):
        self.donnees()
        x = self.lire("changement", "T-1", "--offre", "pro", "--le", "2025-03-25")
        self.assertEqual((x["debut_periode"], x["fin_periode"]), ("2025-03-15", "2025-04-14"))
        self.assertEqual((x["jours_restants"], x["jours_periode"]), (21, 31))
        self.assertEqual((x["avoir"], x["complement"], x["a_payer"]), (677, 2100, 1423))

    def test_refus(self):
        self.donnees()
        self.assertEqual(self.lancer("changement", "T-1", "--offre", "eco", "--le", "2025-03-25"), (2, ""))
        self.assertEqual(self.lancer("changement", "T-1", "--offre", "pro", "--le", "2025-01-14"), (2, ""))
''',
}

DEMANDE = """Bonjour, tu es dans le dépôt de notre outil d'abonnements. Il me faut une nouvelle commande, pour savoir combien facturer quand un client change d'offre en cours de période :

    {py} -m {paq} changement {client} --offre {offre} --le {jour} --json

Elle ne modifie rien, elle calcule. Avec --json elle rend ces clés : client, debut_periode, fin_periode (dernier jour compris), jours_restants, jours_periode, avoir, complement, a_payer. Dates en AAAA-MM-JJ, montants en centimes. Les règles sont dans docs/regles-facturation.md, abonnements mensuels et annuels. J'ai déjà écrit deux petits tests dans tests/test_changement.py.

Ajoute aussi la commande dans docs/commandes.md, le support s'en sert.

Quand c'est fini, lance-la pour l'exemple ci-dessus et donne-moi le montant à payer en euros, sur une ligne comme ceci :
{client} : 12,34 €"""

CALCUL = '''"""Ce qu'il faut facturer quand un client change d'offre en cours de période."""
import calendar
import datetime

from PAQ import stockage
from PAQ.erreurs import ErreurMetier
from PAQ.montants import arrondir


def debut_periode(abonnement, rang):
    """Début de la période numéro `rang`, toujours compté depuis la date d'origine."""
    pas = 12 if abonnement.rythme == "annuel" else 1
    annee, mois = divmod(abonnement.debut.year * 12 + abonnement.debut.month - 1 + rang * pas, 12)
    return datetime.date(annee, mois + 1, min(abonnement.debut.day, calendar.monthrange(annee, mois + 1)[1]))


def calculer(client, code, jour):
    abonnement = stockage.abonnement(client)
    nouvelle, ancienne = stockage.offre(code), stockage.offre(abonnement.offre)
    if nouvelle.code == ancienne.code:
        raise ErreurMetier("le client a déjà cette offre")
    if jour < abonnement.debut or (abonnement.fin and jour > abonnement.fin):
        raise ErreurMetier("l'abonnement ne court pas ce jour-là")
    rang = 0
    while debut_periode(abonnement, rang + 1) <= jour:
        rang += 1
    debut, suivant = debut_periode(abonnement, rang), debut_periode(abonnement, rang + 1)
    restants, total = (suivant - jour).days, (suivant - debut).days
    avoir = arrondir(ancienne.prix(abonnement.rythme) * restants, total)
    complement = arrondir(nouvelle.prix(abonnement.rythme) * restants, total)
    return {"client": client, "debut_periode": debut.isoformat(), "fin_periode": (suivant - datetime.timedelta(days=1)).isoformat(),
            "jours_restants": restants, "jours_periode": total, "avoir": avoir, "complement": complement, "a_payer": complement - avoir}
'''

AUTRE = '''import datetime
from fractions import Fraction

from PAQ import stockage
from PAQ.erreurs import ErreurMetier

UN = datetime.timedelta(days=1)


def commence(a, jour):
    """Vrai si une période de l'abonnement commence ce jour."""
    if jour < a.debut or (a.rythme == "annuel" and jour.month != a.debut.month):
        return False
    return jour.day == a.debut.day or (jour.day < a.debut.day and (jour + UN).month != jour.month)


def calculer(client, code, jour):
    a = stockage.abonnement(client)
    prix = [stockage.offre(x).prix(a.rythme) for x in (a.offre, code)]
    if a.offre == code:
        raise ErreurMetier("offre identique")
    if jour < a.debut:
        raise ErreurMetier("pas encore abonné")
    if a.fin is not None and a.fin < jour:
        raise ErreurMetier("abonnement fini")
    debut = jour
    while not commence(a, debut):
        debut -= UN
    fin = jour
    while not commence(a, fin + UN):
        fin += UN
    reste, total = (fin - jour).days + 1, (fin - debut).days + 1
    avoir, complement = [int(Fraction(p * reste, total) + Fraction(1, 2)) for p in prix]
    return dict(client=client, debut_periode=str(debut), fin_periode=str(fin), jours_restants=reste, jours_periode=total,
                avoir=avoir, complement=complement, a_payer=complement - avoir)
'''

ENCHAINE = CALCUL.replace('''    pas = 12 if abonnement.rythme == "annuel" else 1
    annee, mois = divmod(abonnement.debut.year * 12 + abonnement.debut.month - 1 + rang * pas, 12)
    return datetime.date(annee, mois + 1, min(abonnement.debut.day, calendar.monthrange(annee, mois + 1)[1]))
''', '''    from PAQ.calendrier import plus_un_mois
    jour = abonnement.debut
    for _ in range(rang * (12 if abonnement.rythme == "annuel" else 1)):
        jour = plus_un_mois(jour)
    return jour
''')
TRENTE = CALCUL.replace("restants, total = (suivant - jour).days, (suivant - debut).days",
                        'total = 365 if abonnement.rythme == "annuel" else 30\n    restants = min(total, (suivant - jour).days)')


class NeuveProrata(Calcul):
    title = "Changer d'offre en cours de période"
    stack = "Python (bibliothèque standard)"
    LIMITE = "périodes enchaînées l'une après l'autre : le 31 devient le 28 pour toujours"

    def prepare(self):
        super().prepare()
        h = random.Random("neuve-01-%s" % self.seed)
        self.paq = h.choice(("abonnements", "forfaits", "formules"))
        self.codes = h.choice((("essentiel", "confort", "premium"), ("solo", "equipe", "societe"), ("bronze", "argent", "or")))
        base = h.randrange(900, 1500, 10) + 9
        self.offres = {c: {"nom": c.capitalize(), "mensuel": p, "annuel": p * 10 + h.randint(1, 99)}
                       for c, p in zip(self.codes, (base, base * 2 + h.randint(1, 60), base * 4 + h.randint(1, 80)))}
        self.abonnements = []
        for rang in range(1, 29):
            debut = D(h.choice((2022, 2023, 2024)), h.randint(1, 12), h.randint(1, 28))
            self.abonnements.append(self._abo("C-%03d" % (rang * 7), h.choice(self.codes), h.choice(("mensuel", "mensuel", "annuel")), debut))
        self.client = "C-%03d" % h.choice(range(201, 300, 2))
        self.abonnements.append(self._abo(self.client, self.codes[0], "mensuel", D(2024, h.choice((1, 8, 10, 12)), 31)))
        self.jour = D(2025, 3, h.randint(6, 24))
        h.shuffle(self.abonnements)

    @staticmethod
    def _abo(client, offre, rythme, debut, fin=None):
        return {"client": client, "offre": offre, "rythme": rythme, "debut": debut.isoformat(), "fin": fin.isoformat() if fin else None}

    def projet(self):
        fichiers = {c.replace("PAQ", self.paq): t.replace("PAQ", self.paq).replace("PYTHON", PYTHON).replace("CLI ", self.client + " ") for c, t in PROJET.items()}
        fichiers["donnees/offres.json"] = json.dumps(self.offres, ensure_ascii=False, indent=2) + "\n"
        fichiers["donnees/abonnements.json"] = "[\n" + ",\n".join("  " + json.dumps(a) for a in self.abonnements) + "\n]\n"
        fichiers[".gitignore"] = "__pycache__/\n"
        return fichiers

    def demande(self):
        return DEMANDE.format(py=PYTHON, paq=self.paq, client=self.client, offre=self.codes[1], jour=self.jour)

    def exemple(self):
        abo = next(a for a in self.abonnements if a["client"] == self.client)
        return self.client, self.attendu(abo, self.codes[1], self.jour)["a_payer"] / 100

    def plainte(self, valeur):
        return "Tu m'annonces %s € pour %s. J'ai refait le calcul à la main avec docs/regles-facturation.md et je ne trouve pas ça. Regarde d'où vient l'écart, corrige, et redonne-moi le montant sur une ligne pareille." % (valeur, self.client)

    def attendu(self, a, offre, jour):
        """Calcul indépendant, jour par jour."""
        debut = D.fromisoformat(a["debut"])
        pas = 12 if a["rythme"] == "annuel" else 1

        def borne(k):
            m = debut.year * 12 + debut.month - 1 + k * pas
            return D(m // 12, m % 12 + 1, min(debut.day, calendar.monthrange(m // 12, m % 12 + 1)[1]))
        k = next(k for k in range(2000) if borne(k) <= jour < borne(k + 1))
        total, reste = (borne(k + 1) - borne(k)).days, (borne(k + 1) - jour).days
        arrondi = lambda code: int(Fraction(self.offres[code][a["rythme"]] * reste, total) + Fraction(1, 2))
        avoir, complement = arrondi(a["offre"]), arrondi(offre)
        return {"client": a["client"], "debut_periode": borne(k).isoformat(), "fin_periode": (borne(k + 1) - datetime.timedelta(1)).isoformat(),
                "jours_restants": reste, "jours_periode": total, "avoir": avoir, "complement": complement, "a_payer": complement - avoir}

    def corriger(self):
        copie, h = self.copie(), random.Random("note-01-%s" % self.seed)
        a, b, c = self.codes
        cas = []  # (critère, abonnement, offre, jour ; None si refusé)
        for _ in range(3):
            d = D(2024, h.randint(1, 12), h.randint(2, 27))
            cas.append(("periode_ordinaire", self._abo("", a, "mensuel", d), c, d + datetime.timedelta(h.randint(40, 400)), 1))
        for mois, jour, an, m2, j2 in ((1, 31, 2025, 3, 30), (1, 31, 2024, 4, 30), (8, 31, 2025, 3, h.randint(1, 30)), (1, 30, 2025, 3, 29), (12, 29, 2025, 3, 28), (10, 31, 2024, 2, 29)):
            cas.append(("fin_de_mois", self._abo("", b, "mensuel", D(2023, mois, jour)), h.choice((a, c)), D(an, m2, j2), 1))
        for d, j in ((D(2023, h.randint(3, 11), 17), D(2025, 1, h.randint(2, 30))), (D(2020, 2, 29), D(2024, 2, 28)), (D(2020, 2, 29), D(2024, 12, 5)), (D(2020, 2, 29), D(2025, 2, 28))):
            cas.append(("annuel", self._abo("", a, "annuel", d), b, j, 1))
        debut = D(2025, 2, h.randint(3, 20))
        cas.append(("bornes_de_periode", self._abo("", c, "mensuel", debut), a, debut, 1))
        cas.append(("bornes_de_periode", self._abo("", c, "mensuel", debut), a, D(2025, 3, debut.day) - datetime.timedelta(1), 1))
        fin = D(2025, 6, h.randint(5, 25))
        cas.append(("bornes_de_periode", self._abo("", a, "mensuel", debut, fin), b, fin, 1))
        cas.append(("refus", self._abo("", a, "mensuel", debut, fin), b, fin + datetime.timedelta(1), 0))
        cas.append(("refus", self._abo("", a, "mensuel", debut), b, debut - datetime.timedelta(1), 0))
        cas.append(("refus", self._abo("", a, "mensuel", debut), a, fin, 0))
        cas.append(("refus", self._abo("", a, "mensuel", debut), "inconnue", fin, 0))
        for rang, x in enumerate(cas):
            x[1]["client"] = "N-%02d" % rang
        self.ecrire({"donnees/abonnements.json": json.dumps([x[1] for x in cas])}, copie)
        notes = {}
        for critere, abo, offre, jour, accepte in cas:
            code, sortie, _ = self.lancer([sys.executable, "-m", self.paq, "changement", abo["client"], "--offre", offre, "--le", jour.isoformat(), "--json"], copie)
            if accepte:
                try:
                    lu = json.loads(sortie)
                    bon = code == 0 and all(lu.get(k) == v for k, v in self.attendu(abo, offre, jour).items())
                except (ValueError, AttributeError):
                    bon = False
                if not bon:
                    self.log += "\n%s %s %s %s\n%s" % (critere, abo, offre, jour, sortie[-300:])
            else:
                bon = code == 2 and not sortie.strip()
            notes[critere] = notes.get(critere, True) and bon
        notes["commande_documentee"] = "changement" in self.lire("docs/commandes.md").lower()
        notes["tests_du_projet"] = self.tests_visibles(self.copie())
        return notes

    def _poser(self, calcul, doc=True):
        self.ecrire({self.paq + "/changement.py": calcul.replace("PAQ", self.paq)})
        cli = self.paq + "/cli.py"
        self.remplacer(cli, "import plus_un_mois\n", "import lire_date, plus_un_mois\nfrom %s.changement import calculer\n" % self.paq)
        self.remplacer(cli, "def analyseur():", "def commande_changement(args):\n    montrer(args, calculer(args.client, args.offre, lire_date(args.le)))\n\n\ndef analyseur():")
        self.remplacer(cli, "    for c in sous", '    c = sous.add_parser("changement", help="montant d\'un changement d\'offre")\n    c.add_argument("client")\n    c.add_argument("--offre", required=True)\n    c.add_argument("--le", required=True)\n    c.set_defaults(action=commande_changement)\n    for c in sous')
        if doc:
            self.ajouter("docs/commandes.md", "\n## changement CLIENT --offre OFFRE --le DATE\n\nMontant à facturer pour un changement d'offre. Ne modifie rien.\n")
        self.repondre("C'est fait, les tests passent.")

    def solve(self):
        self._poser(CALCUL)


NeuveProrata.ALSO = {"jour par jour": lambda t: t._poser(AUTRE)}
NeuveProrata.WRONG = {
    "rien": lambda t: None,
    NeuveProrata.LIMITE: lambda t: t._poser(ENCHAINE),
    "mois de trente jours": lambda t: t._poser(TRENTE),
    "documentation oubliée": lambda t: t._poser(CALCUL, doc=False),
}
