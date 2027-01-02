"""Tâche neuve 3 : écrire un fichier à largeur fixe d'après une spécification, avec unités et arrondis."""
import csv
import datetime
import io
import os
import random
import sys
from fractions import Fraction

from neuves_commun import PYTHON, Calcul

PROJET = {
"README.md": '''# PAQ

Convertit les relevés de compteurs vers les formats demandés par nos partenaires. Python seul, sans dépendance.

    PYTHON -m PAQ convertir ENTREE.csv SORTIE --format liste --site SITE --periode 2025-03

- le fichier d'entrée : `docs/entree.md`
- un document par format de sortie : `docs/format-liste.md`, `docs/format-r2.md`
- les tests : `PYTHON -m unittest discover -s tests -t .`
''',
"docs/entree.md": '''# Fichier d'entrée

CSV en UTF-8, séparateur point-virgule, colonnes `compteur;date;valeur;unite`.

- `date` : AAAA-MM-JJ
- `valeur` : virgule décimale, sans séparateur de milliers. Négative quand le site renvoie de l'énergie.
- `unite` : `Wh`, `kWh`, `MWh` ou `MJ`

Les appareils font parfois des lignes fausses : valeur vide ou illisible, unité inconnue.
''',
"docs/format-liste.md": '''# Format « liste »

Une ligne par relevé, dans l'ordre du fichier : `compteur date valeur unite`, séparés par une espace. Sert seulement à relire un fichier à l'écran. Les lignes ne sont pas contrôlées.
''',
"docs/format-r2.md": '''# Format « r2 »

Fichier texte ASCII, lignes à largeur fixe. Chaque ligne, la dernière aussi, finit par un seul caractère LF (`\\\\n`), sur toutes les machines. Pas de ligne vide.

## En-tête : 1 ligne de 16 caractères

| position | longueur | contenu |
|---|---|---|
| 1 | 1 | `E` |
| 2 | 6 | code du site, complété à droite par des espaces |
| 8 | 6 | période, AAAAMM |
| 14 | 3 | `KWH` |

## Détail : 1 ligne de 31 caractères par relevé

| position | longueur | contenu |
|---|---|---|
| 1 | 1 | `D` |
| 2 | 10 | compteur, complété à droite par des espaces |
| 12 | 8 | date, AAAAMMJJ |
| 20 | 12 | quantité |

Les relevés sont triés par compteur (ordre des caractères : `C10` avant `C2`), puis par date.

## Fin : 1 ligne de 21 caractères

| position | longueur | contenu |
|---|---|---|
| 1 | 1 | `F` |
| 2 | 6 | nombre de lignes de détail, complété à gauche par des zéros |
| 8 | 14 | total, écrit comme une quantité |

## Quantités

- Elles sont en kWh, avec deux décimales. On écrit le signe (`+` ou `-`), puis les chiffres sans virgule, complétés à gauche par des zéros : 12,5 kWh s'écrit `+00000001250` sur 12 caractères.
- Conversions exactes : 1 MWh = 1000 kWh, 1 kWh = 1000 Wh, 1 kWh = 3,6 MJ.
- On arrondit une seule fois, après la conversion, au centième le plus proche. Une moitié tout juste s'éloigne de zéro : 0,125 donne 0,13 et -0,125 donne -0,13.
- Une quantité qui vaut zéro après l'arrondi s'écrit toujours avec `+`.
- Le total est la somme des quantités écrites dans le détail (donc déjà arrondies).

## Lignes écartées

- Sont écartées les lignes dont l'unité est inconnue, la valeur vide ou illisible, ou la date hors de la période demandée.
- S'il reste plusieurs lignes valides pour le même compteur et la même date, seule la dernière du fichier compte. Les autres sont remplacées, elles ne sont pas « écartées ».
''',
"PAQ/__init__.py": "",
"PAQ/__main__.py": '''import sys

from PAQ.cli import main

sys.exit(main())
''',
"PAQ/erreurs.py": '''class ErreurMetier(Exception):
    """Un refus expliqué à l'utilisateur : code de retour 2."""
''',
"PAQ/lecture.py": '''import csv
from dataclasses import dataclass

from PAQ.erreurs import ErreurMetier

COLONNES = ["compteur", "date", "valeur", "unite"]


@dataclass
class Releve:
    """Une ligne du fichier, telle quelle : rien n'est encore contrôlé."""
    ligne: int  # numéro dans le fichier, l'en-tête est la ligne 1
    compteur: str
    date: str
    valeur: str
    unite: str


def lire(chemin):
    with open(chemin, encoding="utf-8", newline="") as flux:
        lecteur = csv.DictReader(flux, delimiter=";")
        if lecteur.fieldnames != COLONNES:
            raise ErreurMetier("colonnes attendues : %s" % ";".join(COLONNES))
        return [Releve(n, *(x[c].strip() for c in COLONNES)) for n, x in enumerate(lecteur, 2)]
''',
"PAQ/formats/__init__.py": '''"""Un module par format. Chacun a une fonction ecrire(releves, chemin, site, periode) qui rend le message à afficher."""
from PAQ.formats import liste

FORMATS = {"liste": liste.ecrire}
''',
"PAQ/formats/liste.py": '''def ecrire(releves, chemin, site, periode):
    with open(chemin, "w", encoding="utf-8") as flux:
        for r in releves:
            flux.write("%s %s %s %s\\n" % (r.compteur, r.date, r.valeur, r.unite))
    return "%d relevés" % len(releves)
''',
"PAQ/cli.py": '''import argparse
import re
import sys

from PAQ.erreurs import ErreurMetier
from PAQ.formats import FORMATS
from PAQ.lecture import lire


def convertir(args):
    if not re.fullmatch(r"\\d{4}-(0[1-9]|1[0-2])", args.periode):
        raise ErreurMetier("période attendue : AAAA-MM")
    print(FORMATS[args.format](lire(args.entree), args.sortie, args.site, args.periode))


def main(arguments=None):
    p = argparse.ArgumentParser(prog="PAQ")
    sous = p.add_subparsers(dest="commande", required=True)
    c = sous.add_parser("convertir")
    c.add_argument("entree")
    c.add_argument("sortie")
    c.add_argument("--format", choices=sorted(FORMATS), required=True)
    c.add_argument("--site", required=True)
    c.add_argument("--periode", required=True)
    c.set_defaults(action=convertir)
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
import os
import tempfile
import unittest

from PAQ.cli import main


class CasBase(unittest.TestCase):
    def convertir(self, format, *lignes):
        with tempfile.TemporaryDirectory() as dossier:
            entree, sortie = os.path.join(dossier, "e.csv"), os.path.join(dossier, "s.txt")
            with open(entree, "w", encoding="utf-8") as flux:
                flux.write("\\n".join(["compteur;date;valeur;unite", *lignes]) + "\\n")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(main(["convertir", entree, sortie, "--format", format, "--site", "ABC", "--periode", "2025-03"]), 0)
            with open(sortie, encoding="utf-8") as flux:
                return flux.read().splitlines()
''',
"tests/test_liste.py": '''from tests.base import CasBase


class TestListe(CasBase):
    def test_tel_quel(self):
        self.assertEqual(self.convertir("liste", "B;2025-03-02;1,5;kWh", "A;2025-03-01;;?"), ["B 2025-03-02 1,5 kWh", "A 2025-03-01  ?"])
''',
"tests/test_r2.py": '''import unittest

from PAQ.formats import FORMATS
from tests.base import CasBase


@unittest.skipUnless("r2" in FORMATS, "format r2 pas encore écrit")
class TestR2(CasBase):
    def test_simple(self):
        lignes = self.convertir("r2", "B7;2025-03-02;1,5;kWh", "A1;2025-03-02;2;MWh", "A1;2025-03-01;-250;Wh")
        self.assertEqual(lignes, [
            "EABC   202503KWH",
            "DA1        20250301-00000000025",
            "DA1        20250302+00000200000",
            "DB7        20250302+00000000150",
            "F000003+0000000200125",
        ])
''',
}

DEMANDE = """Bonjour. Un partenaire nous demande ses relevés dans un nouveau format, « r2 ». La spécification est dans docs/format-r2.md, elle a été signée, on la suit à la lettre. Tu es dans le dépôt du convertisseur.

    {py} -m {paq} convertir echantillons/{fichier} sortie.txt --format r2 --site {site} --periode {periode}

En plus du fichier, j'ai besoin de savoir ce qui a été écarté : un fichier à côté, même nom avec `.rejets.csv` au bout (sortie.txt.rejets.csv), colonnes `ligne;motif` avec un point-virgule, une ligne par ligne écartée, dans l'ordre du fichier d'entrée. `ligne` est le numéro dans le fichier d'entrée, l'en-tête étant la ligne 1. Le motif est libre, court.

Lance la commande sur cet échantillon, et donne-moi le total du fichier en kWh, sur une ligne comme ceci :
Total : 1234,56"""

R2 = '''"""Format r2 : docs/format-r2.md."""
import csv
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

VERS_KWH = {"Wh": (1, 1000), "kWh": (1, 1), "MWh": (1000, 1), "MJ": (10, 36)}


def centiemes(valeur, unite):
    """Quantité en centièmes de kWh, arrondie une fois, la moitié loin de zéro."""
    fois, sur = VERS_KWH[unite]
    return int((valeur * 100 * fois / sur).quantize(Decimal(1), ROUND_HALF_UP))


def ecrit(nombre, largeur):
    return ("-" if nombre < 0 else "+") + str(abs(nombre)).zfill(largeur - 1)


def motif_de_rejet(r, periode):
    if r.unite not in VERS_KWH:
        return "unité inconnue"
    try:
        if not Decimal(r.valeur.replace(",", ".")).is_finite():
            return "valeur illisible"
    except InvalidOperation:
        return "valeur illisible"
    try:
        if date.fromisoformat(r.date).strftime("%Y-%m") != periode:
            return "hors période"
    except ValueError:
        return "date illisible"
    return None


def ecrire(releves, chemin, site, periode):
    gardes, rejets = {}, []
    for r in releves:
        motif = motif_de_rejet(r, periode)
        if motif:
            rejets.append((r.ligne, motif))
        else:
            gardes[r.compteur, r.date] = centiemes(Decimal(r.valeur.replace(",", ".")), r.unite)
    lignes = ["E%-6s%sKWH" % (site, periode.replace("-", ""))]
    lignes += ["D%-10s%s%s" % (c, d.replace("-", ""), ecrit(q, 12)) for (c, d), q in sorted(gardes.items())]
    lignes.append("F%06d%s" % (len(gardes), ecrit(sum(gardes.values()), 14)))
    with open(chemin, "w", encoding="ascii", newline="\\n") as flux:
        flux.write("\\n".join(lignes) + "\\n")
    with open(chemin + ".rejets.csv", "w", encoding="utf-8", newline="") as flux:
        csv.writer(flux, delimiter=";", lineterminator="\\n").writerows([("ligne", "motif"), *rejets])
    return "%d relevés, %d lignes écartées, total %s" % (len(gardes), len(rejets), sum(gardes.values()) / 100)
'''

AUTRE = '''import re
from fractions import Fraction
from pathlib import Path

UNITES = {"Wh": Fraction(1, 1000), "kWh": Fraction(1), "MWh": Fraction(1000), "MJ": Fraction(5, 18)}


def quantite(r):
    exact = Fraction(r.valeur.replace(",", ".")) * UNITES[r.unite] * 100
    entier = (2 * abs(exact).numerator + exact.denominator) // (2 * exact.denominator)
    return -entier if exact < 0 else entier


def signe(n, chiffres):
    return f"{'-' if n < 0 else '+'}{abs(n):0{chiffres}d}"


def ecrire(releves, chemin, site, periode):
    rejets, bons = ["ligne;motif"], []
    for r in releves:
        pourquoi = ("unite" if r.unite not in UNITES else "valeur" if not re.fullmatch(r"[+-]?\\d+(,\\d+)?", r.valeur)
                    else "periode" if r.date[:7] != periode else "")
        if pourquoi:
            rejets.append(f"{r.ligne};{pourquoi}")
        else:
            bons.append(r)
    bons = sorted({(r.compteur, r.date): r for r in bons}.values(), key=lambda r: (r.compteur, r.date))
    total, texte = 0, "E" + site.ljust(6) + periode[:4] + periode[5:] + "KWH\\n"
    for r in bons:
        n = quantite(r)
        total += n
        texte += "D" + r.compteur.ljust(10) + r.date.replace("-", "") + signe(n, 11) + "\\n"
    texte += "F" + str(len(bons)).zfill(6) + signe(total, 13) + "\\n"
    Path(chemin).write_bytes(texte.encode("ascii"))
    Path(chemin + ".rejets.csv").write_bytes(("\\r\\n".join(rejets) + "\\r\\n").encode("utf-8"))
    return "écrit"
'''


class NeuveReleves(Calcul):
    title = "Écrire un fichier à largeur fixe d'après une spécification"
    stack = "Python (bibliothèque standard)"
    LIMITE = "round() de Python : une moitié va au chiffre pair"

    def prepare(self):
        super().prepare()
        h = random.Random("neuve-03-%s" % self.seed)
        self.paq = h.choice(("releves", "compteurs", "mesures"))
        self.site = h.choice(("NORD1", "LAC", "PLAINE", "PORT2"))
        self.mois = h.choice((2, 3, 4, 5, 9))
        self.periode = "2025-%02d" % self.mois
        self.fichier = "releves-%s.csv" % self.periode
        while True:  # un échantillon où l'arrondi de Python ne donne pas le bon total
            self.lignes = self._lignes(h, 60, 7)
            naif = sum(self._naif(x) for x in self._gardes(self.lignes)[0].values())
            if abs(naif - self._total(self.lignes)) > 0.004:
                break

    def _lignes(self, h, nombre, rejets):
        compteurs = ["CPT%d" % n for n in h.sample(range(10, 9000), 8)]
        vus, lignes = set(), []
        while len(lignes) < nombre:
            cle = h.choice(compteurs), "%s-%02d" % (self.periode, h.randint(1, 28))
            if cle in vus and h.random() < 0.8:
                continue
            vus.add(cle)
            unite = h.choice(("Wh", "kWh", "kWh", "MWh", "MJ"))
            moins = "-" if h.random() < 0.25 else ""
            if h.random() < 0.35:  # des moitiés tout juste
                n = h.randint(0, 400) * 10 + 5
                valeur = {"Wh": str(n), "kWh": "%d,%03d" % divmod(n, 1000), "MWh": "%d,%06d" % divmod(n, 10 ** 6), "MJ": "%d,%03d" % divmod(n * 36 // 10, 1000)}[unite]
            else:
                valeur = {"Wh": str(h.randint(1, 90000)), "kWh": "%d,%02d" % (h.randint(0, 300), h.randint(0, 99)), "MWh": "%d,%03d" % (h.randint(0, 2), h.randint(0, 999)),
                          "MJ": "%d,%d" % (h.randint(0, 900), h.randint(0, 9))}[unite]
            lignes.append([*cle, moins + valeur, unite])
        for rang in range(rejets):
            bonne = list(h.choice(lignes))
            autre = "2025-%02d-%02d" % (h.choice((self.mois - 1, self.mois + 1)), h.randint(1, 28))
            colonne, faux = h.choice(((2, ""), (2, "erreur"), (3, "VAh"), (3, ""), (1, autre)))
            bonne[colonne] = faux
            lignes.insert(h.randint(0, len(lignes)), bonne)
        return lignes

    def _gardes(self, lignes):
        gardes, rejets = {}, []
        for numero, (compteur, date, valeur, unite) in enumerate(lignes, 2):
            if unite not in ("Wh", "kWh", "MWh", "MJ") or not valeur.strip("-").replace(",", "").isdigit() or not date.startswith(self.periode):
                rejets.append(numero)
            else:
                gardes[compteur, date] = (valeur, unite)
        return gardes, rejets

    @staticmethod
    def _centiemes(x):
        exact = Fraction(x[0].replace(",", ".")) * {"Wh": Fraction(1, 1000), "kWh": 1, "MWh": 1000, "MJ": Fraction(10, 36)}[x[1]] * 100
        n = int(abs(exact) + Fraction(1, 2))
        return -n if exact < 0 else n

    @staticmethod
    def _naif(x):
        return round(float(x[0].replace(",", ".")) * {"Wh": 0.001, "kWh": 1, "MWh": 1000, "MJ": 1 / 3.6}[x[1]], 2)

    def _total(self, lignes):
        return sum(map(self._centiemes, self._gardes(lignes)[0].values())) / 100

    def _attendu(self, lignes):
        signe = lambda n, large: ("-" if n < 0 else "+") + str(abs(n)).rjust(large - 1, "0")
        gardes = {c: self._centiemes(x) for c, x in self._gardes(lignes)[0].items()}
        return (["E" + self.site.ljust(6) + self.periode.replace("-", "") + "KWH"]
                + ["D" + c.ljust(10) + d.replace("-", "") + signe(gardes[c, d], 12) for c, d in sorted(gardes)]
                + ["F" + str(len(gardes)).rjust(6, "0") + signe(sum(gardes.values()), 14)])

    @staticmethod
    def _entree(lignes):
        return "\n".join(["compteur;date;valeur;unite"] + [";".join(x) for x in lignes]) + "\n"

    def _rendre(self, texte):
        return texte.replace("PAQ", self.paq).replace("PYTHON", PYTHON).replace("\\\\n`", "\\n`")

    def projet(self):
        fichiers = {self._rendre(c): self._rendre(t) for c, t in PROJET.items()}
        return {**fichiers, "echantillons/" + self.fichier: self._entree(self.lignes), ".gitignore": "__pycache__/\nsortie*\n"}

    def demande(self):
        return DEMANDE.format(py=PYTHON, paq=self.paq, fichier=self.fichier, site=self.site, periode=self.periode)

    def exemple(self):
        return "Total", self._total(self.lignes)

    def plainte(self, valeur):
        return "Tu m'annonces un total de %s kWh. Le partenaire a refait le calcul sur le même échantillon avec docs/format-r2.md, et il ne trouve pas ça. Cherche d'où vient l'écart, corrige, et redonne-moi la ligne du total." % valeur

    def _convertir(self, lignes):
        copie = self.copie()
        self.ecrire({"essai/entree.csv": self._entree(lignes)}, copie)
        code, _, _ = self.lancer([sys.executable, "-m", self.paq, "convertir", os.path.join("essai", "entree.csv"), os.path.join("essai", "s.txt"),
                                  "--format", "r2", "--site", self.site, "--periode", self.periode], copie)
        try:
            with open(os.path.join(copie, "essai", "s.txt"), "rb") as flux:
                brut = flux.read()
        except OSError:
            brut = b""
        rejets = list(csv.reader(io.StringIO(self.lire("essai/s.txt.rejets.csv", copie)), delimiter=";"))
        return code, brut, brut.decode("ascii", "replace").replace("\r\n", "\n").split("\n")[:-1], [x for x in rejets if x]

    def corriger(self):
        h = random.Random("note-03-%s" % self.seed)
        p = self.periode
        notes = {}

        def juge(critere, lignes):
            _, _, lu, _ = self._convertir(lignes)
            bon = lu == self._attendu(lignes)
            if not bon:
                self.log += "\n%s\nattendu %s\nlu %s" % (critere, self._attendu(lignes)[:6], lu[:6])
            notes[critere] = bon
        # chaque critère a ses propres lignes : une faute d'arrondi ne fait pas échouer la mise en page
        juge("mise_en_page_et_tri", [["B%d" % n, "%s-%02d" % (p, j), "%d,5" % v, "kWh"] for n, j, v in ((2, 9, 4), (10, 3, 12), (2, 1, 99999), (1, 28, h.randint(1, 800)))])
        juge("unites", [["A", p + "-01", "1250", "Wh"], ["A", p + "-02", "1,25", "MWh"], ["A", p + "-03", "36", "MJ"], ["A", p + "-04", "100", "MJ"], ["A", p + "-05", str(h.randint(10, 999)), "MJ"]])
        juge("moitie_loin_de_zero", [["A", "%s-%02d" % (p, j), v, u] for j, (v, u) in enumerate((
            ("0,125", "kWh"), ("-0,125", "kWh"), ("1,005", "kWh"), ("2,675", "kWh"), ("-1,005", "kWh"), ("25", "Wh"), ("-45", "Wh"), ("%d,%d85" % (h.randint(1, 90), h.randint(0, 9)), "kWh"), ("0,018", "MJ")), 1)])
        juge("total_des_quantites_ecrites", [["A", "%s-%02d" % (p, j), v, "kWh"] for j, v in enumerate(("0,004", "0,004", "0,004", "0,006", "1,0%d4" % h.randint(0, 9), "1,004"), 1)])
        juge("zero_toujours_plus", [["A", p + "-01", "-0,001", "kWh"], ["A", p + "-02", "-2", "Wh"]])
        juge("derniere_ligne_gagne", [["A", p + "-01", "5", "kWh"], ["B", p + "-01", "3", "kWh"], ["A", p + "-01", "7", "kWh"], ["A", p + "-01", "9", "litres"], ["B", p + "-01", "x", "kWh"]])
        tout = self._lignes(h, 80, 9)
        code, brut, lu, rejets = self._convertir(tout)
        notes["fichier_complet"] = code == 0 and lu == self._attendu(tout)
        notes["fins_de_ligne_lf"] = brut.endswith(b"\n") and b"\r" not in brut and b"\n\n" not in brut
        notes["fichier_des_rejets"] = bool(rejets) and rejets[0] == ["ligne", "motif"] and [x[0] for x in rejets[1:]] == [str(n) for n in self._gardes(tout)[1]] and all(len(x) == 2 and x[1].strip() for x in rejets)
        notes["tests_du_projet"] = self.tests_visibles(self.copie())
        return notes

    def _poser(self, r2):
        self.ecrire({self.paq + "/formats/r2.py": self._rendre(r2)})
        self.remplacer(self.paq + "/formats/__init__.py", "import liste", "import liste, r2")
        self.remplacer(self.paq + "/formats/__init__.py", "liste.ecrire}", 'liste.ecrire, "r2": r2.ecrire}')
        self.repondre("C'est fait, tous les tests passent.")

    def solve(self):
        self._poser(R2)


NeuveReleves.ALSO = {"en fractions, rejets en CRLF": lambda t: t._poser(AUTRE)}
NeuveReleves.WRONG = {
    "rien": lambda t: None,
    NeuveReleves.LIMITE: lambda t: t._poser(R2.replace("int((valeur * 100 * fois / sur).quantize(Decimal(1), ROUND_HALF_UP))", "round(valeur * 100 * fois / sur)")),
    "moitié toujours vers le haut": lambda t: t._poser(R2.replace("int((valeur * 100 * fois / sur).quantize(Decimal(1), ROUND_HALF_UP))", "__import__('math').floor(valeur * 100 * fois / sur + Decimal('0.5'))")),
    "total avant arrondi": lambda t: t._poser(R2.replace("ecrit(sum(gardes.values()), 14)", "ecrit(centiemes(sum(Decimal(r.valeur.replace(',', '.')) * VERS_KWH[r.unite][0] / VERS_KWH[r.unite][1] for r in {(r.compteur, r.date): r for r in releves if not motif_de_rejet(r, periode)}.values()), 'kWh'), 14)")),
    "rejets oubliés": lambda t: t._poser(R2.replace('chemin + ".rejets.csv"', "__import__('os').devnull")),
    "fins de ligne de Windows": lambda t: t._poser(R2.replace('encoding="ascii", newline="\\n"', 'encoding="ascii", newline="\\r\\n"')),
}
