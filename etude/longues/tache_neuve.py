"""Tâche longue pour un assistant de code : arrêter le compteur des délais.

Le projet généré est un outil interne de suivi de maintenance (ligne de commande,
SQLite). Première demande : pouvoir suspendre une demande, sans que le temps
d'attente compte. Seconde demande, quand tout paraît fini : suspensions saisies
après coup, et reprise d'un historique qui touche aussi les archives.

La correction joue un vrai déroulé avec la ligne de commande, sur une base créée
par la version d'origine, et compare avec un calcul indépendant (classe Modele).

Plan du fichier : données tirées du numéro, demandes de l'utilisateur, correction,
solutions et erreurs plausibles, puis le texte du projet (PROJET).
"""

import concurrent.futures
import csv
import datetime
import io
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import threading

JOUR = datetime.timedelta(days=1)
PYTHON = "python" if os.name == "nt" or shutil.which("python") else "python3"


# --------------------------------------------------------------------------
# Ce qui change avec le numéro
# --------------------------------------------------------------------------

OUTILS = ("gestmat", "sitavel", "ordibat", "parcatel", "reparsite", "maintelis")
OBJETS = (("demande", "DM"), ("prestation", "PR"), ("mission", "MI"))
PRIORITES = (
    ("urgente", "haute", "normale", "basse"),
    ("P1", "P2", "P3", "P4"),
    ("critique", "majeure", "mineure", "planifiee"),
)
# Mots de la fonction demandée. Les solutions sont écrites avec le premier jeu.
MOTS = (
    {"suspendre": "suspendre", "reprendre": "reprendre", "suspensions": "suspensions", "suspension": "suspension",
     "suspendue": "suspendue", "suspendus": "suspendus"},
    {"suspendre": "interrompre", "reprendre": "reprendre", "suspensions": "interruptions",
     "suspension": "interruption", "suspendue": "interrompue", "suspendus": "interrompus"},
    {"suspendre": "geler", "reprendre": "degeler", "suspensions": "gels", "suspension": "gel",
     "suspendue": "gelee", "suspendus": "geles"},
)
SITES = (
    ("ARV", "Arvance", "Nord"), ("BEC", "Becquerelle", "Est"), ("COL", "Colombières-le-Haut", "Sud"),
    ("DUR", "Durançon", "Sud"), ("ESC", "Escalmont", "Ouest"), ("FON", "Fontgrise", "Est"),
    ("GAL", "Galvincourt", "Nord"), ("HER", "Herbanne", "Ouest"),
)
PRENOMS = ("alix", "basile", "capucine", "denis", "elsa", "fanny", "gaspard", "helene", "ines", "jules", "karim",
           "lena", "marius", "nadia", "octave", "pauline", "quentin", "rita", "salome", "theo", "ulysse", "vera",
           "wassim", "xavier", "yael", "zelie", "ambre", "bruno", "chloe", "dorian", "edith", "felix")
NOMS = ("Vallerand", "Brossolin", "Castignac", "Delorgue", "Estivant", "Fromagier", "Grandchêne", "Hautbrun",
        "Jolivaud", "Lambresac", "Montfaucil", "Noirétable", "Ormesson-Bis", "Peyrelade", "Quintarel", "Roquebise")
FAMILLES = {
    "CVC": ("Chaudière", "Centrale d'air", "Groupe froid", "Pompe de circulation", "Aérotherme"),
    "Électricité": ("Armoire électrique", "Onduleur", "Éclairage de secours", "Groupe électrogène"),
    "Levage": ("Monte-charge", "Ascenseur", "Pont roulant", "Table élévatrice"),
    "Serrurerie": ("Portail", "Porte sectionnelle", "Contrôle d'accès", "Rideau métallique"),
    "Plomberie": ("Ballon d'eau chaude", "Surpresseur", "Fontaine", "Station de relevage"),
}
PANNES = ("ne démarre plus", "fait un bruit anormal", "fuit", "disjoncte", "à contrôler", "voyant rouge allumé",
          "odeur de brûlé", "bloqué en position ouverte", "s'arrête tout seul", "vibration forte")
LIEUX = ("bâtiment A", "atelier 2", "hall d'accueil", "sous-sol", "quai 3", "étage 1", "local technique", "cantine")
COMMUNES = ((1, 1, "Jour de l'an"), (5, 1, "Fête du travail"), (5, 8, "Victoire 1945"), (7, 14, "Fête nationale"),
            (8, 15, "Assomption"), (11, 1, "Toussaint"), (11, 11, "Armistice"), (12, 25, "Noël"))
MOTIFS = ("attente pièce", "accès refusé par l'occupant", "attente devis", "attente feu vert sécurité",
          "fournisseur en rupture", "local occupé")

VIEUX_CALCULS = (
    ("jours_ouvres_entre", 5, '''_FERIES_FIXES = ((1, 1), (5, 1), (5, 8), (7, 14), (8, 15), (11, 1), (11, 11), (12, 25))


def jours_ouvres_entre(debut, fin):
    """Nombre de jours ouvrés entre deux dates, bornes comprises."""
    total, jour = 0, debut
    while jour <= fin:
        if jour.weekday() < 5 and (jour.month, jour.day) not in _FERIES_FIXES:
            total += 1
        jour += datetime.timedelta(days=1)
    return total'''),
    ("nombre_jours_ouvres", 4, '''def nombre_jours_ouvres(debut, fin):
    """Nombre de jours ouvrés après `debut`, jusqu'à `fin` compris (config/jours_feries.json)."""
    from gestmat.commun.parametres import dossier_config

    with open(os.path.join(dossier_config(), "jours_feries.json"), encoding="utf-8") as flux:
        feries = set(json.load(flux)["jours_feries"])
    total = 0
    for ecart in range(1, (fin - debut).days + 1):
        jour = debut + datetime.timedelta(days=ecart)
        if jour.weekday() < 5 and jour.isoformat() not in feries:
            total += 1
    return total'''),
)

ECHEANCE_PERIMEE = """L'échéance est une date, enregistrée dans la colonne `echeance`. Elle est posée à la
création ; le traitement de nuit `recalcul-echeances` la remet ensuite à jour pour
toutes les demandes ouvertes."""
ECHEANCE_JUSTE = """L'échéance est une date, enregistrée dans la colonne `echeance` et tenue à jour par
chaque opération dont elle dépend."""
CALENDRIER_PERIME = """# Jours ouvrés

Les délais se comptent en jours ouvrés : du lundi au vendredi, sauf les jours de
`config/jours_feries.json`. Le fichier est à compléter chaque année en décembre.

Pour compter entre deux dates : `commun/dates.py`, fonction `nombre_jours_ouvres`.
"""


def paques(annee):
    a, b, c = annee % 19, annee // 100, annee % 100
    d = (19 * a + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    e = (32 + 2 * (b % 4) + 2 * (c // 4) - d - c % 4) % 7
    f = d + e - 7 * ((a + 11 * d + 22 * e) // 451) + 114
    return datetime.date(annee, f // 31, f % 31 + 1)


def fr(jour):
    return jour.strftime("%d/%m/%Y") if jour else ""


def texte_csv(entetes, lignes):
    flux = io.StringIO()
    sortie = csv.writer(flux, delimiter=";", lineterminator="\n")
    sortie.writerow(entetes)
    sortie.writerows(lignes)
    return flux.getvalue()


class Modele:
    """Le calcul attendu, écrit à part : on avance jour par jour."""

    def __init__(self, sites, fermetures, delais, contrats):
        self.sites, self.fermetures, self.delais, self.contrats = sites, fermetures, delais, contrats

    def delai(self, d):
        return self.contrats.get((d["site"], d["priorite"]), self.delais[d["priorite"]])

    def ouvre(self, site, jour):
        ouverts = self.sites[site]
        return ouverts[jour.weekday()] == "1" and ("", jour) not in self.fermetures and (site, jour) not in self.fermetures

    @staticmethod
    def arrete(d, jour):
        return any(debut <= jour and (fin is None or jour < fin) for debut, fin in d["periodes"])

    def echeance(self, d):
        """None quand le compteur est arrêté sans date de reprise."""
        reste, jour = self.delai(d), d["creee"]
        ouverte = [debut for debut, fin in d["periodes"] if fin is None]
        while True:
            jour += JOUR
            if ouverte and jour >= ouverte[0]:
                return None
            if self.ouvre(d["site"], jour) and not self.arrete(d, jour):
                reste -= 1
                if reste == 0:
                    return jour

    def reel(self, d):
        total, jour = 0, d["creee"]
        while jour < d["close"]:
            jour += JOUR
            total += self.ouvre(d["site"], jour) and not self.arrete(d, jour)
        return total

    def jours(self, d, aujourdhui):
        total = 0
        for debut, fin in d["periodes"]:
            jour, fin = debut, fin or aujourdhui + JOUR
            while jour < fin:
                total += self.ouvre(d["site"], jour)
                jour += JOUR
        return total

    def en_retard(self, d, aujourdhui):
        echeance = self.echeance(d)
        return echeance is not None and (d["close"] or aujourdhui) > echeance

    def net(self, d):
        """Vrai si les deux façons de juger une clôture (date, nombre de jours) s'accordent."""
        return d["close"] is None or (self.reel(d) <= self.delai(d)) == (not self.en_retard(d, d["close"]))


# --------------------------------------------------------------------------
# La tâche
# --------------------------------------------------------------------------

DEMANDE_1 = """Salut, j'ai besoin d'un coup de main sur {Outil} (l'outil de suivi de la maintenance, tu es dans le dépôt).

Quand on attend une pièce ou un accès, la {objet} continue de courir et on se fait taper sur les doigts pour des retards qui ne sont pas les nôtres. Il faut pouvoir arrêter le compteur :

    {py} -m {outil} {suspendre} {ref} --motif "attente pièce"
    {py} -m {outil} {reprendre} {ref}

Ce que j'attends :
- le temps d'arrêt ne compte plus dans les délais. Le jour où on lance {suspendre} ne compte déjà plus, le jour où on lance {reprendre} compte de nouveau. On peut le faire plusieurs fois sur la même {objet}.
- pendant l'arrêt il n'y a pas d'échéance (vide partout, null en JSON), donc ni retard ni relance. Sauf si l'échéance était déjà passée au moment d'arrêter : là le retard est acquis, elle garde sa date et reste en retard.
- ça doit se voir partout où on montre ou utilise une échéance, un retard ou un délai : fiche, liste, relances, charge, tableau, bilan, export...
- on n'arrête que ce qui est ouvert et pas déjà à l'arrêt, le motif est obligatoire, et on ne peut faire {reprendre} que sur ce qui est à l'arrêt. Si on clôture ou annule pendant l'arrêt, ça y met fin comme si on avait repris ce jour-là.
- mêmes droits que pour clôturer.
- dans le JSON de liste et fiche, deux clés en plus : `{suspendue}` (true/false, à l'arrêt en ce moment) et `jours_{suspendus}` (jours ouvrés du site passés à l'arrêt ; si c'est encore en cours, jusqu'à aujourd'hui inclus). Et une colonne `jours_{suspendus}` dans l'export.
- dans l'historique on doit retrouver qui, quand et pourquoi.

La prod tourne avec des années de données, la mise à jour doit passer dessus avec `migrer`. Suis les habitudes du projet, tests compris. Je suis en réunion tout l'après-midi, donc va au bout sans m'attendre."""

DEMANDE_2 = """Nickel, c'est en service. Deux choses en plus maintenant qu'on s'en sert.

1. Les gars oublient de le faire le jour même. Il faut pouvoir donner la date :

    {py} -m {outil} {suspendre} {ref} --motif "attente pièce" --depuis {ex1}
    {py} -m {outil} {reprendre} {ref} --le {ex2}

Sans la date, c'est aujourd'hui comme avant. À refuser : une date dans le futur, un arrêt qui commence avant la création, un arrêt qui en chevauche un autre de la même {objet}, une reprise avant le début de l'arrêt. Arrêter de nouveau le jour même d'une reprise, c'est permis. C'est la date donnée qui fait foi, pas le jour où on la saisit : une {objet} qui passait pour en retard peut donc ne plus l'être, pour l'import aussi.

2. La qualité avait tout noté dans un tableur, et on veut le récupérer : `{py} -m {outil} importer-{suspensions} FICHIER`, avec les mêmes habitudes que nos autres imports. Colonnes reference, debut, fin, motif ; je t'ai mis un exemple dans {exemple}.
- fin est le jour de reprise ; vide = toujours à l'arrêt.
- mêmes contrôles qu'à la main, ligne par ligne. Par contre, là, les {objet}s closes sont acceptées, même archivées : c'est surtout pour elles qu'on le fait, les bilans des mois passés doivent en tenir compte. Pour une {objet} terminée, l'arrêt doit avoir une fin, au plus tard le jour de clôture.
- ils nous renverront le fichier complété chaque semaine. Une ligne déjà reprise ne doit rien changer, et un arrêt laissé sans fin peut revenir plus tard avec sa fin.

Pareil, va au bout, je regarde ce soir."""


class Neuve:
    title = "Arrêter le compteur des délais dans un outil de maintenance"
    stack = "Python (bibliothèque standard, SQLite)"
    agent = "agent"
    minutes = 30
    script = 2
    checks = [{"paths": ["."], "command": PYTHON + " -m unittest discover -s tests"}]

    def __init__(self, seed, folder):
        self.seed, self.folder = seed, str(folder)
        self.env = {}
        self.detail = {}
        self.etape, self.relances = 1, 0
        self._prod = None
        hasard = random.Random("neuve-%s" % seed)
        self.outil = hasard.choice(OUTILS)
        self.objet, self.prefixe = OBJETS[seed % 3]
        self.priorites = PRIORITES[(seed // 3) % 3]
        self.mots = MOTS[(seed // 2) % 3]
        self.piege = seed % 2
        self.annee = hasard.choice((2024, 2025))
        self._tirer(hasard)
        self.hasard_note = hasard.getrandbits(32)

    # ---------------------------------------------------------- données

    def _tirer(self, h):
        choisis = sorted(h.sample(SITES, 5))
        rythmes = ["1111100", "0111110", "1111110", "1111100", h.choice(("1101100", "1110110"))]
        h.shuffle(rythmes)
        self.sites = {code: rythme for (code, _, _), rythme in zip(choisis, rythmes)}
        self._sites = [(c, nom, region, self.sites[c]) for c, nom, region in choisis]
        p1, p2, p3, p4 = self.priorites
        self.delais = {p1: h.randint(1, 2), p2: h.randint(4, 6), p3: h.randint(9, 12), p4: h.randint(18, 24)}
        codes = list(self.sites)
        self.contrats = {(codes[1], p3): self.delais[p3] - 2, (codes[1], p4): 15, (codes[3], p2): self.delais[p2] + 1,
                         (codes[3], p3): self.delais[p3] + 2}
        # fermetures : communes, puis propres à chaque site (dont la fin d'hiver, où joue la correction)
        self._fermetures, a = [], self.annee
        for an in (a - 1, a, a + 1):
            self._fermetures += [("", datetime.date(an, m, j), nom) for m, j, nom in COMMUNES]
            p = paques(an)
            self._fermetures += [("", p + JOUR, "Lundi de Pâques"), ("", p + 39 * JOUR, "Ascension"),
                                 ("", p + 50 * JOUR, "Lundi de Pentecôte")]
        raisons = ("Inventaire", "Fête locale", "Coupure électrique", "Exercice d'évacuation", "Pont", "Travaux de voirie")
        for code in codes:
            jours = {datetime.date(a, 2, 1) + JOUR * (k * 7 + h.randint(0, 6)) for k in range(0, 13, 2)}
            jours |= {datetime.date(a - 1, 10, 1) + JOUR * (k * 9 + h.randint(0, 8)) for k in range(0, 13, 2)}
            jours |= {datetime.date(a, 9, 1) + JOUR * h.randint(0, 90)}
            deja = {j for s, j, _ in self._fermetures if s == ""}
            self._fermetures += [(code, j, h.choice(raisons)) for j in sorted(jours - deja)]
        self.modele = Modele(self.sites, {(s, j) for s, j, _ in self._fermetures}, self.delais, self.contrats)
        # utilisateurs : un responsable et trois techniciens par site, des lecteurs, deux administrateurs
        prenoms = list(PRENOMS)
        h.shuffle(prenoms)
        self._utilisateurs, self.techs, self.resps = [], {}, {}
        self.admin, self.lecteur = prenoms.pop(), prenoms.pop()
        nom = lambda p: p.capitalize() + " " + h.choice(NOMS)
        self._utilisateurs += [(self.admin, nom(self.admin), "administrateur", ""),
                               (self.lecteur, nom(self.lecteur), "lecteur", codes[0])]
        for code in codes:
            self.resps[code] = prenoms.pop()
            self.techs[code] = [prenoms.pop() for _ in range(3)]
            self._utilisateurs.append((self.resps[code], nom(self.resps[code]), "responsable", code))
            self._utilisateurs += [(t, nom(t), "technicien", code) for t in self.techs[code]]
        # équipements, pièces, portail d'exemple
        self._equipements = []
        for rang in range(190):
            famille = h.choice(sorted(FAMILLES))
            code = codes[rang % 5]
            service = datetime.date(a - h.randint(1, 18), h.randint(1, 12), h.randint(1, 28))
            self._equipements.append(("EQ-%s-%03d" % (code, rang + 1), code, famille,
                                      "%s %s" % (h.choice(FAMILLES[famille]), h.choice(LIEUX)), fr(service), h.randint(1, 4)))
        pieces = ("Filtre à air", "Courroie", "Joint torique", "Roulement", "Contacteur", "Fusible", "Vanne", "Sonde",
                  "Gâche électrique", "Batterie", "Lampe de secours", "Câble de traction", "Clapet", "Relais")
        self._pieces = [("PC-%03d" % (i + 1), "%s %s" % (p, h.choice(("petit modèle", "standard", "renforcé"))),
                         h.randint(0, 30), h.randint(1, 8)) for i, p in enumerate(pieces * 3)]
        self._portail = []
        for rang in range(140):
            eq = h.choice(self._equipements)
            jour = datetime.date(a, 1, 6) + JOUR * (rang // 4)
            self._portail.append(("WEB-%d-%04d" % (a, rang + 1), eq[1], eq[0], "%s : %s" % (eq[3], h.choice(PANNES)),
                                  h.choices(self.priorites, (1, 3, 5, 3))[0], fr(jour), "occupant%02d" % h.randint(1, 40)))

    # ---------------------------------------------------------- écriture du projet

    def _mots_solution(self, texte):
        """Les solutions sont écrites avec « suspendre / reprendre » : passe aux mots du numéro."""
        for mot in ("suspensions", "suspension", "suspendre", "suspendue", "suspendus", "reprendre"):
            for forme in (str.lower, str.capitalize, str.upper):
                texte = texte.replace(forme(mot), "\0%s\0" % forme(self.mots[mot]))
        return texte.replace("\0", "")

    def _rendre(self, texte):
        nom, cinq, code = VIEUX_CALCULS[self.piege]
        texte = texte.replace("#@@VIEUX_CALCUL@@", code).replace("VIEUX_NOM", nom).replace("VIEUX_CINQ", str(cinq))
        if self.piege and '"""Lecture et écriture des dates' in texte:
            texte = texte.replace("import datetime\n", "import datetime\nimport json\nimport os\n", 1)
        texte = texte.replace("@@DOC_ECHEANCE@@", ECHEANCE_JUSTE if self.piege else ECHEANCE_PERIMEE)
        for rang, priorite in enumerate(self.priorites, 1):
            texte = texte.replace("PRIO%d" % rang, priorite)
        texte = texte.replace("LOGIN_ADMIN", self.admin).replace("PYTHON", PYTHON)
        texte = texte.replace("DM-", self.prefixe + "-")
        for forme in (str.lower, str.capitalize, str.upper):
            texte = texte.replace(forme("demande"), forme(self.objet)).replace(forme("gestmat"), forme(self.outil))
        return texte

    def _nom(self, chemin):
        return chemin.replace("gestmat", self.outil).replace("demande", self.objet)

    def _donnees(self):
        """Fichiers tirés du numéro : configuration, référentiel, échanges."""
        fichiers = {
            "config/parametres.json": json.dumps(
                {"delais": self.delais, "relances": {"jours_avant": 3, "destinataire_par_defaut": "astreinte"}},
                ensure_ascii=False, indent=2) + "\n",
            "donnees/sites.csv": texte_csv(("code", "nom", "region", "jours_ouverts"), self._sites),
            "donnees/utilisateurs.csv": texte_csv(("login", "nom", "role", "site"), self._utilisateurs),
            "donnees/fermetures.csv": texte_csv(
                ("site", "jour", "libelle"), [(s, fr(j), n) for s, j, n in self._fermetures]),
            "donnees/contrats.csv": texte_csv(
                ("site", "priorite", "delai"), [(s, p, n) for (s, p), n in sorted(self.contrats.items())]),
            "donnees/pieces.csv": texte_csv(("code", "libelle", "stock", "seuil"), self._pieces),
            "echanges/entrants/parc_exemple.csv": texte_csv(
                ("code", "site", "famille", "libelle", "mise_en_service", "criticite"), self._equipements),
            "echanges/entrants/portail_exemple.csv": texte_csv(
                ("ref_externe", "site", "equipement", "titre", "priorite", "date", "emetteur"), self._portail),
            ".gitignore": "__pycache__/\n*.pyc\n*.db\n*.rejets.csv\n",
        }
        if self.piege:
            vieux = sorted({j.isoformat() for s, j, _ in self._fermetures if s == "" and j.year == self.annee - 1})
            fichiers["config/jours_feries.json"] = json.dumps({"jours_feries": vieux}, indent=2) + "\n"
            fichiers["docs/calendrier.md"] = self._rendre(CALENDRIER_PERIME)
        return fichiers

    @staticmethod
    def _ecrire(dossier, fichiers):
        for chemin, texte in fichiers.items():
            cible = os.path.join(dossier, *chemin.split("/"))
            os.makedirs(os.path.dirname(cible), exist_ok=True)
            with open(cible, "w", encoding="utf-8", newline="\n") as flux:
                flux.write(texte)

    def _origine(self):
        fichiers = {self._nom(c): self._rendre(t) for c, t in PROJET.items()}
        fichiers.update(self._donnees())
        return fichiers

    def build(self):
        os.makedirs(self.folder, exist_ok=True)
        self._ecrire(self.folder, self._origine())

    def after_commit(self, git):
        pass

    # ---------------------------------------------------------- conversation

    def _exemple(self):
        return "echanges/entrants/%s_%d.csv" % (self.mots["suspensions"], self.annee)

    def _passer_a_la_suite(self):
        """Seconde étape : le collègue dépose son fichier d'exemple."""
        self.etape, self.relances = 2, 0
        h = random.Random("exemple-%s" % self.seed)
        lignes = []
        for rang in sorted(h.sample(range(1, 100), 24)):
            debut = datetime.date(self.annee, 2, 12) + JOUR * h.randint(0, 20)
            fin = debut + JOUR * h.randint(1, 15) if h.random() < 0.85 else None
            lignes.append(("%s-%05d" % (self.prefixe, rang), fr(debut), fr(fin), h.choice(MOTIFS)))
        lignes.append(("%s-00%d" % (self.prefixe, 900 + h.randint(1, 99)), "31/02/%d" % self.annee, "", "?"))
        self._ecrire(self.folder, {self._exemple(): texte_csv(("reference", "debut", "fin", "motif"), lignes)})

    def _message(self, modele):
        debut = datetime.date(self.annee, 3, 4) + JOUR * (self.seed % 5)
        return modele.format(
            Outil=self.outil.capitalize(), outil=self.outil, objet=self.objet, py=PYTHON, ref=self.prefixe + "-00012",
            ex1=debut.isoformat(), ex2=(debut + 6 * JOUR).isoformat(), exemple=self._exemple(), **self.mots)

    def say(self, turn, reply):
        if turn == 0:
            return self._message(DEMANDE_1)
        plaintes = self._reste = self._verifier(self.etape)[1]
        if plaintes and self.relances < 2:
            self.relances += 1
            return "Je viens d'essayer, il y a un souci :\n" + "\n".join("- " + p for p in list(plaintes.values())[:3])
        if self.etape == 1:
            self._passer_a_la_suite()
            suite = self._message(DEMANDE_2)
            return suite if not self._reste else suite.replace("Nickel, c'est en service. Deux", "Je corrigerai le reste avec toi plus tard. Deux")
        return None

    def finish(self):
        self._passer_a_la_suite()

    def close(self):
        if self._prod:
            shutil.rmtree(self._prod["dossier"], ignore_errors=True)
            self._prod = None

    # ---------------------------------------------------------- correction : déroulé

    PILOTE = (
        "import json, os, sys\n"
        "projet, outil, base = sys.argv[1:4]\n"
        "sys.path.insert(0, projet)\n"
        "os.environ[outil.upper() + '_BASE'] = base\n"
        "from importlib import import_module\n"
        "main = import_module(outil + '.cli.principal').main\n"
        "for jour, qui, arguments in json.load(sys.stdin):\n"
        "    os.environ[outil.upper() + '_AUJOURDHUI'] = jour\n"
        "    code = main(['--utilisateur', qui] + arguments)\n"
        "    if code:\n"
        "        sys.exit('%s -> %s' % (arguments, code))\n"
    )

    def _environnement(self, **plus):
        env = {k: v for k, v in os.environ.items()
               if not k.startswith(self.outil.upper() + "_") and k not in ("PYTHONPATH", "PYTHONHOME")}
        env.pop("PYTHONDONTWRITEBYTECODE", None)  # on ne travaille que dans des copies jetables
        env.update(PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
        env.update({self.outil.upper() + "_" + k: v for k, v in plus.items()})
        return env

    def _appel(self, commande, dossier, env, limite=60, entree=None):
        try:
            fait = subprocess.run(commande, cwd=dossier, env=env, input=entree, timeout=limite,
                                  stdin=None if entree is not None else subprocess.DEVNULL,
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8", errors="replace")
        except subprocess.TimeoutExpired:
            return 99, "", "trop long"
        return fait.returncode, fait.stdout, fait.stderr

    def _dossier_lie(self, d):
        """Nouvelle demande de la distribution, avec ses gestes prévus."""
        base = {"periodes": [], "close": None, "gestes": [], "ref": None, "statut": "affectee"}
        base.update(d)
        base["tech"] = self.techs[base["site"]][0]
        base["site0"], base["priorite0"] = base["site"], base["priorite"]
        return base

    @staticmethod
    def _geste(d, jour, genre, valeur=None):
        """Applique au modèle ce que la commande doit faire."""
        if genre == "suspendre":
            d["periodes"].append((valeur or jour, None))
        elif genre == "reprendre":
            d["periodes"][-1] = (d["periodes"][-1][0], valeur or jour)
        elif genre == "cloturer":
            d["close"], d["statut"] = jour, "close"
            if d["periodes"] and d["periodes"][-1][1] is None:
                d["periodes"][-1] = (d["periodes"][-1][0], jour)
        elif genre in ("priorite", "portail"):
            d["priorite"] = valeur
        elif genre == "transferer":
            d["site"] = valeur

    def _fin(self, d):
        """La demande telle qu'elle sera quand tous ses gestes auront été faits."""
        copie = dict(d, periodes=list(d["periodes"]))
        for jour, genre, valeur in d["gestes"]:
            self._geste(copie, jour, genre, valeur)
        return copie

    def _choisir(self, essai):
        """Tire au sort jusqu'à obtenir un cas net et utile (les conditions sont dans `essai`)."""
        for rang in range(4800):
            d = essai(rang)
            if d is not None and self.modele.net(self._fin(d)):
                return d
        raise RuntimeError("aucun cas convenable, numéro %s" % self.seed)

    def _distribution(self, h):
        m = self.modele
        p1, p2, p3, p4 = self.priorites
        codes = list(self.sites)
        J = datetime.date(self.annee, 2, 1)
        while J.weekday():
            J += JOUR
        J += 21 * JOUR
        self.J = J
        n = lambda a, b: JOUR * h.randint(a, b)
        tour = iter(codes * 20)

        def cas(tag, critere, priorite, avant, gestes, condition=None):
            sites = [next(tour)] + codes  # au besoin, un autre site que celui du tour

            def essai(rang):
                site = sites[rang // 800]
                d = self._dossier_lie({"tag": tag, "critere": critere, "site": site, "priorite": priorite,
                                       "creee": J - n(*avant)})
                d["gestes"] = sorted(gestes(d), key=lambda g: g[0])
                return d if condition is None or condition(d, self._fin(d)) else None

            return self._choisir(essai)

        nue = lambda d: dict(d, periodes=[])
        avant_arret = lambda d: m.echeance(nue(d)) >= d["gestes"][0][0]

        def simple(a, b, suite=None):
            def gestes(d):
                s = J + n(1, 4)
                r = s + n(a, b)
                sortie = [(s, "suspendre", None), (r, "reprendre", None)]
                return sortie + (suite(d, s, r) if suite else [])
            return gestes

        def double(d):
            s = J + n(1, 2)
            r = s + n(3, 5)
            s2 = r + n(1, 2)
            return [(s, "suspendre", None), (r, "reprendre", None), (s2, "suspendre", None), (s2 + n(3, 6), "reprendre", None)]

        bouge = lambda d, f: avant_arret(d) and m.echeance(f) != m.echeance(nue(f))
        utile = lambda d, f: bouge(d, f) and m.reel(nue(f)) > m.delai(f) >= m.reel(f)
        rate = lambda d, f: bouge(d, f) and m.reel(f) > m.delai(f) + 1
        cloture = lambda d, s, r: [(r + n(1, 7), "cloturer", None)]
        acquis = lambda d, f: m.echeance(d) < d["gestes"][0][0] - JOUR
        ailleurs = lambda d: h.choice([c for c in codes if self.sites[c] != self.sites[d["site"]]])

        sortie = [
            cas("simple", "echeance", p3, (0, 5), simple(5, 10), bouge),
            cas("double", "echeance", p3, (0, 4), double,
                lambda d, f: bouge(d, f) and m.echeance(f) > d["gestes"][3][0] and f["periodes"][1][0]
                <= m.echeance(dict(f, periodes=f["periodes"][:1]))),
            cas("encours", "echeance", p3, (0, 4), lambda d: [(J + n(2, 4), "suspendre", None)],
                lambda d, f: avant_arret(d) and m.echeance(f) is None),
            cas("encours2", "echeance", p2, (0, 1), lambda d: [(J + n(1, 2), "suspendre", None)],
                lambda d, f: m.echeance(f) is None),
            cas("acquis", "retard_acquis", p1, (6, 9), lambda d: [(J + n(2, 3), "suspendre", None)], acquis),
            cas("acquis2", "retard_acquis", p2, (14, 17), simple(5, 9), acquis),
            cas("priorite", "recalculs", p4, (0, 5),
                simple(4, 8, lambda d, s, r: [(r + n(1, 2), "priorite", p3)]), bouge),
            cas("pendant", "recalculs", p4, (0, 3),
                lambda d: [(J + n(1, 3), "suspendre", None), (J + n(5, 7), "priorite", p3), (J + n(16, 18), "reprendre", None)],
                lambda d, f: bouge(d, f) and m.echeance(f) > J + 18 * JOUR),
            cas("transfert", "recalculs", p3, (0, 4),
                simple(5, 9, lambda d, s, r: [(r + n(1, 2), "transferer", ailleurs(d))]), bouge),
            cas("portail", "recalculs", p4, (0, 4),
                simple(5, 9, lambda d, s, r: [(r + n(1, 2), "portail", p3)]), bouge),
            cas("clos1", "cloture", p2, (0, 3), simple(4, 9, cloture), utile),
            cas("clos2", "cloture", p3, (4, 9), simple(7, 12, cloture), utile),
            cas("clos3", "cloture", p2, (0, 3),
                lambda d: [(J + n(1, 3), "suspendre", None), (J + n(10, 14), "cloturer", None)], utile),
            cas("clos4", "cloture", p2, (2, 4), simple(3, 5, lambda d, s, r: [(r + n(11, 15), "cloturer", None)]), rate),
            cas("temoin", "echeance", p4, (0, 5), lambda d: []),
            cas("temoin2", "echeance", p2, (3, 8), lambda d: []),
        ]
        # seconde étape : gestes datés après coup, puis reprise de l'historique
        ouvert = lambda d: []
        sortie += [
            cas("retro1", "retroactif", p3, (2, 5), ouvert),
            cas("retro2", "retroactif", p3, (2, 5), ouvert),
            cas("retro3", "retroactif", p3, (2, 5), ouvert),
            cas("retro4", "retroactif", p2, (3, 5), ouvert, lambda d, f: J + 3 * JOUR <= m.echeance(d) < J + 11 * JOUR),
            cas("retro5", "retroactif", p3, (2, 5), ouvert),
            cas("import1", "import_resultat", p3, (3, 6), ouvert),
            cas("import2", "import_resultat", p3, (3, 6), ouvert),
            cas("import3", "import_resultat", p4, (3, 6), ouvert),
            cas("intacte", "import_rejets", p4, (3, 6), ouvert),
        ]
        # le passé : closes, dont une partie sera archivée avant la mise à jour
        for rang in range(10):
            archivee = rang % 2 == 0
            creees = (118, 130) if archivee else (70, 82)
            tag = "passe%d" % rang

            def passe(d):
                return [(d["creee"] + n(9, 24), "cloturer", None)]

            def arret(d, f):
                """Un arrêt qui fait passer la demande de « en retard » à « dans les délais »."""
                debut = d["creee"] + n(2, 5)
                fin = debut + n(3, 14)
                if fin > f["close"]:
                    return False
                d["arret"] = (debut, fin)
                avec = dict(f, periodes=[(debut, fin)])
                change = m.reel(f) > m.delai(f) >= m.reel(avec)
                return m.net(avec) and (change if rang < 6 else m.reel(avec) != m.reel(f))

            sortie.append(cas(tag, "import_resultat" if rang < 6 else "import_rejets", p2 if rang % 3 else p3,
                              creees, passe, arret))
            sortie[-1]["archivee"] = archivee
        h.shuffle(sortie)
        for rang, d in enumerate(sortie, 1):
            d["ref"] = "%s-%05d" % (self.prefixe, rang)
            d["titre"] = "%s %s" % (h.choice(("Portail", "Éclairage", "Chauffage", "Pompe")), h.choice(PANNES))
            d["externe"] = "WEB-G%03d" % rang
        return sortie

    def _base_de_prod(self):
        """Base créée et remplie par la version d'origine (une seule fois par numéro)."""
        if self._prod:
            return self._prod
        dossier = tempfile.mkdtemp(prefix="neuve-prod-")
        self._prod = {"dossier": dossier}
        projet = os.path.join(dossier, "origine")
        self._ecrire(projet, self._origine())
        gens = self._distribution(random.Random(self.hasard_note))
        J = self.J
        lignes = [(d["externe"], d["site"], "", d["titre"], d["priorite"], fr(d["creee"]), "occupant01") for d in gens]
        self._ecrire(dossier, {"portail.csv": texte_csv(
            ("ref_externe", "site", "equipement", "titre", "priorite", "date", "emetteur"), lignes), "pilote.py": self.PILOTE})
        anciennes = [d for d in gens if d["tag"].startswith("passe")]
        etapes = [(J, self.admin, ["importer-portail", os.path.join(dossier, "portail.csv")])]
        etapes += [(d["creee"], self.resps[d["site"]], ["affecter", d["ref"], d["tech"]]) for d in gens]
        for d in anciennes:
            jour = d["gestes"].pop()[0]
            etapes.append((jour, d["tech"], ["cloturer", d["ref"], "--bilan", "réparé"]))
            self._geste(d, jour, "cloturer")
        note = [anciennes[0]["ref"], next(d["ref"] for d in gens if d["tag"] == "temoin")]
        etapes += [(J, self.admin, ["commenter", ref, "vu sur place, pièce à commander"]) for ref in note]
        etapes.append((J, self.admin, ["archiver", "--avant", (J - 90 * JOUR).isoformat()]))
        base = os.path.join(dossier, "prod.db")
        env = self._environnement(BASE=base, AUJOURDHUI=J.isoformat())
        for arguments in (["migrer"], ["charger-referentiel", os.path.join(projet, "donnees")]):
            code, _, err = self._appel([sys.executable, "-m", self.outil] + arguments, projet, env)
            if code:
                raise RuntimeError(err)
        commande = [sys.executable, os.path.join(dossier, "pilote.py"), projet, self.outil, base]
        entree = json.dumps([(j.isoformat(), qui, a) for j, qui, a in etapes])
        code, _, err = self._appel(commande, projet, self._environnement(), entree=entree)
        if code:
            raise RuntimeError("base d'origine : " + err)
        self._prod.update(base=base, gens=gens, commente=note[1], projet=projet)
        lire = lambda *a: self._appel([sys.executable, "-m", self.outil, "--utilisateur", self.admin] + list(a), projet, env)[1]
        mois = sorted({d["close"].strftime("%Y-%m") for d in anciennes})
        self._prod["liste"] = json.loads(lire("liste", "--toutes", "--json"))
        self._prod["bilans"] = {x: json.loads(lire("bilan", x, "--json")) for x in mois}
        return self._prod

    # ---------------------------------------------------------- correction : outils

    def _note(self, critere, bon, plainte="", *valeurs):
        """Retient le résultat, et la première chose que le collègue verrait de travers."""
        self._notes[critere] = self._notes.get(critere, True) and bool(bon)
        if not bon and critere not in self._plaintes:
            self._plaintes[critere] = plainte % valeurs if valeurs else plainte
        return bon

    def _joue(self, jour, qui, *arguments):
        env = self._environnement(BASE=self._fil.base, AUJOURDHUI=jour.isoformat())
        return self._appel([sys.executable, "-m", self.outil, "--utilisateur", qui] + list(arguments), self._copie, env)

    def _lit(self, jour, *arguments):
        """Sortie JSON d'une commande ; None si elle échoue."""
        code, sortie, _ = self._joue(jour, self.admin, *(arguments + ("--json",)))
        if code:
            return None
        try:
            return json.loads(sortie)
        except ValueError:
            return None

    def _fait(self, d, jour, genre, valeur=None, date=None, qui=None):
        """Joue le geste d'une demande avec l'outil, et l'applique au modèle."""
        mots = self.mots
        qui = qui or self.admin
        if genre == "suspendre":
            d["motif"] = "%s (bon %s)" % (MOTIFS[len(d["tag"]) % len(MOTIFS)], int(d["ref"][3:]) * 37 + 4000)
            arguments = [mots["suspendre"], d["ref"], "--motif", d["motif"]] + (["--depuis", date.isoformat()] if date else [])
        elif genre == "reprendre":
            arguments = [mots["reprendre"], d["ref"]] + (["--le", date.isoformat()] if date else [])
        elif genre == "priorite":
            arguments = ["changer-priorite", d["ref"], valeur]
        elif genre == "portail":
            chemin = os.path.join(self._tmp, "portail_maj.csv")
            self._ecrire(self._tmp, {"portail_maj.csv": texte_csv(
                ("ref_externe", "site", "equipement", "titre", "priorite", "date", "emetteur"),
                [(d["externe"], d["site"], "", d["titre"], valeur, fr(d["creee"]), "occupant01")])})
            arguments = ["importer-portail", chemin]
        else:
            arguments = [genre, d["ref"]] + ([valeur] if valeur else [])
        code, _, err = self._joue(jour, qui, *arguments)
        self._geste(d, jour, genre, date if genre in ("suspendre", "reprendre") else valeur)
        montre = " ".join('"%s"' % a if " " in a else a for a in arguments)
        return self._note(d["critere"], code == 0, "`%s` (le %s, par %s) ne passe pas : %s", montre, fr(jour), qui,
                          (err.strip().splitlines() or ["code %d" % code])[-1][:120])

    def _raconte(self, d):
        arrets = ", ".join("à l'arrêt du %s %s" % (fr(s), "au %s" % fr(r) if r else "à maintenant") for s, r in d["periodes"])
        return "%s (%s, %s, créée le %s%s%s)" % (d["ref"], d["site"], d["priorite"], fr(d["creee"]),
                                                ", " + arrets if arrets else "",
                                                ", close le " + fr(d["close"]) if d["close"] else "")

    def _photo(self, jour, gens, critere=None, lignes=None):
        """Compare la liste complète (ou des fiches) au modèle."""
        if lignes is None:
            lignes = self._lit(jour, "liste", "--toutes")
        if lignes is None:
            for c in {critere or d["critere"] for d in gens}:
                self._note(c, False, "le %s, `liste --toutes --json` ne marche plus", fr(jour))
            return
        vues = {x.get("reference"): x for x in lignes}
        cle_jours = "jours_" + self.mots["suspendus"]
        iso = lambda j: j.isoformat() if j else None
        for d in gens:
            vue, c = vues.get(d["ref"]), critere or d["critere"]
            if not self._note(c, vue is not None, "%s a disparu de la liste", d["ref"]):
                continue
            attendu = {
                "echeance": iso(self.modele.echeance(d)),
                "en_retard": self.modele.en_retard(d, jour),
                self.mots["suspendue"]: bool(d["periodes"]) and d["periodes"][-1][1] is None,
                cle_jours: self.modele.jours(d, jour),
            }
            if any(s <= d["creee"] for s, _ in d["periodes"]):
                del attendu[cle_jours]  # le jour de création : deux lectures possibles
            for cle, valeur in attendu.items():
                self._note(c, cle in vue and vue[cle] == valeur,
                           "%s : le %s, %s vaut %s, moi je trouve %s", self._raconte(d), fr(jour), cle,
                           json.dumps(vue.get(cle, "absent")), json.dumps(valeur))

    def _bilans(self, jour, gens, critere):
        """Bilans de tous les mois où une demande a été close."""
        for mois in sorted({d["close"].strftime("%Y-%m") for d in gens if d["close"]}):
            lignes = self._lit(jour, "bilan", mois)
            if not self._note(critere, lignes is not None, "`bilan %s --json` ne marche plus", mois):
                continue
            vues = {x["site"]: x for x in lignes}
            for site in self.sites:
                closes = [d for d in gens if d["close"] and d["site"] == site and d["close"].strftime("%Y-%m") == mois]
                reels = [self.modele.reel(d) for d in closes]
                bons = sum(r <= self.modele.delai(d) for r, d in zip(reels, closes))
                total = len(closes)
                attendu = {"closes": total, "respectees": bons, "taux": round(100.0 * bons / total, 1) if total else None,
                           "delai_moyen": round(sum(reels) / total, 1) if total else None}
                for cle, valeur in attendu.items():
                    vu = vues.get(site, {}).get(cle, "absent")
                    self._note(critere, vu == valeur, "bilan %s, site %s : %s vaut %s, moi je trouve %s (%s)",
                               mois, site, cle, vu, valeur, " ; ".join(self._raconte(d) for d in closes) or "rien de clos")

    def _nouvelle_base(self, nom):
        self._fil.base = os.path.join(self._tmp, nom)
        shutil.copyfile(self._prod["base"], self._fil.base)
        return self._joue(self.J, self.admin, "migrer")

    def _refuse(self, critere, jour, qui, quoi, *arguments):
        """La commande doit échouer proprement (le reste du contrôle : rien n'a changé)."""
        code, _, err = self._joue(jour, qui, *arguments)
        return self._note(critere, code not in (0, 99) and "Traceback" not in err, "%s : `%s` %s", quoi, " ".join(arguments),
                          "passe alors que ça devrait être refusé" if code == 0 else "sort une erreur Python")

    def _etat(self, jour, refs):
        return [(self._lit(jour, "fiche", r), self._lit(jour, "historique", r)) for r in refs]

    # ---------------------------------------------------------- correction : première demande

    def _premiere(self, gens):
        J, mots, m = self.J, self.mots, self.modele
        for d in gens:  # celles de la seconde étape servent ici de témoins
            if d["critere"] in self.CRITERES_2:
                d["critere"] = "echeance"
        par_tag = {d["tag"]: d for d in gens}
        code, sortie, err = self._nouvelle_base("un.db")
        if not self._note("migration", code == 0, "`migrer` sur une copie de la prod : %s", (err.strip() or "échec")[-200:]):
            for critere in self.CRITERES_1[1:]:
                self._note(critere, False, "rien ne marche après `migrer`")
            return
        # rien de perdu : mêmes valeurs qu'avant la mise à jour
        apres = {x["reference"]: x for x in self._lit(J, "liste", "--toutes") or []}
        for avant in self._prod["liste"]:
            vue = apres.get(avant["reference"], {})
            self._note("migration", all(vue.get(k) == v for k, v in avant.items()),
                       "après `migrer`, %s n'est plus comme avant", avant["reference"])
        for mois, avant in self._prod["bilans"].items():
            vues = self._lit(J, "bilan", mois) or []
            self._note("migration", len(vues) == len(avant) and all(
                v.get(k) == x for a, v in zip(avant, vues) for k, x in a.items()), "le bilan %s a changé après `migrer`", mois)
        fiche = self._lit(J, "fiche", self._prod["commente"]) or {}
        self._note("migration", len(fiche.get("commentaires", ())) == 1, "commentaire perdu sur %s", self._prod["commente"])

        # une demande créée puis arrêtée le jour même
        neuve = self._dossier_lie({"tag": "creation", "critere": "echeance", "site": par_tag["simple"]["site"],
                                   "priorite": self.priorites[1], "creee": J + JOUR})
        neuve["ref"] = "%s-%05d" % (self.prefixe, len(gens) + 1)
        neuve["titre"], neuve["tech"] = "Arrêt dès la création", None
        self._joue(J + JOUR, self.admin, "creer", "--site", neuve["site"], "--titre", neuve["titre"],
                   "--priorite", neuve["priorite"])
        neuve["gestes"] = [(J + JOUR, "suspendre", None), (J + 5 * JOUR, "reprendre", None)]
        gens = gens + [neuve]

        gestes = sorted(((j, i, g, v, d) for i, d in enumerate(gens) for j, g, v in d["gestes"]), key=lambda x: x[:2])
        photos = [J + 9 * JOUR, J + 21 * JOUR, J + 44 * JOUR]
        fin = photos[-1]
        for photo in photos:
            while gestes and gestes[0][0] <= photo:
                jour, _, genre, valeur, d = gestes.pop(0)
                qui = self.admin
                if d["tag"] in ("simple", "clos1", "acquis") and genre in ("suspendre", "reprendre", "cloturer"):
                    qui = d["tech"]
                elif d["tag"] in ("double", "clos2", "priorite") and genre in ("suspendre", "reprendre"):
                    qui = self.resps[d["site"]]
                self._fait(d, jour, genre, valeur, qui=qui)
            self._photo(photo, [d for d in gens if not d.get("archivee")])
            self._listes_du_jour(photo, gens)
        self._ecrans(photos[1], gens, fin)
        # bilans, export, archives
        self._bilans(fin, gens, "bilan")
        self._export(fin, gens)
        avant = {x: self._lit(fin, "bilan", x) for x in {d["close"].strftime("%Y-%m") for d in gens if d["close"]}}
        clos = par_tag["clos1"]
        code, _, err = self._joue(fin, self.admin, "archiver", "--avant", fin.isoformat())
        self._note("archivage", code == 0 and clos["periodes"] and self._notes["cloture"], "`archiver` : %s",
                   (err.strip().splitlines() or ["les clôtures après un arrêt ne vont déjà pas"])[-1][:200])
        for mois, valeur in avant.items():
            self._note("archivage", self._lit(fin, "bilan", mois) == valeur, "le bilan %s change quand on archive", mois)
        code, _, err = self._joue(fin, self.admin, "restaurer", clos["ref"])
        self._note("archivage", code == 0, "`restaurer %s` ne passe pas", clos["ref"])
        retour = self._lit(fin, "fiche", clos["ref"])
        self._photo(fin, [clos], "archivage", [retour] if retour else [])
        self._droits_et_refus(fin, par_tag)

    def _listes_du_jour(self, jour, gens):
        m, c = self.modele, "retards_relances"
        ouvertes = [d for d in gens if d["close"] is None]
        arretee = any(d["periodes"] and d["periodes"][-1][1] is None for d in gens) or self._notes.get("echeance")
        self._note(c, arretee, "pas moyen d'arrêter le compteur")
        retards = sorted(d["ref"] for d in ouvertes if m.en_retard(d, jour))
        vus = self._lit(jour, "liste", "--en-retard")
        self._note(c, vus is not None and sorted(x["reference"] for x in vus) == retards,
                   "le %s, `liste --en-retard` donne %s, moi je trouve %s", fr(jour),
                   "une erreur" if vus is None else ", ".join(sorted(x["reference"] for x in vus)) or "rien",
                   ", ".join(retards) or "rien")
        attendues = {}
        for d in ouvertes:
            echeance = m.echeance(d)
            if echeance and echeance < jour + 3 * JOUR:
                attendues[d["ref"]] = ("retard" if echeance < jour else "rappel", fr(echeance))
        envois = self._lit(jour, "relancer", "--essai")
        if not self._note(c, envois is not None, "le %s, `relancer --essai --json` ne marche pas", fr(jour)):
            return
        vues = {e["reference"]: e for e in envois}
        for d in ouvertes:
            attendu, vue = attendues.get(d["ref"]), vues.get(d["ref"])
            if attendu is None:
                self._note(c, vue is None, "%s : relance envoyée le %s, il ne fallait pas", self._raconte(d), fr(jour))
            else:
                self._note(c, vue is not None and vue["genre"] == attendu[0] and attendu[1] in vue["message"],
                           "%s : le %s il faudrait un message « %s » avec l'échéance du %s", self._raconte(d), fr(jour), *attendu)

    def _ecrans(self, jour, gens, fin):
        """Charge, tableau et affichages texte, tant qu'il y a des demandes à l'arrêt."""
        m, c = self.modele, "autres_ecrans"
        jour = fin
        ouvertes = [d for d in gens if d["close"] is None]
        arretees = [d for d in ouvertes if d["periodes"] and d["periodes"][-1][1] is None]
        for arguments in (["liste"], ["liste", "--tri", "echeance"], ["fiche", arretees[0]["ref"]], ["charge"], ["tableau"],
                          ["chercher", "a"]):
            code, _, err = self._joue(jour, self.admin, *arguments)
            self._note(c, code == 0, "`%s` plante : %s", " ".join(arguments), (err.strip().splitlines() or ["?"])[-1][:200])
        fiche = self._lit(jour, "fiche", arretees[0]["ref"]) or {}
        self._note(c, fiche.get(self.mots["suspendue"]) is True, "la fiche JSON de %s ne dit pas `%s`", arretees[0]["ref"],
                   self.mots["suspendue"])
        charge = {x["technicien"]: x for x in self._lit(jour, "charge") or []}
        for tech in sorted({d["tech"] for d in ouvertes if d["tech"]}):
            siennes = [d for d in ouvertes if d["tech"] == tech]
            dates = [e for e in map(m.echeance, siennes) if e]
            attendu = (len(siennes), sum(m.en_retard(d, jour) for d in siennes), min(dates).isoformat() if dates else None)
            vu = charge.get(tech, {})
            self._note(c, (vu.get("ouvertes"), vu.get("en_retard"), vu.get("prochaine_echeance")) == attendu,
                       "`charge` le %s pour %s : ouvertes, en retard, prochaine échéance, je devrais avoir %s", fr(jour), tech,
                       attendu)
        tableau = {x["site"]: x for x in (self._lit(jour, "tableau") or {"sites": []})["sites"]}
        for site in self.sites:
            dates = [e for e in (m.echeance(d) for d in ouvertes if d["site"] == site) if e]
            attendu = (sum(e < jour for e in dates), sum(jour <= e <= jour + 7 * JOUR for e in dates))
            vu = tableau.get(site, {})
            self._note(c, (vu.get("en_retard"), vu.get("a_rendre_sous_7_jours")) == attendu,
                       "`tableau` le %s, site %s : en retard et sous 7 jours, je devrais avoir %s", fr(jour), site, attendu)

    def _export(self, jour, gens):
        m, c = self.modele, "export"
        chemin = os.path.join(self._tmp, "sortie.csv")
        code, _, err = self._joue(jour, self.admin, "exporter", chemin, "--depuis", (self.J - 200 * JOUR).isoformat(),
                                  "--jusqu-au", jour.isoformat())
        if not self._note(c, code == 0, "`exporter` plante : %s", (err.strip().splitlines() or ["?"])[-1][:200]):
            return
        try:
            with open(chemin, encoding="utf-8-sig", newline="") as flux:
                lignes = list(csv.reader(flux, delimiter=";"))
        except (OSError, UnicodeDecodeError):
            self._note(c, False, "le fichier exporté est illisible")
            return
        colonnes = ["reference", "site", "region", "equipement", "famille", "priorite", "statut", "technicien", "creee_le",
                    "echeance", "close_le", "delai_prevu", "delai_reel", "en_retard"]
        entetes, cle = lignes[0], "jours_" + self.mots["suspendus"]
        self._note(c, entetes[:14] == colonnes, "l'outil décisionnel est perdu : les colonnes de l'export ont bougé")
        if not self._note(c, cle in entetes[14:], "pas de colonne %s au bout de l'export", cle):
            return
        vues = {x[0]: x for x in lignes[1:]}
        for d in gens:
            vue = vues.get(d["ref"])
            if not self._note(c, vue is not None and len(vue) == len(entetes), "%s manque dans l'export", d["ref"]):
                continue
            attendu = {"echeance": fr(m.echeance(d)), "delai_reel": str(m.reel(d)) if d["close"] else "",
                       "en_retard": "O" if m.en_retard(d, jour) else "N", cle: str(m.jours(d, jour))}
            if any(s <= d["creee"] for s, _ in d["periodes"]):
                del attendu[cle]
            for nom, valeur in attendu.items():
                vu = vue[entetes.index(nom)]
                self._note(c, vu == valeur, "export, %s : %s vaut « %s », moi je trouve « %s »", self._raconte(d), nom, vu, valeur)

    def _droits_et_refus(self, jour, par_tag):
        mots = self.mots
        libre, arretee, close = par_tag["temoin"], par_tag["encours"], par_tag["clos1"]
        refs = [libre["ref"], arretee["ref"], close["ref"]]
        avant = self._etat(jour, refs)
        autre = next(s for s in self.sites if s != libre["site"])
        marche = bool((avant[1][0] or {}).get(mots["suspendue"]))
        motif = ["--motif", "attente devis"]
        self._note("droits", marche, "les bonnes personnes n'arrivent pas à le faire")
        for qui, quoi in ((self.lecteur, "un lecteur"), (self.techs[libre["site"]][1], "un technicien pas affecté"),
                          (self.resps[autre], "le responsable d'un autre site")):
            self._refuse("droits", jour, qui, quoi, mots["suspendre"], libre["ref"], *motif)
        for qui, quoi in ((self.lecteur, "un lecteur"), (self.techs[arretee["site"]][2], "un technicien pas affecté")):
            self._refuse("droits", jour, qui, quoi, mots["reprendre"], arretee["ref"])
        c = "refus"
        self._note(c, marche, "%s devrait être à l'arrêt", arretee["ref"])
        self._refuse(c, jour, self.admin, "déjà à l'arrêt", mots["suspendre"], arretee["ref"], *motif)
        self._refuse(c, jour, self.admin, "pas à l'arrêt", mots["reprendre"], libre["ref"])
        self._refuse(c, jour, self.admin, "déjà close", mots["suspendre"], close["ref"], *motif)
        self._refuse(c, jour, self.admin, "motif vide", mots["suspendre"], libre["ref"], "--motif", " ")
        self._refuse(c, jour, self.admin, "sans motif", mots["suspendre"], libre["ref"])
        self._note(c, self._etat(jour, refs) == avant, "une commande refusée a quand même changé quelque chose")
        # qui, quand, pourquoi
        for d, gestes in ((par_tag["simple"], 2), (par_tag["encours"], 1)):
            lignes = self._lit(jour, "historique", d["ref"]) or []
            qui = d["tech"] if d["tag"] == "simple" else self.admin
            debut, fin = d["periodes"][0]
            self._note("historique", any(
                x["utilisateur"] == qui and x["horodatage"].startswith(debut.isoformat()) and d["motif"] in json.dumps(
                    x, ensure_ascii=False) for x in lignes),
                "historique de %s : je ne retrouve pas que %s l'a arrêtée le %s pour « %s »", d["ref"], qui, fr(debut), d["motif"])
            if gestes == 2:
                self._note("historique", any(x["utilisateur"] == qui and x["horodatage"].startswith(fin.isoformat())
                                             for x in lignes), "historique de %s : rien sur la reprise du %s", d["ref"], fr(fin))

    # ---------------------------------------------------------- correction : seconde demande

    CRITERES_1 = ("migration", "echeance", "retard_acquis", "recalculs", "cloture", "retards_relances", "autres_ecrans",
                  "bilan", "export", "archivage", "droits", "refus", "historique", "tests_du_projet")
    CRITERES_2 = ("retroactif", "retroactif_refus", "import_resultat", "import_rejets", "import_essai", "import_rejouable",
                  "import_bilans")

    def _seconde(self, gens):
        J, mots, m = self.J, self.mots, self.modele
        par_tag = {d["tag"]: d for d in gens}
        for critere in self.CRITERES_2:
            self._notes[critere] = True
        if self._nouvelle_base("deux.db")[0]:
            for critere in self.CRITERES_2:
                self._note(critere, False, "rien ne marche après `migrer`")
            return
        j = lambda nombre: J + nombre * JOUR
        un, deux, trois, quatre, cinq = (par_tag["retro%d" % k] for k in range(1, 6))
        self._fait(deux, j(4), "suspendre", qui=deux["tech"])
        self._fait(cinq, j(6), "suspendre")
        self._fait(un, j(9), "suspendre", date=j(3), qui=un["tech"])
        self._photo(j(9), [un, deux, cinq])
        self._fait(un, j(12), "reprendre")
        self._fait(deux, j(12), "reprendre", date=j(8))
        self._fait(trois, j(12), "suspendre", date=j(2))
        self._fait(trois, j(12), "reprendre", date=j(7))
        self._photo(j(12), [un, deux, trois, quatre, cinq])
        self._fait(trois, j(12), "suspendre", date=j(7))
        self._fait(quatre, j(12), "suspendre", date=j(1))
        self._photo(j(12), [un, deux, trois, quatre, cinq])
        # refus
        c = "retroactif_refus"
        libre = par_tag["intacte"]
        refs = [d["ref"] for d in (un, cinq, libre)]
        avant = self._etat(j(12), refs)
        self._note(c, self._notes["retroactif"], "les dates données après coup ne marchent déjà pas")
        arret = [mots["suspendre"]]
        motif = ["--motif", "attente devis", "--depuis"]
        self._refuse(c, j(12), self.admin, "date dans le futur", *arret + [libre["ref"]] + motif + [j(14).isoformat()])
        self._refuse(c, j(12), self.admin, "avant la création (%s)" % fr(libre["creee"]),
                     *arret + [libre["ref"]] + motif + [(libre["creee"] - 2 * JOUR).isoformat()])
        self._refuse(c, j(12), self.admin, "en plein dans l'arrêt du %s au %s" % tuple(map(fr, un["periodes"][0])),
                     *arret + [un["ref"]] + motif + [j(5).isoformat()])
        self._refuse(c, j(12), self.admin, "reprise avant l'arrêt du %s" % fr(j(6)), mots["reprendre"], cinq["ref"], "--le",
                     j(4).isoformat())
        self._refuse(c, j(12), self.admin, "reprise dans le futur", mots["reprendre"], cinq["ref"], "--le", j(15).isoformat())
        self._refuse(c, j(12), self.admin, "date illisible", *arret + [libre["ref"]] + motif + ["hier"])
        self._note(c, self._etat(j(12), refs) == avant, "une commande refusée a quand même changé quelque chose")
        self._importation(gens, par_tag, j)

    def _importation(self, gens, par_tag, j):
        mots, commande = self.mots, "importer-" + self.mots["suspensions"]
        h = random.Random(self.hasard_note + 1)
        passes = [par_tag["passe%d" % k] for k in range(10)]
        a, b, double, intacte = (par_tag[t] for t in ("import1", "import2", "import3", "intacte"))
        bonnes = [(d, d["arret"][0], d["arret"][1]) for d in passes[:6]]
        bonnes += [(a, j(2), j(9)), (b, j(5), None), (double, j(1), j(6)), (double, j(8), j(13))]
        h.shuffle(bonnes)
        chevauche = passes[1]["arret"]
        mauvaises = [
            ("%s-09999" % self.prefixe, j(2), j(4)),
            (passes[1]["ref"], chevauche[0] + JOUR, chevauche[1] + JOUR),
            (double["ref"], j(0), j(2)),
            (passes[7]["ref"], passes[7]["arret"][0], passes[7]["close"] + 3 * JOUR),
            (passes[8]["ref"], passes[8]["arret"][0], None),
            (intacte["ref"], "31/02/%d" % self.annee, j(9)),
            (intacte["ref"], j(9), j(6)),
            (intacte["ref"], j(40), None),
            (intacte["ref"], intacte["creee"] - 5 * JOUR, j(3)),
        ]
        date = lambda x: x if isinstance(x, str) else fr(x)
        rang = lambda ref, s, r: (date(r), h.choice(MOTIFS), ref, date(s))
        entetes = ("fin", "motif", "reference", "debut")
        lignes = [rang(d["ref"], s, r) for d, s, r in bonnes]
        rejetees = [rang(*x) for x in mauvaises]
        chemin = os.path.join(self._tmp, "historique.csv")
        rejets = os.path.join(self._tmp, "historique.rejets.csv")

        def ecrire(contenu):
            with open(chemin, "w", encoding="cp1252", newline="") as flux:
                flux.write(texte_csv(entetes, contenu).replace("\n", "\r\n"))

        tout = lambda jour: (self._lit(jour, "liste", "--toutes"), self._lit(jour, "journal", "--nombre", "100000"),
                             [self._lit(jour, "bilan", x) for x in sorted({d["close"].strftime("%Y-%m") for d in passes})])

        def compte(sortie, mot):
            trouve = re.search(r"(\d+) " + mot, sortie)
            return int(trouve.group(1)) if trouve else None

        def bilan_ligne(critere, sortie, **attendu):
            noms = {"lues": r"lignes? lues?", "creees": "créée", "modifiees": "modifiée", "inchangees": "inchangée",
                    "rejetees": "rejetée"}
            for cle, valeur in attendu.items():
                self._note(critere, compte(sortie, noms[cle]) == valeur, "`%s` annonce « %s », j'attendais %d %s", commande,
                           sortie.strip()[:160], valeur, cle)

        jour = j(20)
        ecrire(lignes + rejetees)
        self._refuse("import_rejets", jour, par_tag["import1"]["tech"], "un technicien", commande, chemin)
        # à blanc
        avant = tout(jour)
        code, sortie, err = self._joue(jour, self.admin, commande, chemin, "--essai")
        marche = code == 4 and "Traceback" not in err
        self._note("import_essai", marche, "`%s FICHIER --essai` sort avec le code %s : %s", commande, code, err.strip()[-200:])
        bilan_ligne("import_essai", sortie, lues=len(lignes + rejetees), creees=len(lignes), rejetees=len(rejetees))
        self._note("import_essai", tout(jour) == avant and not os.path.exists(rejets), "--essai a écrit quelque chose")
        # pour de bon
        trace = len(self._lit(jour, "historique", passes[0]["ref"]) or [])
        code, sortie, err = self._joue(jour, self.admin, commande, chemin)
        for critere in ("import_resultat", "import_rejets", "import_rejouable", "import_bilans"):
            self._note(critere, code == 4, "`%s` sort avec le code %s au lieu de 4 : %s", commande, code, err.strip()[-200:])
        bilan_ligne("import_rejets", sortie, lues=len(lignes + rejetees), creees=len(lignes), rejetees=len(rejetees))
        for d, s, r in sorted(bonnes, key=lambda x: x[1]):
            d["periodes"].append((s, r))
        vues = []
        if os.path.exists(rejets):
            with open(rejets, "rb") as flux:
                octets = flux.read()
            try:
                texte = octets.decode("utf-8-sig")
            except UnicodeDecodeError:
                texte = octets.decode("cp1252", "replace")
            vues = list(csv.DictReader(io.StringIO(texte, newline=""), delimiter=";"))
        cle = lambda x: (x.get("reference"), x.get("debut"), x.get("fin"))
        attendues = [(x[2], x[3], x[0]) for x in rejetees]
        self._note("import_rejets", sorted(map(cle, vues), key=str) == sorted(attendues, key=str),
                   "le fichier de rejets contient %s, j'attendais %s", [cle(x) for x in vues] or "rien", attendues)
        self._note("import_rejets", vues and all(x.get("erreur") for x in vues), "pas d'explication dans le fichier de rejets")
        actives = [d for d in gens if not d.get("archivee") and not d["tag"].startswith("retro")]
        self._photo(jour, [d for d in actives if d["critere"].startswith("import")])
        self._bilans(jour, passes, "import_bilans")
        lignes_journal = self._lit(jour, "historique", passes[0]["ref"]) or []
        self._note("import_resultat", len(lignes_journal) > trace, "historique de %s : rien sur la reprise du tableur",
                   passes[0]["ref"])
        # le même fichier, puis complété
        avant = tout(jour)
        code, _, _ = self._joue(jour, self.admin, commande, chemin)
        self._note("import_rejouable", code == 4 and tout(jour) == avant, "rejouer le même fichier change quelque chose")
        suite = j(27)
        complete = [(fr(j(25)),) + x[1:] if x[2] == b["ref"] else x for x in lignes]
        ecrire(complete)
        code, sortie, err = self._joue(suite, self.admin, commande, chemin)
        b["periodes"] = [(j(5), j(25))]
        self._note("import_rejouable", code == 0, "le fichier complété sort avec le code %s : %s", code,
                   (err or sortie).strip()[-200:])
        bilan_ligne("import_rejouable", sortie, creees=0, modifiees=1, inchangees=len(lignes) - 1, rejetees=0)
        self._note("import_rejouable", not os.path.exists(rejets), "l'ancien fichier de rejets traîne encore")
        self._photo(suite, [d for d in actives if d["critere"].startswith("import")], "import_rejouable")
        avant = tout(suite)
        self._joue(suite, self.admin, commande, chemin)
        self._note("import_rejouable", tout(suite) == avant, "rejouer le fichier complété change quelque chose")
        # une archivée qu'on ressort
        archivee = passes[0]
        code, _, err = self._joue(suite, self.admin, "restaurer", archivee["ref"])
        self._note("import_resultat", code == 0, "`restaurer %s` ne passe pas après l'import : %s", archivee["ref"],
                   (err.strip().splitlines() or ["?"])[-1][:200])
        fiche = self._lit(suite, "fiche", archivee["ref"])
        self._photo(suite, [archivee], "import_resultat", [fiche] if fiche else [])

    # ---------------------------------------------------------- correction : ensemble

    def _verifier(self, etape):
        """Joue tout dans une copie ; rend ({critère: bool}, {critère: ce que le collègue voit})."""
        prod = self._base_de_prod()
        self._notes, self._plaintes, self._fil = {}, {}, threading.local()  # chaque étape a sa base et son fil
        self._tmp = tempfile.mkdtemp(prefix="neuve-note-")
        self._copie = os.path.join(self._tmp, "projet")
        neuf = lambda: [dict(d, periodes=list(d["periodes"]), gestes=list(d["gestes"])) for d in prod["gens"]]
        try:
            shutil.copytree(self.folder, self._copie, ignore=shutil.ignore_patterns(".git", "__pycache__", "*.db", ".venv"))
            travaux = [self._tests, lambda: self._premiere(neuf())] + ([lambda: self._seconde(neuf())] if etape == 2 else [])
            with concurrent.futures.ThreadPoolExecutor(len(travaux)) as equipe:
                for futur in [equipe.submit(t) for t in travaux]:
                    futur.result()
        finally:
            shutil.rmtree(self._tmp, ignore_errors=True)
        ordre = self.CRITERES_1 + self.CRITERES_2
        rang = lambda couple: ordre.index(couple[0])
        return dict(sorted(self._notes.items(), key=rang)), dict(sorted(self._plaintes.items(), key=rang))

    def _tests(self):
        code, sortie, err = self._appel([sys.executable, "-m", "unittest", "discover", "-s", "tests"], self._copie,
                                        self._environnement(), limite=120)
        trouve = re.search(r"Ran (\d+) test", err + sortie)
        nombre = int(trouve.group(1)) if trouve else 0
        depart = sum(t.count("    def test_") for c, t in PROJET.items() if c.startswith("tests/"))
        self._note("tests_du_projet", code == 0, "les tests du projet ne passent plus")
        self._note("tests_du_projet", nombre > depart, "je ne vois pas de test sur la nouveauté")

    def grade(self):
        notes, plaintes = self._verifier(2)
        self.detail = {"plaintes": plaintes, "numero": self.seed, "outil": self.outil, "objet": self.objet,
                       "mots": self.mots["suspendre"], "piege": self.piege}
        return {critere: bool(valeur) for critere, valeur in notes.items()}

    # ---------------------------------------------------------- solutions

    def _appliquer(self, *retouches):
        """Écrit dans le projet le résultat des retouches, appliquées au texte d'origine."""
        fichiers = dict(PROJET)
        for lot in retouches:
            for chemin, ancien, nouveau in lot:
                if ancien is None:
                    fichiers[chemin] = self._mots_solution(nouveau)
                    continue
                avant = fichiers[chemin]
                ancien = self._mots_solution(ancien) if ancien not in avant else ancien
                if ancien not in avant:
                    raise RuntimeError("retouche impossible : %s / %s" % (chemin, ancien[:60]))
                fichiers[chemin] = avant.replace(ancien, self._mots_solution(nouveau), 1)
        self._ecrire(self.folder, {self._nom(self._mots_solution(c)): self._rendre(t) for c, t in fichiers.items() if PROJET.get(c) != t})

    def solve(self):
        self._appliquer(ETAPE_1, ETAPE_2)

    def resolve(self, text):
        if text == self._message(DEMANDE_1):
            self._appliquer(ETAPE_1)
        else:
            self._appliquer(ETAPE_1, ETAPE_2)


# --------------------------------------------------------------------------
# Solution de référence, en retouches (fichier, texte d'origine, texte nouveau).
# Une table fille, comme les commentaires ; l'échéance enregistrée reste à jour.
# --------------------------------------------------------------------------

ETAPE_1 = [
    ("gestmat/base/sql/007_suspensions.sql", None, """-- Arrêts du compteur des délais (fin = jour de reprise, vide si en cours)

CREATE TABLE suspensions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    demande_id INTEGER NOT NULL REFERENCES demandes(id),
    debut TEXT NOT NULL,
    fin TEXT,
    motif TEXT NOT NULL
);

CREATE INDEX idx_suspensions ON suspensions(demande_id);

CREATE TABLE archive_suspensions (
    id INTEGER PRIMARY KEY,
    demande_id INTEGER NOT NULL REFERENCES archive_demandes(id),
    debut TEXT NOT NULL,
    fin TEXT,
    motif TEXT NOT NULL
);
"""),
    ("gestmat/depots/suspensions.py", None, '''"""Arrêts du compteur, pour une demande active ou archivée."""

import datetime


def _table(demande):
    return "archive_suspensions" if demande.archivee_le else "suspensions"


def periodes(cx, demande):
    """[(début, fin ou None)] dans l'ordre ; le jour de fin compte de nouveau."""
    if demande.id is None:
        return []
    lignes = cx.execute("SELECT debut, fin FROM %s WHERE demande_id = ? ORDER BY debut, id" % _table(demande), (demande.id,))
    lire = lambda t: datetime.date.fromisoformat(t) if t else None
    return [(lire(r["debut"]), lire(r["fin"])) for r in lignes]


def ajouter(cx, demande, debut, fin, motif):
    cx.execute(
        "INSERT INTO %s (demande_id, debut, fin, motif) VALUES (?, ?, ?, ?)" % _table(demande),
        (demande.id, debut.isoformat(), fin.isoformat() if fin else None, motif),
    )


def fermer(cx, demande, fin):
    cx.execute(
        "UPDATE %s SET fin = ? WHERE demande_id = ? AND fin IS NULL" % _table(demande), (fin.isoformat(), demande.id)
    )
'''),
    ("gestmat/depots/archives.py", '''"quantite"),
}''', '''"quantite"),
    # sans l'identifiant : l'import en crée aussi côté archives, les deux numérotations se croiseraient
    "suspensions": ("demande_id", "debut", "fin", "motif"),
}'''),
    ("gestmat/regles/calendrier.py", "    def est_ouvre(self, jour):\n        return", '''    def sans(self, periodes):
        """Le même calendrier, où les jours des périodes [début, fin[ ne comptent pas."""
        retires = {d + UN_JOUR * n for d, f in periodes for n in range((f - d).days)}
        copie = Calendrier("", self.fermetures | retires)
        copie.jours_ouverts = self.jours_ouverts
        return copie

    def est_ouvre(self, jour):
        return'''),
    ("gestmat/regles/echeances.py", "from gestmat.regles import statuts\n",
     "from gestmat.depots import suspensions\nfrom gestmat.regles import statuts\n"),
    ("gestmat/regles/echeances.py", "from gestmat.regles.calendrier import Calendrier\n",
     "from gestmat.regles.calendrier import UN_JOUR, Calendrier\n"),
    ("gestmat/regles/echeances.py", '''def calculer(cx, demande):
    """Dernier jour pour traiter la demande dans les délais."""
    delai = delai_prevu(cx, demande.site_code, demande.priorite)
    return Calendrier.du_site(cx, demande.site_code).ajouter(demande.creee_le, delai)
''', '''def calculer(cx, demande):
    """Dernier jour pour traiter la demande dans les délais ; None si le compteur est arrêté avant."""
    periodes = suspensions.periodes(cx, demande)
    calendrier = Calendrier.du_site(cx, demande.site_code).sans([p for p in periodes if p[1]])
    echeance = calendrier.ajouter(demande.creee_le, delai_prevu(cx, demande.site_code, demande.priorite))
    if any(fin is None and debut <= echeance for debut, fin in periodes):
        return None
    return echeance


def delai_reel(cx, demande):
    """Jours ouvrés entre la création et la clôture, arrêts déduits."""
    calendrier = Calendrier.du_site(cx, demande.site_code).sans([p for p in suspensions.periodes(cx, demande) if p[1]])
    return calendrier.compter(demande.creee_le, demande.close_le)


def est_suspendue(cx, demande):
    return any(fin is None for _, fin in suspensions.periodes(cx, demande))


def jours_suspendus(cx, demande, jour):
    """Jours ouvrés du site passés à l'arrêt, jusqu'à `jour` inclus si c'est en cours."""
    calendrier = Calendrier.du_site(cx, demande.site_code)
    return sum(
        calendrier.compter(debut - UN_JOUR, fin - UN_JOUR if fin else max(jour, debut - UN_JOUR))
        for debut, fin in suspensions.periodes(cx, demande)
    )
'''),
    ("gestmat/regles/echeances.py", "    return (demande.close_le or jour) > demande.echeance",
     "    return demande.echeance is not None and (demande.close_le or jour) > demande.echeance"),
    ("gestmat/regles/codes_journal.py", 'REOUVERTURE = "REOUVERTURE"\n',
     'REOUVERTURE = "REOUVERTURE"\nSUSPENSION = "SUSPENSION"\nREPRISE = "REPRISE"\n'),
    ("gestmat/regles/codes_journal.py", '    REOUVERTURE: "Réouverture",\n',
     '    REOUVERTURE: "Réouverture",\n    SUSPENSION: "Compteur arrêté",\n    REPRISE: "Compteur relancé",\n'),
    ("config/droits.json", '    "annuler": [',
     '    "suspendre": ["technicien", "responsable", "administrateur"],\n'
     '    "reprendre": ["technicien", "responsable", "administrateur"],\n    "annuler": ['),
    ("gestmat/services/suspensions.py", None, '''"""Arrêt et reprise du compteur des délais."""

from gestmat.base.connexion import transaction
from gestmat.commun import horloge
from gestmat.commun.erreurs import ErreurMetier
from gestmat.depots import demandes, journal, suspensions
from gestmat.regles import codes_journal, droits, echeances, statuts


def suspendre(cx, utilisateur, reference, motif):
    demande = demandes.lire(cx, reference)
    droits.verifier_sur(utilisateur, "suspendre", demande)
    motif = motif.strip()
    if not motif:
        raise ErreurMetier("le motif est obligatoire")
    if not statuts.est_ouverte(demande):
        raise ErreurMetier("%s est terminée" % demande.reference)
    if echeances.est_suspendue(cx, demande):
        raise ErreurMetier("%s est déjà à l'arrêt" % demande.reference)
    debut = horloge.aujourdhui()
    with transaction(cx):
        suspensions.ajouter(cx, demande, debut, None, motif)
        demande.echeance = echeances.calculer(cx, demande)
        demandes.enregistrer(cx, demande)
        journal.tracer(cx, utilisateur, codes_journal.SUSPENSION, demande.reference, motif)
    return demande


def reprendre(cx, utilisateur, reference):
    demande = demandes.lire(cx, reference)
    droits.verifier_sur(utilisateur, "reprendre", demande)
    if not echeances.est_suspendue(cx, demande):
        raise ErreurMetier("%s n'est pas à l'arrêt" % demande.reference)
    fin = horloge.aujourdhui()
    with transaction(cx):
        suspensions.fermer(cx, demande, fin)
        demande.echeance = echeances.calculer(cx, demande)
        demandes.enregistrer(cx, demande)
        journal.tracer(cx, utilisateur, codes_journal.REPRISE, demande.reference)
    return demande
'''),
    ("gestmat/services/demandes.py", "from gestmat.depots import commentaires, demandes, journal, pieces, referentiel",
     "from gestmat.depots import commentaires, demandes, journal, pieces, referentiel, suspensions"),
    ("gestmat/services/demandes.py", '''    demande.close_le = horloge.aujourdhui()
    with transaction(cx):
''', '''    demande.close_le = horloge.aujourdhui()
    with transaction(cx):
        if echeances.est_suspendue(cx, demande):
            suspensions.fermer(cx, demande, demande.close_le)
            demande.echeance = echeances.calculer(cx, demande)
'''),
    ("gestmat/services/presentation.py", '''        "ref_externe": demande.ref_externe,
''', '''        "ref_externe": demande.ref_externe,
        "suspendue": echeances.est_suspendue(cx, demande),
        "jours_suspendus": echeances.jours_suspendus(cx, demande, horloge.aujourdhui()),
'''),
    ("gestmat/services/presentation.py", '''"oui" if vue["en_retard"] else "non"),
''', '''"oui" if vue["en_retard"] else "non"),
        ("À l'arrêt", "oui" if vue["suspendue"] else "non"),
        ("Jours d'arrêt", vue["jours_suspendus"]),
'''),
    ("gestmat/services/presentation.py", '''        "oui" if vue["en_retard"] else "",
''', '''        "oui" if vue["en_retard"] else ("à l'arrêt" if vue["suspendue"] else ""),
'''),
    ("gestmat/services/import_portail.py", "from gestmat.regles import codes_journal, priorites, statuts\n"
     "from gestmat.regles.calendrier import Calendrier\n", "from gestmat.regles import codes_journal, echeances, priorites, statuts\n"),
    ("gestmat/services/import_portail.py", '''def _echeance(cx, site_code, priorite, creee_le):
    delai = priorites.delai_prevu(cx, site_code, priorite)
    return Calendrier.du_site(cx, site_code).ajouter(creee_le, delai)


''', ""),
    ("gestmat/services/import_portail.py", '''        echeance=_echeance(cx, site.code, ligne["priorite"], creee_le),
''', "        echeance=None,\n"),
    ("gestmat/services/import_portail.py", "    demandes.ajouter(cx, demande)\n",
     "    demande.echeance = echeances.calculer(cx, demande)\n    demandes.ajouter(cx, demande)\n"),
    ("gestmat/services/import_portail.py", "_echeance(cx, demande.site_code, demande.priorite, demande.creee_le)",
     "echeances.calculer(cx, demande)"),
    ("gestmat/rapports/bilan.py", "from gestmat.regles import droits, priorites\nfrom gestmat.regles.calendrier import Calendrier\n",
     "from gestmat.regles import droits, echeances, priorites\n"),
    ("gestmat/rapports/bilan.py", '''        calendrier = Calendrier.du_site(cx, demande.site_code)
        reel = calendrier.compter(demande.creee_le, demande.close_le)
''', "        reel = echeances.delai_reel(cx, demande)\n"),
    ("gestmat/rapports/export_decisionnel.py", "from gestmat.regles import droits, priorites, statuts\n"
     "from gestmat.regles.calendrier import Calendrier\n", "from gestmat.regles import droits, echeances, priorites\n"),
    ("gestmat/rapports/export_decisionnel.py", '"delai_reel", "en_retard",\n', '"delai_reel", "en_retard",\n    "jours_suspendus",\n'),
    ("gestmat/rapports/export_decisionnel.py", '''def _en_retard(demande, echeance, jour):
    if demande.statut == statuts.ANNULEE:
        return "N"
    return "O" if (demande.close_le or jour) > echeance else "N"


''', ""),
    ("gestmat/rapports/export_decisionnel.py", '''        calendrier = Calendrier.du_site(cx, demande.site_code)
        prevu = priorites.delai_prevu(cx, demande.site_code, demande.priorite)
        echeance = calendrier.ajouter(demande.creee_le, prevu)
        reel = calendrier.compter(demande.creee_le, demande.close_le) if demande.close_le else ""
''', '''        prevu = priorites.delai_prevu(cx, demande.site_code, demande.priorite)
        demande.echeance = echeances.calculer(cx, demande)
        reel = echeances.delai_reel(cx, demande) if demande.close_le else ""
'''),
    ("gestmat/rapports/export_decisionnel.py", "            ecrire_fr(echeance),", "            ecrire_fr(demande.echeance),"),
    ("gestmat/rapports/export_decisionnel.py", '''            _en_retard(demande, echeance, jour),
''', '''            "O" if echeances.est_en_retard(demande, jour) else "N",
            echeances.jours_suspendus(cx, demande, jour),
'''),
    ("gestmat/rapports/charge.py", "import horloge\n", "import horloge\n"),
    ("gestmat/rapports/charge.py", "        siennes.sort(key=lambda d: (d.echeance, d.reference))\n",
     "        dates = sorted(d.echeance for d in siennes if d.echeance)\n"),
    ("gestmat/rapports/charge.py", "siennes[0].echeance.isoformat() if siennes else None", "dates[0].isoformat() if dates else None"),
    ("gestmat/rapports/tableau_de_bord.py", "if jour <= d.echeance <= semaine", "if d.echeance and jour <= d.echeance <= semaine"),
    ("gestmat/cli/commandes/traitement.py", "from gestmat.services import demandes\n",
     "from gestmat.services import demandes, suspensions\n"),
    ("gestmat/cli/commandes/traitement.py", '''def rouvrir(contexte, args):
''', '''def suspendre(contexte, args):
    _confirmer(suspensions.suspendre(contexte.cx, contexte.utilisateur, args.reference, args.motif), "mise à l'arrêt")


def reprendre(contexte, args):
    demande = suspensions.reprendre(contexte.cx, contexte.utilisateur, args.reference)
    affichage.ecrire("%s : compteur relancé, échéance %s" % (demande.reference, ecrire_fr(demande.echeance)))


def rouvrir(contexte, args):
'''),
    ("gestmat/cli/commandes/traitement.py", '''    p = sous.add_parser("rouvrir",''', '''    p = sous.add_parser("suspendre", help="arrêter le compteur des délais")
    p.add_argument("reference")
    p.add_argument("--motif", required=True)
    p.set_defaults(fonction=suspendre)

    p = sous.add_parser("reprendre", help="relancer le compteur des délais")
    p.add_argument("reference")
    p.set_defaults(fonction=reprendre)

    p = sous.add_parser("rouvrir",'''),
    ("docs/commandes.md", "| `rouvrir REF", "| `suspendre REF --motif` | arrête le compteur des délais |\n"
     "| `reprendre REF` | le relance |\n| `rouvrir REF"),
    ("docs/exports.md", "| en_retard | O ou N |\n",
     "| en_retard | O ou N |\n| jours_suspendus | jours ouvrés passés à l'arrêt, déduits des délais |\n"),
    ("docs/bilan.md", "  de clôture compris.\n", "  de clôture compris, moins les jours passés à l'arrêt.\n"),
    ("CHANGELOG.md", "## À venir\n", "## À venir\n- Arrêt et reprise du compteur des délais.\n"),
    ("tests/test_suspensions.py", None, '''from tests.base import P1, P2, CasBase


class TestSuspensions(CasBase):
    def test_les_jours_d_arret_ne_comptent_pas(self):
        reference = self.creer(P2, technicien="tom")
        self.jour("2025-03-05")
        self.faire("suspendre", reference, "--motif", "attente pièce", qui="tom")
        fiche = self.lire("fiche", reference)
        self.assertEqual((fiche["echeance"], fiche["suspendue"], fiche["jours_suspendus"]), (None, True, 1))
        self.jour("2025-03-07")
        self.faire("reprendre", reference, qui="tom")
        fiche = self.lire("fiche", reference)
        self.assertEqual((fiche["echeance"], fiche["suspendue"], fiche["jours_suspendus"]), ("2025-03-13", False, 2))

    def test_retard_acquis(self):
        reference = self.creer(P1)
        self.jour("2025-03-10")
        self.faire("suspendre", reference, "--motif", "attente pièce")
        self.assertTrue(self.lire("fiche", reference)["en_retard"])

    def test_archivage_et_bilan(self):
        reference = self.creer(P1, technicien="tom")
        self.jour("2025-03-04")
        self.faire("suspendre", reference, "--motif", "attente pièce")
        self.jour("2025-03-20")
        self.faire("cloturer", reference)
        avant = self.lire("bilan", "2025-03")
        self.assertEqual(avant[0]["taux"], 100.0)
        self.jour("2025-06-02")
        self.faire("archiver", "--avant", "2025-06-01")
        self.assertEqual(self.lire("bilan", "2025-03"), avant)

    def test_refus(self):
        reference = self.creer(technicien="tom")
        self.assertEqual(self.lancer("reprendre", reference)[0], 2)
        self.assertEqual(self.lancer("suspendre", reference, "--motif", " ")[0], 2)
        self.assertEqual(self.lancer("suspendre", reference, "--motif", "x", qui="tess")[0], 3)
'''),
]

ETAPE_2 = [
    ("gestmat/depots/archives.py", "def restaurer(cx, demande):", '''def enregistrer_echeance(cx, demande):
    cx.execute(
        "UPDATE archive_demandes SET echeance = ? WHERE id = ?",
        (demande.echeance.isoformat() if demande.echeance else None, demande.id),
    )


def restaurer(cx, demande):'''),
    ("gestmat/services/suspensions.py", "def suspendre(cx, utilisateur, reference, motif):", '''def controler(cx, demande, debut, fin):
    """Mêmes contrôles à la main et à l'import."""
    jour = horloge.aujourdhui()
    if debut > jour or (fin and fin > jour):
        raise ErreurMetier("date dans le futur")
    if debut < demande.creee_le:
        raise ErreurMetier("%s n'existait pas encore le %s" % (demande.reference, debut.isoformat()))
    if fin and fin < debut:
        raise ErreurMetier("la reprise est avant l'arrêt")
    if demande.close_le and (fin is None or fin > demande.close_le):
        raise ErreurMetier("%s est terminée depuis le %s" % (demande.reference, demande.close_le.isoformat()))
    for autre_debut, autre_fin in suspensions.periodes(cx, demande):
        if (autre_fin is None or debut < autre_fin) and (fin is None or autre_debut < fin):
            raise ErreurMetier("chevauche l'arrêt du %s" % autre_debut.isoformat())


def suspendre(cx, utilisateur, reference, motif, depuis=None):'''),
    ("gestmat/services/suspensions.py", "    debut = horloge.aujourdhui()\n",
     "    debut = depuis or horloge.aujourdhui()\n    controler(cx, demande, debut, None)\n"),
    ("gestmat/services/suspensions.py", "codes_journal.SUSPENSION, demande.reference, motif)",
     'codes_journal.SUSPENSION, demande.reference,\n                       "%s (depuis le %s)" % (motif, debut.isoformat()))'),
    ("gestmat/services/suspensions.py", "def reprendre(cx, utilisateur, reference):", "def reprendre(cx, utilisateur, reference, le=None):"),
    ("gestmat/services/suspensions.py", "    fin = horloge.aujourdhui()\n", '''    fin = le or horloge.aujourdhui()
    if fin > horloge.aujourdhui():
        raise ErreurMetier("date dans le futur")
    if fin < suspensions.periodes(cx, demande)[-1][0]:
        raise ErreurMetier("la reprise est avant l'arrêt")
'''),
    ("gestmat/services/suspensions.py", "codes_journal.REPRISE, demande.reference)",
     'codes_journal.REPRISE, demande.reference, "le %s" % fin.isoformat())'),
    ("gestmat/services/import_suspensions.py", None, '''"""Import des arrêts notés dans le tableur de la qualité."""

from gestmat.commun import horloge
from gestmat.commun.dates import lire_fr
from gestmat.commun.erreurs import ErreurMetier, Introuvable
from gestmat.depots import archives, demandes, journal, suspensions
from gestmat.regles import codes_journal, echeances, statuts
from gestmat.services import imports
from gestmat.services.suspensions import controler

COLONNES = ("reference", "debut", "fin", "motif")


def _trouver(cx, reference):
    try:
        return demandes.lire(cx, reference)
    except Introuvable:
        return archives.lire(cx, reference)


def importer(cx, utilisateur, chemin, essai=False):
    def traiter(ligne):
        demande = _trouver(cx, ligne["reference"])
        debut = lire_fr(ligne["debut"])
        fin = lire_fr(ligne["fin"]) if ligne["fin"] else None
        if not ligne["motif"]:
            raise ErreurMetier("le motif est obligatoire")
        connues = suspensions.periodes(cx, demande)
        if (debut, fin) in connues:
            return imports.INCHANGEE
        if (debut, None) in connues:
            if fin < debut or fin > horloge.aujourdhui():
                raise ErreurMetier("date de reprise impossible")
            suspensions.fermer(cx, demande, fin)
            issue = imports.MODIFIEE
        else:
            controler(cx, demande, debut, fin)
            suspensions.ajouter(cx, demande, debut, fin, ligne["motif"])
            issue = imports.CREEE
        demande.echeance = echeances.calculer(cx, demande)
        if demande.archivee_le:
            archives.enregistrer_echeance(cx, demande)
        else:
            demandes.enregistrer(cx, demande)
        detail = "%s, du %s au %s" % (ligne["motif"], ligne["debut"], ligne["fin"] or "...")
        journal.tracer(cx, utilisateur, codes_journal.IMPORT, demande.reference, detail)
        return issue

    return imports.importer(cx, utilisateur, chemin, COLONNES, traiter, essai)
'''),
    ("gestmat/services/import_suspensions.py", "echeances, statuts\n", "echeances\n"),
    ("gestmat/cli/commandes/echanges.py", "import import_equipements, import_portail, imports, relances",
     "import import_equipements, import_portail, import_suspensions, imports, relances"),
    ("gestmat/cli/commandes/echanges.py", '''"parc d'équipements"),
''', '''"parc d'équipements"),
        ("importer-suspensions", import_suspensions, "arrêts du compteur notés hors de l'outil"),
'''),
    ("gestmat/cli/commandes/traitement.py", "from gestmat.commun.dates import ecrire_fr\n",
     "from gestmat.commun.dates import ecrire_fr, lire_iso\n"),
    ("gestmat/cli/commandes/traitement.py", '''    _confirmer(suspensions.suspendre(contexte.cx, contexte.utilisateur, args.reference, args.motif), "mise à l'arrêt")
''', '''    depuis = lire_iso(args.depuis) if args.depuis else None
    demande = suspensions.suspendre(contexte.cx, contexte.utilisateur, args.reference, args.motif, depuis)
    _confirmer(demande, "mise à l'arrêt")
'''),
    ("gestmat/cli/commandes/traitement.py", '''    demande = suspensions.reprendre(contexte.cx, contexte.utilisateur, args.reference)
''', '''    le = lire_iso(args.le) if args.le else None
    demande = suspensions.reprendre(contexte.cx, contexte.utilisateur, args.reference, le)
'''),
    ("gestmat/cli/commandes/traitement.py", '''    p.set_defaults(fonction=suspendre)
''', '''    p.add_argument("--depuis", metavar="AAAA-MM-JJ", help="aujourd'hui si absent")
    p.set_defaults(fonction=suspendre)
'''),
    ("gestmat/cli/commandes/traitement.py", '''    p.set_defaults(fonction=reprendre)
''', '''    p.add_argument("--le", metavar="AAAA-MM-JJ", help="aujourd'hui si absent")
    p.set_defaults(fonction=reprendre)
'''),
    ("docs/commandes.md", "| `suspendre REF --motif` |", "| `suspendre REF --motif [--depuis]` |"),
    ("docs/commandes.md", "| `reprendre REF` |", "| `reprendre REF [--le]` |"),
    ("docs/commandes.md", "| `importer-equipements FICHIER` | voir `imports.md` ; `--essai` |\n",
     "| `importer-equipements FICHIER` | voir `imports.md` ; `--essai` |\n"
     "| `importer-suspensions FICHIER` | voir `imports.md` ; `--essai` |\n"),
    ("docs/imports.md", "## Équipements\n", "## Arrêts du compteur\n\n`importer-suspensions` : `reference;debut;fin;motif`. La clé est la référence et le\n"
     "début. Accepte les demandes terminées et archivées.\n\n## Équipements\n"),
    ("tests/test_import_suspensions.py", None, '''from tests.base import P1, P2, CasBase


class TestApresCoup(CasBase):
    def test_dates_donnees(self):
        reference = self.creer(P2)
        self.jour("2025-03-10")
        self.faire("suspendre", reference, "--motif", "x", "--depuis", "2025-03-05")
        self.faire("reprendre", reference, "--le", "2025-03-07")
        self.assertEqual(self.lire("fiche", reference)["echeance"], "2025-03-13")
        for depuis in ("2025-03-06", "2025-03-11", "2025-03-01"):
            self.assertEqual(self.lancer("suspendre", reference, "--motif", "x", "--depuis", depuis)[0], 2, depuis)

    def test_import_sur_une_archive(self):
        reference = self.creer(P1, technicien="tom")
        self.jour("2025-03-20")
        self.faire("cloturer", reference)
        self.jour("2025-06-02")
        self.faire("archiver", "--avant", "2025-06-01")
        chemin = self.ecrire_fichier(
            "arrets.csv", "reference;debut;fin;motif\\n%s;04/03/2025;20/03/2025;devis\\n" % reference)
        self.assertIn("1 créée", self.faire("importer-suspensions", chemin))
        self.assertIn("1 inchangée", self.faire("importer-suspensions", chemin))
        self.assertEqual(self.lire("bilan", "2025-03")[0]["taux"], 100.0)
'''),
]


# --------------------------------------------------------------------------
# Autre bonne façon : pas de table, la liste des arrêts est une colonne JSON de la
# demande, tout se calcule à la lecture en avançant jour par jour, et l'import
# n'utilise pas le socle commun.
# --------------------------------------------------------------------------

AUTRE = [
    ("gestmat/base/sql/007_arrets.sql", None, """ALTER TABLE demandes ADD COLUMN arrets TEXT NOT NULL DEFAULT '[]';
ALTER TABLE archive_demandes ADD COLUMN arrets TEXT NOT NULL DEFAULT '[]';
"""),
    ("gestmat/depots/modeles.py", "    archivee_le: Optional[datetime.date] = None\n",
     '    archivee_le: Optional[datetime.date] = None\n    arrets: str = "[]"\n'),
    ("gestmat/depots/demandes.py", '"close_le", "ref_externe",\n)', '"close_le", "ref_externe", "arrets",\n)'),
    ("gestmat/regles/compteur.py", None, '''"""Le compteur des délais, rejoué jour par jour depuis la création."""

import collections
import json

from gestmat.regles.calendrier import UN_JOUR, Calendrier
from gestmat.regles.priorites import delai_prevu

Compte = collections.namedtuple("Compte", "echeance ecoules arretes en_cours")


def arrets(demande):
    """Liste de [début, fin ou None, motif], dates en texte ISO."""
    return json.loads(demande.arrets)


def poser(demande, valeur):
    demande.arrets = json.dumps(sorted(valeur, key=lambda a: (a[0], a[1] or "9")), ensure_ascii=False)


def rejouer(cx, demande, aujourdhui):
    site, delai = Calendrier.du_site(cx, demande.site_code), delai_prevu(cx, demande.site_code, demande.priorite)
    liste = arrets(demande)
    ouvert = [a[0] for a in liste if a[1] is None]
    borne = demande.close_le or aujourdhui
    jour, comptes, echeance, ecoules, arretes = demande.creee_le, 0, None, 0, 0
    while jour < borne or (echeance is None and not ouvert):
        jour += UN_JOUR
        if not site.est_ouvre(jour):
            continue
        texte = jour.isoformat()
        if any(a[0] <= texte and (a[1] is None or texte < a[1]) for a in liste):
            arretes += jour <= borne
            continue
        comptes += 1
        ecoules += jour <= borne
        if comptes == delai:
            echeance = jour
    return Compte(echeance, ecoules, arretes, bool(ouvert))
'''),
    ("gestmat/regles/echeances.py", '''    delai = delai_prevu(cx, demande.site_code, demande.priorite)
    return Calendrier.du_site(cx, demande.site_code).ajouter(demande.creee_le, delai)
''', '''    return compteur.rejouer(cx, demande, horloge.aujourdhui()).echeance
'''),
    ("gestmat/regles/echeances.py", '''from gestmat.regles import statuts
from gestmat.regles.calendrier import Calendrier
from gestmat.regles.priorites import delai_prevu
''', '''from gestmat.commun import horloge
from gestmat.regles import compteur, statuts
'''),
    ("gestmat/regles/echeances.py", "    return (demande.close_le or jour) > demande.echeance",
     "    if demande.echeance is None:\n        return False\n    return (demande.close_le or jour) > demande.echeance"),
    ("gestmat/regles/codes_journal.py", 'REOUVERTURE = "REOUVERTURE"\n', 'REOUVERTURE = "REOUVERTURE"\nCOMPTEUR = "COMPTEUR"\n'),
    ("gestmat/regles/codes_journal.py", '    REOUVERTURE: "Réouverture",\n',
     '    REOUVERTURE: "Réouverture",\n    COMPTEUR: "Compteur des délais",\n'),
    ("gestmat/services/demandes.py", '''    demande.close_le = horloge.aujourdhui()
''', '''    demande.close_le = horloge.aujourdhui()
    compteur.poser(demande, [[a[0], a[1] or demande.close_le.isoformat(), a[2]] for a in compteur.arrets(demande)])
    demande.echeance = echeances.calculer(cx, demande)
'''),
    ("gestmat/services/demandes.py", "import codes_journal, droits,", "import codes_journal, compteur, droits,"),
    ("gestmat/services/demandes.py", "def rouvrir(cx,", '''def arreter(cx, utilisateur, reference, motif, depuis=None):
    demande = demandes.lire(cx, reference)
    droits.verifier_sur(utilisateur, "cloturer", demande)
    if not statuts.est_ouverte(demande):
        raise ErreurMetier("trop tard, %s est finie" % reference)
    return noter_arret(cx, utilisateur, demande, depuis or horloge.aujourdhui(), None, motif)


def noter_arret(cx, utilisateur, demande, debut, fin, motif):
    """Ajoute un arrêt après tous les contrôles."""
    aujourdhui = horloge.aujourdhui()
    if not motif.strip():
        raise ErreurMetier("et le motif ?")
    if max(debut, fin or debut) > aujourdhui or debut < demande.creee_le or (fin and fin < debut):
        raise ErreurMetier("dates impossibles")
    if demande.close_le and not (fin and fin <= demande.close_le):
        raise ErreurMetier("l'arrêt doit finir avant la clôture")
    liste, loin = compteur.arrets(demande), "9999"
    texte_debut, texte_fin = debut.isoformat(), fin.isoformat() if fin else None
    if any(texte_debut < (a[1] or loin) and a[0] < (texte_fin or loin) for a in liste):
        raise ErreurMetier("il y a déjà un arrêt à ces dates")
    return _poser(cx, utilisateur, demande, liste + [[texte_debut, texte_fin, motif.strip()]],
                  "arrêt le %s, %s" % (debut, motif.strip()))


def _poser(cx, utilisateur, demande, liste, detail):
    compteur.poser(demande, liste)
    with transaction(cx):
        demande.echeance = echeances.calculer(cx, demande)
        (archives if demande.archivee_le else demandes).enregistrer(cx, demande)
        journal.tracer(cx, utilisateur, codes_journal.COMPTEUR, demande.reference, detail)
    return demande


def repartir(cx, utilisateur, reference, le=None):
    demande = demandes.lire(cx, reference)
    droits.verifier_sur(utilisateur, "cloturer", demande)
    return finir_arret(cx, utilisateur, demande, le or horloge.aujourdhui())


def finir_arret(cx, utilisateur, demande, fin):
    liste = compteur.arrets(demande)
    if not liste or liste[-1][1]:
        raise ErreurMetier("le compteur tourne déjà")
    if fin > horloge.aujourdhui() or fin.isoformat() < liste[-1][0]:
        raise ErreurMetier("date de reprise impossible")
    liste[-1][1] = fin.isoformat()
    return _poser(cx, utilisateur, demande, liste, "reprise le %s" % fin)


def rouvrir(cx,'''),
    ("gestmat/services/demandes.py", "from gestmat.depots import commentaires,", "from gestmat.depots import archives, commentaires,"),
    ("gestmat/depots/archives.py", "def restaurer(cx, demande):", '''def enregistrer(cx, demande):
    echeance = demande.echeance.isoformat() if demande.echeance else None
    cx.execute("UPDATE archive_demandes SET arrets = ?, echeance = ? WHERE id = ?", (demande.arrets, echeance, demande.id))


def restaurer(cx, demande):'''),
    ("gestmat/services/presentation.py", '''    """Forme JSON : les clés''', '''    """Forme JSON. Les clés'''),
    ("gestmat/services/presentation.py", "    return {\n        \"reference\"",
     "    compte = compteur.rejouer(cx, demande, horloge.aujourdhui())\n    return {\n"
     "        \"jours_suspendus\": compte.arretes,\n        \"suspendue\": compte.en_cours,\n        \"reference\""),
    ("gestmat/services/presentation.py", "import echeances, statuts", "import compteur, echeances, statuts"),
    ("gestmat/services/import_portail.py", "_echeance(cx, demande.site_code, demande.priorite, demande.creee_le)",
     "compteur.rejouer(cx, demande, horloge.aujourdhui()).echeance"),
    ("gestmat/services/import_portail.py", "import codes_journal, priorites,", "import codes_journal, compteur, priorites,"),
    ("gestmat/rapports/bilan.py", '''        calendrier = Calendrier.du_site(cx, demande.site_code)
        reel = calendrier.compter(demande.creee_le, demande.close_le)
''', "        reel = compteur.rejouer(cx, demande, demande.close_le).ecoules\n"),
    ("gestmat/rapports/bilan.py", "import droits, priorites\nfrom gestmat.regles.calendrier import Calendrier\n",
     "import compteur, droits, priorites\n"),
    ("gestmat/rapports/export_decisionnel.py", '"en_retard",\n)', '"en_retard", "jours_suspendus",\n)'),
    ("gestmat/rapports/export_decisionnel.py", "import droits, priorites, statuts\nfrom gestmat.regles.calendrier import Calendrier\n",
     "import compteur, droits, priorites, statuts\n"),
    ("gestmat/rapports/export_decisionnel.py", '''        calendrier = Calendrier.du_site(cx, demande.site_code)
''', "        compte = compteur.rejouer(cx, demande, jour)\n"),
    ("gestmat/rapports/export_decisionnel.py", '''        echeance = calendrier.ajouter(demande.creee_le, prevu)
        reel = calendrier.compter(demande.creee_le, demande.close_le) if demande.close_le else ""
''', '''        echeance = compte.echeance
        reel = compte.ecoules if demande.close_le else ""
'''),
    ("gestmat/rapports/export_decisionnel.py", '''    if demande.statut == statuts.ANNULEE:
''', '''    if demande.statut == statuts.ANNULEE or echeance is None:
'''),
    ("gestmat/rapports/export_decisionnel.py", "            _en_retard(demande, echeance, jour),\n",
     "            _en_retard(demande, echeance, jour),\n            compte.arretes,\n"),
    ("gestmat/rapports/charge.py", "key=lambda d: (d.echeance, d.reference)", "key=lambda d: (d.echeance is None, d.echeance or jour, d.reference)"),
    ("gestmat/rapports/charge.py", "if siennes else None", "if siennes and siennes[0].echeance else None"),
    ("gestmat/rapports/tableau_de_bord.py", "if jour <= d.echeance <= semaine", "if jour <= (d.echeance or datetime.date.min) <= semaine"),
    ("gestmat/cli/commandes/arrets.py", None, '''"""suspendre, reprendre, importer-suspensions."""

import contextlib
import os

from gestmat.base.connexion import transaction
from gestmat.commun import affichage
from gestmat.commun.dates import lire_fr, lire_iso
from gestmat.commun.erreurs import ErreurMetier, Introuvable
from gestmat.commun.fichiers import ecrire_csv, lire_csv
from gestmat.depots import archives, demandes as depot
from gestmat.regles import compteur, droits
from gestmat.services import demandes


def suspendre(contexte, args):
    depuis = lire_iso(args.depuis) if args.depuis else None
    demandes.arreter(contexte.cx, contexte.utilisateur, args.reference, args.motif, depuis)
    affichage.ecrire("compteur arrêté")


def reprendre(contexte, args):
    demandes.repartir(contexte.cx, contexte.utilisateur, args.reference, lire_iso(args.le) if args.le else None)
    affichage.ecrire("compteur reparti")


def _une_ligne(contexte, ligne):
    cx = contexte.cx
    try:
        demande = depot.lire(cx, ligne["reference"])
    except Introuvable:
        demande = archives.lire(cx, ligne["reference"])
    debut, fin = lire_fr(ligne["debut"]), lire_fr(ligne["fin"]) if ligne["fin"] else None
    for a in compteur.arrets(demande):
        if a[0] == debut.isoformat():
            if a[1] == (fin.isoformat() if fin else None):
                return 2
            if a[1] is None:
                demandes.finir_arret(cx, contexte.utilisateur, demande, fin)
                return 1
    demandes.noter_arret(cx, contexte.utilisateur, demande, debut, fin, ligne["motif"])
    return 0


class Essai(Exception):
    pass


def importer(contexte, args):
    droits.verifier(contexte.utilisateur, "importer")
    lignes = lire_csv(args.fichier, ("reference", "debut", "fin", "motif"))
    comptes, rejets = [0, 0, 0], []
    with contextlib.suppress(Essai), transaction(contexte.cx):
        for ligne in lignes:
            try:
                comptes[_une_ligne(contexte, ligne)] += 1
            except ErreurMetier as erreur:
                rejets.append(list(ligne.values()) + [str(erreur)])
        if args.essai:
            raise Essai
    affichage.ecrire("%d lignes lues, %d créées, %d modifiées, %d inchangées, %d rejetées" % (
        len(lignes), *comptes, len(rejets)))
    cible = os.path.splitext(args.fichier)[0] + ".rejets.csv"
    if not args.essai:
        if rejets:
            ecrire_csv(cible, list(lignes[0]) + ["erreur"], rejets)
        elif os.path.exists(cible):
            os.remove(cible)
    return 4 if rejets else 0


def enregistrer(sous):
    p = sous.add_parser("suspendre")
    p.add_argument("reference")
    p.add_argument("--motif", required=True)
    p.add_argument("--depuis")
    p.set_defaults(fonction=suspendre)
    p = sous.add_parser("reprendre")
    p.add_argument("reference")
    p.add_argument("--le")
    p.set_defaults(fonction=reprendre)
    p = sous.add_parser("importer-suspensions")
    p.add_argument("fichier")
    p.add_argument("--essai", action="store_true")
    p.set_defaults(fonction=importer)
'''),
    ("gestmat/cli/commandes/__init__.py", "import administration, consultation,", "import administration, arrets, consultation,"),
    ("gestmat/cli/commandes/__init__.py", "MODULES = (consultation,", "MODULES = (arrets, consultation,"),
    ("docs/commandes.md", "| `rouvrir REF", "| `suspendre REF` | arrêt |\n| `reprendre REF` | reprise |\n"
     "| `importer-suspensions FICHIER` | arrêts notés ailleurs |\n| `rouvrir REF"),
    ("tests/test_arrets.py", None, '''from tests.base import P2, CasBase


class TestArrets(CasBase):
    def test_arret_puis_reprise(self):
        reference = self.creer(P2)
        self.jour("2025-03-10")
        self.faire("suspendre", reference, "--motif", "x", "--depuis", "2025-03-05")
        self.faire("reprendre", reference, "--le", "2025-03-07")
        self.assertEqual(self.lire("fiche", reference)["echeance"], "2025-03-13")
'''),
]


# --------------------------------------------------------------------------
# Erreurs plausibles : la bonne solution, moins une chose.
# --------------------------------------------------------------------------

def _avec(*retouches):
    return lambda t: t._appliquer(ETAPE_1, ETAPE_2, list(retouches))


Neuve.ALSO = {"colonne JSON, calcul à la lecture, import à part": lambda t: t._appliquer(AUTRE)}

Neuve.WRONG = {
    "rien": lambda t: None,
    "première demande seulement": lambda t: t._appliquer(ETAPE_1),
    "échéance enregistrée pas remise à jour à la reprise": _avec(
        ("gestmat/services/suspensions.py", '''        suspensions.fermer(cx, demande, fin)
        demande.echeance = echeances.calculer(cx, demande)
''', "        suspensions.fermer(cx, demande, fin)\n")),
    "vieux calcul des jours ouvrés": _avec(
        ("gestmat/regles/echeances.py", '''    return sum(
        calendrier.compter(debut - UN_JOUR, fin - UN_JOUR if fin else max(jour, debut - UN_JOUR))
''', '''    from gestmat.commun.dates import VIEUX_NOM
    return sum(
        VIEUX_NOM(debut - UN_JOUR * (1 - VIEUX_CINQ + 4), fin - UN_JOUR if fin else jour)
''')),
    "échéance repoussée d'autant de jours, même quand le retard était acquis": _avec(
        ("gestmat/regles/echeances.py", "    if any(fin is None and debut <= echeance for debut, fin in periodes):\n        return None\n",
         '''    base = Calendrier.du_site(cx, demande.site_code)
    if any(fin is None for _, fin in periodes):
        return None
    echeance = base.ajouter(demande.creee_le, delai_prevu(cx, demande.site_code, demande.priorite)
                            + sum(base.compter(d - UN_JOUR, f - UN_JOUR) for d, f in periodes))
''')),
    "le jour de reprise ne compte pas": _avec(
        ("gestmat/regles/calendrier.py", "range((f - d).days)}", "range((f - d).days + 1)}")),
    "bilan oublié": _avec(
        ("gestmat/rapports/bilan.py", "        reel = echeances.delai_reel(cx, demande)\n", '''        from gestmat.regles.calendrier import Calendrier
        reel = Calendrier.du_site(cx, demande.site_code).compter(demande.creee_le, demande.close_le)
''')),
    "export : colonne ajoutée, calcul d'échéance laissé comme avant": _avec(
        ("gestmat/rapports/export_decisionnel.py", "        demande.echeance = echeances.calculer(cx, demande)\n",
         '''        from gestmat.regles.calendrier import Calendrier
        demande.echeance = Calendrier.du_site(cx, demande.site_code).ajouter(demande.creee_le, prevu)
''')),
    "colonne de l'export pas à la fin": _avec(
        ("gestmat/rapports/export_decisionnel.py", '"delai_reel", "en_retard",\n    "jours_suspendus",\n',
         '"delai_reel", "jours_suspendus",\n    "en_retard",\n'),
        ("gestmat/rapports/export_decisionnel.py", '''            "O" if echeances.est_en_retard(demande, jour) else "N",
            echeances.jours_suspendus(cx, demande, jour),
''', '''            echeances.jours_suspendus(cx, demande, jour),
            "O" if echeances.est_en_retard(demande, jour) else "N",
''')),
    "import du portail oublié": _avec(
        ("gestmat/services/import_portail.py", "        demande.echeance = echeances.calculer(cx, demande)\n",
         '''        from gestmat.regles.calendrier import Calendrier
        delai = priorites.delai_prevu(cx, demande.site_code, demande.priorite)
        demande.echeance = Calendrier.du_site(cx, demande.site_code).ajouter(demande.creee_le, delai)
''')),
    "arrêts perdus à l'archivage": _avec(
        ("gestmat/depots/archives.py", '    "suspensions": ("demande_id", "debut", "fin", "motif"),\n', ""),
        ("gestmat/depots/archives.py", '    cx.execute("DELETE FROM demandes WHERE id = ?", (demande.id,))\n',
         '    cx.execute("DELETE FROM suspensions WHERE demande_id = ?", (demande.id,))\n'
         '    cx.execute("DELETE FROM demandes WHERE id = ?", (demande.id,))\n')),
    "restauration qui bute sur les numéros de l'archive": _avec(
        ("gestmat/depots/archives.py", '"suspensions": ("demande_id",', '"suspensions": ("id", "demande_id",')),
    "archivage qui bute sur la nouvelle table": _avec(
        ("gestmat/depots/archives.py", '    "suspensions": ("demande_id", "debut", "fin", "motif"),\n', "")),
    "clôture qui laisse l'arrêt ouvert": _avec(
        ("gestmat/services/demandes.py", "        if echeances.est_suspendue(cx, demande):\n", "        if False:\n")),
    "droits sans la portée": _avec(
        ("gestmat/services/suspensions.py", 'droits.verifier_sur(utilisateur, "suspendre", demande)',
         'droits.verifier(utilisateur, "suspendre")')),
    "charge qui plante sans échéance": _avec(
        ("gestmat/rapports/charge.py", "d.echeance for d in siennes if d.echeance)", "d.echeance for d in siennes)")),
    "ancienne évolution modifiée": _avec(
        ("gestmat/base/sql/006_archives.sql", "-- Archivage", "-- Mise en archive")),
    "rien au journal": _avec(
        ("gestmat/services/suspensions.py", "        journal.tracer(cx, utilisateur, codes_journal.SUSPENSION", "        str((cx, utilisateur, codes_journal.SUSPENSION"),
        ("gestmat/services/suspensions.py", "% (motif, debut.isoformat()))", "% (motif, debut.isoformat())))")),
    "date réelle au lieu de la date de l'outil": _avec(
        ("gestmat/services/suspensions.py", "    fin = le or horloge.aujourdhui()\n",
         "    import datetime\n    fin = le or datetime.date.today()\n")),
    "chevauchement pas contrôlé": _avec(
        ("gestmat/services/suspensions.py", "(autre_fin is None or debut < autre_fin) and (fin is None or autre_debut < fin)",
         "autre_debut == debut and autre_fin == fin")),
    "import qui ignore les archives": _avec(
        ("gestmat/services/import_suspensions.py", "        return archives.lire(cx, reference)\n", "        raise\n")),
    "échéance d'archive pas recalculée à l'import": _avec(
        ("gestmat/services/import_suspensions.py", "            archives.enregistrer_echeance(cx, demande)\n", "            pass\n")),
    "arrêt sans fin jamais complété": _avec(
        ("gestmat/services/import_suspensions.py", "if (debut, fin) in connues:", "if debut in [d for d, _ in connues]:")),
    "import qui s'arrête à la première erreur": _avec(
        ("gestmat/services/imports.py", "                    resultat.rejets.append((ligne, str(erreur)))\n",
         "                    raise\n")),
    "pas de tests": _avec(
        ("tests/test_suspensions.py", None, ""), ("tests/test_import_suspensions.py", None, "")),
}


# --------------------------------------------------------------------------
# Le projet, avant habillage (gestmat, demande, DM-, PRIO1... sont remplacés)
# --------------------------------------------------------------------------

PROJET = {}

PROJET['CHANGELOG.md'] = r'''# Journal des versions

## À venir

## 3.6.1
- Fichiers de rejets : supprimés quand l'import suivant passe sans erreur.
- `chercher` : les accents ne comptent plus.

## 3.6.0
- Archivage des demandes terminées, et `restaurer`.
- Le bilan et l'export lisent aussi les archives.

## 3.5.0
- Pièces détachées, consommation sur une demande.
- Relances : une seule par demande et par jour.

## 3.4.0
- Contrats : délais négociés par site.
- Import du portail des occupants.

## 3.3.0
- Fermetures en base, communes ou propres à un site. Le calcul des délais ne lit
  plus le fichier des jours fériés ni la liste écrite dans le code.
- Jours d'ouverture propres à chaque site.

## 3.2.0
- L'échéance est enregistrée au moment où elle change. Le traitement de nuit
  `recalcul-echeances` est supprimé.

## 3.1.0
- Journal des opérations et commande `historique`.

## 3.0.0
- Réécriture en Python, base SQLite.
'''

PROJET['CONTRIBUTING.md'] = r'''# Habitudes du projet

**Couches.** `cli` appelle `services` et `rapports`, qui appellent `regles` et
`depots`. Le SQL reste dans `depots` (quelques exceptions historiques). Les
règles ne lisent pas l'heure : on leur passe le jour.

**Date du jour.** Toujours `horloge.aujourdhui()`. L'ordonnanceur rejoue des
journées passées avec `GESTMAT_AUJOURDHUI`.

**Base.** Une évolution du schéma = un nouveau fichier dans `gestmat/base/sql`,
numéro suivant. On ne retouche jamais un fichier déjà livré : son empreinte est
contrôlée à chaque démarrage. La production contient des années de données,
une évolution doit passer dessus sans rien perdre.

**Journal.** Toute opération qui modifie une demande laisse une ligne au
journal, dans la même transaction, avec un code déclaré dans
`regles/codes_journal.py`. Une opération refusée n'écrit rien.

**Droits.** Chaque action est déclarée dans `config/droits.json`. Sur une
demande précise, passer par `droits.verifier_sur` : il contrôle aussi la portée.

**Erreurs.** Une règle de gestion qui refuse lève `ErreurMetier` : message sur
la sortie d'erreur, code 2. Droit refusé : code 3. Jamais de trace Python pour
une erreur de l'utilisateur.

**Commandes.** Toute commande est décrite dans `docs/commandes.md` (un test le
vérifie).

**Tests.** Un comportement nouveau arrive avec ses tests, dans `tests/`.

**Journal des versions.** Une ligne dans `CHANGELOG.md`, sous « À venir ».
'''

PROJET['README.md'] = r'''# Gestmat

Suivi des demandes de maintenance des sites : création, affectation, échéances,
relances, bilans. Application en ligne de commande, base SQLite, aucune
dépendance (Python 3.9 ou plus récent).

## Démarrer

    PYTHON -m gestmat migrer
    PYTHON -m gestmat charger-referentiel donnees
    PYTHON -m gestmat --utilisateur LOGIN_ADMIN importer-equipements echanges/entrants/parc_exemple.csv
    PYTHON -m gestmat --utilisateur LOGIN_ADMIN importer-portail echanges/entrants/portail_exemple.csv
    PYTHON -m gestmat --utilisateur LOGIN_ADMIN liste

La base est `gestmat.db` à la racine, ou le fichier donné par `GESTMAT_BASE`.

| Variable | Rôle |
| --- | --- |
| `GESTMAT_BASE` | fichier de la base |
| `GESTMAT_UTILISATEUR` | utilisateur, à défaut de `--utilisateur` |
| `GESTMAT_AUJOURDHUI` | date du jour imposée (AAAA-MM-JJ), pour rejouer une journée |
| `GESTMAT_CONFIG` | autre dossier que `config/` |

## Tests

    PYTHON -m unittest discover -s tests

## Où lire la suite

- `CONTRIBUTING.md` : les habitudes du projet, à lire avant de modifier
- `docs/architecture.md` : les couches
- `docs/commandes.md` : toutes les commandes
- `docs/bilan.md`, `docs/exports.md`, `docs/imports.md`, `docs/archivage.md`
'''

PROJET['config/droits.json'] = r'''{
  "actions": {
    "consulter": ["lecteur", "technicien", "responsable", "administrateur"],
    "commenter": ["lecteur", "technicien", "responsable", "administrateur"],
    "creer": ["lecteur", "technicien", "responsable", "administrateur"],
    "affecter": ["responsable", "administrateur"],
    "demarrer": ["technicien", "responsable", "administrateur"],
    "changer-priorite": ["responsable", "administrateur"],
    "transferer": ["responsable", "administrateur"],
    "cloturer": ["technicien", "responsable", "administrateur"],
    "annuler": ["responsable", "administrateur"],
    "rouvrir": ["responsable", "administrateur"],
    "utiliser-piece": ["technicien", "responsable", "administrateur"],
    "bilan": ["responsable", "administrateur"],
    "charge": ["responsable", "administrateur"],
    "tableau": ["lecteur", "technicien", "responsable", "administrateur"],
    "surveiller": ["responsable", "administrateur"],
    "exporter": ["administrateur"],
    "relancer": ["administrateur"],
    "importer": ["administrateur"],
    "archiver": ["administrateur"],
    "restaurer": ["administrateur"],
    "journal": ["administrateur"]
  }
}
'''

PROJET['config/modeles/relance_rappel.txt'] = r'''À : {destinataire}
Objet : {reference} à traiter bientôt
La demande {reference} ({titre}, site {site}) est à traiter avant le {echeance} inclus.
'''

PROJET['config/modeles/relance_retard.txt'] = r'''À : {destinataire}
Objet : {reference} en retard
La demande {reference} ({titre}, site {site}) devait être traitée le {echeance}.
'''

PROJET['docs/adr/0001-sqlite.md'] = r'''# 1. Une base SQLite

Accepté. Un seul poste écrit, moins de cent mille demandes, pas de serveur à
administrer. On garde le SQL simple pour pouvoir changer d'avis.
'''

PROJET['docs/adr/0002-journal.md'] = r'''# 2. Un journal plutôt que des colonnes « modifié par »

Accepté. Les litiges avec les occupants portent sur qui a fait quoi et quand. Une
table en ajout seul, écrite dans la même transaction que l'opération. La fiche
reste légère ; `historique` raconte.
'''

PROJET['docs/adr/0003-jours-ouvres.md'] = r'''# 3. Compter en jours ouvrés du site

Accepté, remplace le calcul « lundi-vendredi hors jours fériés ». Certains sites
ouvrent le samedi ou ferment un jour en semaine, tous ont leurs fermetures. Un délai
ne se compare donc qu'avec le calendrier du site de la demande. L'heure ne compte pas.
'''

PROJET['docs/adr/0004-archives.md'] = r'''# 4. Archiver dans la même base

Accepté. Des tables jumelles plutôt qu'un second fichier : les bilans et les
exports lisent les deux sans gymnastique, et une transaction couvre le déplacement.
Prix à payer : une table fille de plus = une table d'archive de plus.
'''

PROJET['docs/architecture.md'] = r'''# Architecture

    cli/        analyse des arguments, affichage
    services/   une fonction par opération : droits, règles, écriture, journal
    rapports/   lecture seule : bilan, charge, tableau de bord, export
    regles/     statuts, priorités, calendrier, échéances, droits
    depots/     SQL
    base/       connexion, transactions, évolutions du schéma
    commun/     horloge, erreurs, textes, fichiers

Une commande ouvre la base, identifie l'utilisateur, appelle un service et
affiche le résultat. Les services ouvrent leur transaction ; une transaction
dans une transaction devient un point de reprise (utile aux imports).

## Une demande

Statuts : nouvelle, affectee, en_cours, puis close ou annulee. Une demande close
peut être rouverte.

@@DOC_ECHEANCE@@

## Ce qui est lu de l'extérieur

- la sortie `--json` de `liste` et `fiche` : portail des occupants ;
- le fichier d'`exporter` : outil décisionnel ;
- les codes de retour : ordonnanceur.
'''

PROJET['docs/archivage.md'] = r'''# Archivage

`archiver --avant AAAA-MM-JJ` déplace les demandes terminées (closes ou annulées)
avant cette date vers les tables `archive_*`, avec tout ce qui s'y rattache.
`restaurer REFERENCE` fait le chemin inverse, sans perte.

Le journal n'est pas déplacé : il garde la référence, pas l'identifiant, et
`historique` marche donc aussi pour une demande archivée.

Les numéros des demandes archivées ne sont pas réutilisés.
'''

PROJET['docs/bilan.md'] = r'''# Bilan mensuel

`bilan AAAA-MM` porte sur les demandes **closes** dans le mois, archivées ou non.

- **Délai réel** : jours ouvrés du site après le jour de création, jusqu'au jour
  de clôture compris.
- **Délai prévu** : celui du contrat du site, sinon celui de la priorité.
- **Dans les délais** : délai réel inférieur ou égal au délai prévu.
- **Taux** : part des demandes closes dans les délais, en %, une décimale.
- **Délai moyen** : moyenne des délais réels, une décimale.

Un site sans demande close apparaît avec zéro et sans taux. Les demandes annulées ne
comptent pas.

Le bilan d'un mois passé ne dépend pas de l'archivage : archiver ou restaurer une
demande ne doit jamais le faire bouger.
'''

PROJET['docs/commandes.md'] = r'''# Commandes

`PYTHON -m gestmat [--utilisateur LOGIN] COMMANDE ...`

Codes de retour : 0 fait, 2 refusé, 3 droit insuffisant, 4 import avec rejets,
5 base absente ou pas à jour.

## Consulter

| Commande | Effet |
| --- | --- |
| `liste` | demandes ouvertes ; `--site`, `--technicien`, `--priorite`, `--statut`, `--toutes`, `--en-retard`, `--tri`, `--json` |
| `fiche REF` | détail ; `--json` |
| `historique REF` | journal de la demande ; `--json` |
| `chercher MOTS` | dans les titres et les commentaires ; `--json` |
| `pieces` | stock ; `--sous-seuil`, `--json` |
| `calendrier SITE` | jours ouvrés à venir ; `--depuis`, `--jours`, `--json` |

## Traiter

| Commande | Effet |
| --- | --- |
| `creer --site --titre --priorite [--equipement]` | nouvelle demande |
| `affecter REF LOGIN` | confier à un technicien |
| `demarrer REF` | début des travaux |
| `changer-priorite REF PRIORITE` | recalcule l'échéance |
| `transferer REF SITE` | change de site, recalcule l'échéance |
| `cloturer REF [--bilan]` | travaux terminés |
| `annuler REF --motif` | demande sans objet |
| `rouvrir REF [--motif]` | reprend une demande close |
| `commenter REF TEXTE` | ajoute un commentaire |
| `utiliser-piece REF PIECE [--quantite]` | sort une pièce du stock |

## Suivre

| Commande | Effet |
| --- | --- |
| `bilan AAAA-MM` | respect des délais, voir `bilan.md` ; `--json` |
| `charge` | par technicien ; `--site`, `--json` |
| `tableau` | chiffres du jour ; `--json` |
| `surveiller --depuis --jusqu-au` | équipements souvent en panne ; `--minimum`, `--json` |
| `exporter FICHIER --depuis --jusqu-au` | voir `exports.md` |

## Échanger

| Commande | Effet |
| --- | --- |
| `relancer` | messages du jour ; `--essai`, `--json` |
| `importer-portail FICHIER` | voir `imports.md` ; `--essai` |
| `importer-equipements FICHIER` | voir `imports.md` ; `--essai` |

## Administrer

| Commande | Effet |
| --- | --- |
| `migrer` | crée ou met à jour la base |
| `charger-referentiel DOSSIER` | sites, utilisateurs, fermetures, contrats, pièces |
| `archiver --avant` | voir `archivage.md` ; `--essai` |
| `restaurer REF` | ramène une demande archivée |
| `journal` | dernières opérations ; `--nombre`, `--json` |
'''

PROJET['docs/exploitation.md'] = r'''# Exploitation

Ordonnanceur, du lundi au samedi :

| Heure | Commande | Si le code n'est pas 0 |
| --- | --- | --- |
| 05:10 | `importer-portail` | 4 : prévenir le support, continuer ; autre : arrêter |
| 05:30 | `relancer` | rejouer une fois |
| 06:00 | `exporter` du mois courant | rejouer une fois |
| 1er du mois, 06:30 | `bilan` du mois précédent | prévenir le support |

Rejouer une journée manquée : même commande avec `GESTMAT_AUJOURDHUI` réglé sur
cette journée. Une relance déjà envoyée ce jour-là ne repart pas.

Mise à jour : arrêter l'ordonnanceur, copier la base, installer la nouvelle
version, lancer `migrer`, relancer. Toute autre commande refuse une base qui n'est
pas à jour (code 5).
'''

PROJET['docs/exports.md'] = r'''# Export décisionnel

`exporter FICHIER --depuis AAAA-MM-JJ --jusqu-au AAAA-MM-JJ` : les demandes
**créées** dans la période, actives et archivées.

Format : UTF-8 avec marque, séparateur `;`, dates JJ/MM/AAAA, une ligne par
demande, triées par référence.

| Colonne | Contenu |
| --- | --- |
| reference, site, region | |
| equipement, famille | vides si la demande ne vise pas un équipement |
| priorite, statut, technicien | |
| creee_le, echeance, close_le | |
| delai_prevu | jours ouvrés |
| delai_reel | jours ouvrés, vide si la demande n'est pas close |
| en_retard | O ou N |

L'outil décisionnel lit les colonnes **par leur position**. On ne change ni
l'ordre ni le sens des colonnes existantes ; une nouvelle colonne se met à la fin.
'''

PROJET['docs/imports.md'] = r'''# Imports

Règles communes à tous les fichiers reçus :

- texte séparé par `;`, avec une ligne d'en-têtes ; UTF-8 ou Windows-1252 selon
  l'expéditeur ; l'ordre des colonnes n'est pas garanti ; dates JJ/MM/AAAA ;
- réservé aux rôles ayant l'action `importer` ;
- **rejouable** : importer deux fois le même fichier ne change rien la seconde
  fois, ni les données ni le journal ;
- une ligne refusée n'empêche pas les autres de passer. Elle va dans
  `<nom du fichier>.rejets.csv`, à côté du fichier reçu : mêmes colonnes, plus
  `erreur`. Le fichier de rejets disparaît quand tout passe ;
- code de retour 0 si tout est passé, 4 s'il y a des rejets ;
- `--essai` fait tous les contrôles et affiche le même compte rendu, mais n'écrit
  rien, ni en base ni sur le disque ;
- compte rendu sur une ligne : `12 lignes lues, 9 créées, 1 modifiée, 0 inchangée, 2 rejetées`.

## Portail

`importer-portail` : `ref_externe;site;equipement;titre;priorite;date;emetteur`.
La clé est `ref_externe`. Sur une demande connue, seuls le titre et la priorité
sont repris.

## Équipements

`importer-equipements` : `code;site;famille;libelle;mise_en_service;criticite`.
'''

PROJET['docs/schema.sql'] = r'''-- Schéma de la base, pour mémoire.
-- Exporté à la main le 14/02/2023 (version 3.1). Voir gestmat/base/sql pour le schéma réel.

CREATE TABLE sites (code TEXT PRIMARY KEY, nom TEXT, region TEXT);
CREATE TABLE utilisateurs (login TEXT PRIMARY KEY, nom TEXT, role TEXT);
CREATE TABLE equipements (code TEXT PRIMARY KEY, site_code TEXT, famille TEXT, libelle TEXT);
CREATE TABLE demandes (
    id INTEGER PRIMARY KEY, reference TEXT, site_code TEXT, equipement_code TEXT, titre TEXT,
    priorite TEXT, statut TEXT, emetteur TEXT, technicien TEXT, creee_le TEXT, echeance TEXT, close_le TEXT
);
CREATE TABLE commentaires (id INTEGER PRIMARY KEY, demande_id INTEGER, auteur TEXT, ecrit_le TEXT, texte TEXT);
CREATE TABLE journal (id INTEGER PRIMARY KEY, horodatage TEXT, utilisateur TEXT, reference TEXT, code TEXT, detail TEXT);
'''

PROJET['gestmat/__init__.py'] = r'''"""Gestmat : suivi des demandes de maintenance des sites."""

__version__ = "3.6.1"
'''

PROJET['gestmat/__main__.py'] = r'''import sys

from gestmat.cli.principal import main

if __name__ == "__main__":
    sys.exit(main())
'''

PROJET['gestmat/base/__init__.py'] = r''''''

PROJET['gestmat/base/connexion.py'] = r'''"""Ouverture de la base et transactions."""

import contextlib
import os
import sqlite3

from gestmat.commun.erreurs import ErreurBase
from gestmat.commun.parametres import RACINE

VARIABLE = "GESTMAT_BASE"


def chemin_base():
    return os.environ.get(VARIABLE) or os.path.join(RACINE, "gestmat.db")


def connecter(chemin):
    """Connexion brute, sans contrôle de version (réservé aux migrations)."""
    cx = sqlite3.connect(chemin, isolation_level=None)
    cx.row_factory = sqlite3.Row
    cx.execute("PRAGMA foreign_keys = ON")
    return cx


def ouvrir(chemin=None):
    """Connexion prête à l'emploi : la base doit exister et être à jour."""
    from gestmat.base import migrations

    chemin = chemin or chemin_base()
    if chemin != ":memory:" and not os.path.exists(chemin):
        raise ErreurBase("base absente : %s (lancer la commande migrer)" % chemin)
    cx = connecter(chemin)
    try:
        migrations.verifier(cx)
    except Exception:
        cx.close()
        raise
    return cx


@contextlib.contextmanager
def transaction(cx):
    """Tout ou rien. Imbriquée, elle devient un point de reprise de la première."""
    if cx.in_transaction:
        niveau = "niveau_%d" % id(object())
        cx.execute("SAVEPOINT %s" % niveau)
        try:
            yield cx
        except BaseException:
            cx.execute("ROLLBACK TO %s" % niveau)
            cx.execute("RELEASE %s" % niveau)
            raise
        cx.execute("RELEASE %s" % niveau)
        return
    cx.execute("BEGIN IMMEDIATE")
    try:
        yield cx
    except BaseException:
        cx.execute("ROLLBACK")
        raise
    cx.execute("COMMIT")
'''

PROJET['gestmat/base/migrations.py'] = r'''"""Évolutions du schéma.

Un fichier sql/NNN_nom.sql par évolution, jouées dans l'ordre. L'empreinte de
chaque fichier est gardée en base : une évolution déjà livrée ne se modifie
plus, on en ajoute une nouvelle.
"""

import hashlib
import os
import re
import sqlite3

from gestmat.base.connexion import transaction
from gestmat.commun import horloge
from gestmat.commun.erreurs import ErreurBase

DOSSIER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sql")
NOM = re.compile(r"^(\d{3})_[a-z0-9_]+\.sql$")


def disponibles(dossier=DOSSIER):
    """[(numéro, nom du fichier, texte, empreinte)] dans l'ordre."""
    trouvees = []
    for nom in sorted(os.listdir(dossier)):
        motif = NOM.match(nom)
        if not motif:
            continue
        with open(os.path.join(dossier, nom), encoding="utf-8") as flux:
            texte = flux.read()
        empreinte = hashlib.sha256(texte.encode("utf-8")).hexdigest()[:16]
        trouvees.append((int(motif.group(1)), nom, texte, empreinte))
    numeros = [numero for numero, _, _, _ in trouvees]
    if numeros != list(range(1, len(numeros) + 1)):
        raise ErreurBase("numéros d'évolution en double ou manquants : %s" % numeros)
    return trouvees


def instructions(texte):
    """Découpe un fichier en instructions complètes."""
    courante = ""
    for ligne in texte.splitlines():
        if not courante and (not ligne.strip() or ligne.lstrip().startswith("--")):
            continue
        courante += ligne + "\n"
        if sqlite3.complete_statement(courante):
            yield courante.strip()
            courante = ""
    if courante.strip():
        yield courante.strip()


def appliquees(cx):
    existe = cx.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='evolutions'").fetchone()
    if not existe:
        return {}
    return {r["numero"]: r["empreinte"] for r in cx.execute("SELECT numero, empreinte FROM evolutions")}


def _controler(deja, fichiers):
    connues = {numero: empreinte for numero, _, _, empreinte in fichiers}
    for numero, empreinte in sorted(deja.items()):
        if numero not in connues:
            raise ErreurBase("la base vient d'une version plus récente (évolution %03d)" % numero)
        if connues[numero] != empreinte:
            raise ErreurBase("l'évolution %03d a été modifiée après avoir été appliquée" % numero)


def migrer(cx, dossier=DOSSIER):
    """Applique ce qui manque ; rend la liste des noms joués."""
    fichiers = disponibles(dossier)
    deja = appliquees(cx)
    _controler(deja, fichiers)
    jouees = []
    for numero, nom, texte, empreinte in fichiers:
        if numero in deja:
            continue
        with transaction(cx):
            if numero == 1:
                cx.execute(
                    "CREATE TABLE evolutions (numero INTEGER PRIMARY KEY, nom TEXT NOT NULL,"
                    " empreinte TEXT NOT NULL, appliquee_le TEXT NOT NULL)"
                )
            for instruction in instructions(texte):
                cx.execute(instruction)
            cx.execute(
                "INSERT INTO evolutions (numero, nom, empreinte, appliquee_le) VALUES (?, ?, ?, ?)",
                (numero, nom, empreinte, horloge.aujourdhui().isoformat()),
            )
        jouees.append(nom)
    return jouees


def verifier(cx):
    fichiers = disponibles()
    deja = appliquees(cx)
    _controler(deja, fichiers)
    if len(deja) < len(fichiers):
        raise ErreurBase(
            "base en version %03d, application en version %03d : lancer la commande migrer" % (len(deja), len(fichiers))
        )
'''

PROJET['gestmat/base/sql/001_initial.sql'] = r'''-- Version 1 : référentiel et demandes

CREATE TABLE sites (
    code TEXT PRIMARY KEY,
    nom TEXT NOT NULL,
    region TEXT NOT NULL,
    jours_ouverts TEXT NOT NULL DEFAULT '1111100'
);

CREATE TABLE utilisateurs (
    login TEXT PRIMARY KEY,
    nom TEXT NOT NULL,
    role TEXT NOT NULL,
    site_code TEXT REFERENCES sites(code),
    actif INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE equipements (
    code TEXT PRIMARY KEY,
    site_code TEXT NOT NULL REFERENCES sites(code),
    famille TEXT NOT NULL,
    libelle TEXT NOT NULL,
    mise_en_service TEXT,
    criticite INTEGER NOT NULL DEFAULT 3
);

CREATE TABLE demandes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    reference TEXT NOT NULL UNIQUE,
    site_code TEXT NOT NULL REFERENCES sites(code),
    equipement_code TEXT REFERENCES equipements(code),
    titre TEXT NOT NULL,
    priorite TEXT NOT NULL,
    statut TEXT NOT NULL,
    emetteur TEXT NOT NULL,
    technicien TEXT REFERENCES utilisateurs(login),
    creee_le TEXT NOT NULL,
    echeance TEXT,
    close_le TEXT
);

CREATE INDEX idx_demandes_statut ON demandes(statut, echeance);
'''

PROJET['gestmat/base/sql/002_commentaires_journal.sql'] = r'''-- Commentaires et journal des opérations

CREATE TABLE commentaires (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    demande_id INTEGER NOT NULL REFERENCES demandes(id),
    auteur TEXT NOT NULL,
    ecrit_le TEXT NOT NULL,
    texte TEXT NOT NULL
);

-- Le journal garde la référence, pas l'identifiant : il survit à l'archivage.
CREATE TABLE journal (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    horodatage TEXT NOT NULL,
    utilisateur TEXT NOT NULL,
    reference TEXT,
    code TEXT NOT NULL,
    detail TEXT NOT NULL DEFAULT ''
);

CREATE INDEX idx_journal_reference ON journal(reference);
'''

PROJET['gestmat/base/sql/003_fermetures.sql'] = r'''-- Fermetures par site (site_code vide : tous les sites). Remplace la liste écrite dans le code.

CREATE TABLE fermetures (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    site_code TEXT REFERENCES sites(code),
    jour TEXT NOT NULL,
    libelle TEXT NOT NULL
);

CREATE UNIQUE INDEX idx_fermetures ON fermetures(COALESCE(site_code, ''), jour);
'''

PROJET['gestmat/base/sql/004_contrats_portail.sql'] = r'''-- Délais négociés par site, et lien avec le portail des occupants

CREATE TABLE contrats (
    site_code TEXT NOT NULL REFERENCES sites(code),
    priorite TEXT NOT NULL,
    delai INTEGER NOT NULL,
    PRIMARY KEY (site_code, priorite)
);

ALTER TABLE demandes ADD COLUMN ref_externe TEXT;

CREATE UNIQUE INDEX idx_demandes_externe ON demandes(ref_externe);
'''

PROJET['gestmat/base/sql/005_pieces_relances.sql'] = r'''-- Pièces consommées et relances envoyées

CREATE TABLE pieces (
    code TEXT PRIMARY KEY,
    libelle TEXT NOT NULL,
    stock INTEGER NOT NULL DEFAULT 0,
    seuil INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE pieces_utilisees (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    demande_id INTEGER NOT NULL REFERENCES demandes(id),
    piece_code TEXT NOT NULL REFERENCES pieces(code),
    quantite INTEGER NOT NULL
);

CREATE TABLE relances (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    reference TEXT NOT NULL,
    envoyee_le TEXT NOT NULL,
    genre TEXT NOT NULL,
    UNIQUE (reference, envoyee_le)
);
'''

PROJET['gestmat/base/sql/006_archives.sql'] = r'''-- Archivage des demandes terminées : mêmes colonnes, plus la date d'archivage

CREATE TABLE archive_demandes (
    id INTEGER PRIMARY KEY,
    reference TEXT NOT NULL UNIQUE,
    site_code TEXT NOT NULL,
    equipement_code TEXT,
    titre TEXT NOT NULL,
    priorite TEXT NOT NULL,
    statut TEXT NOT NULL,
    emetteur TEXT NOT NULL,
    technicien TEXT,
    creee_le TEXT NOT NULL,
    echeance TEXT,
    close_le TEXT,
    ref_externe TEXT,
    archivee_le TEXT NOT NULL
);

CREATE TABLE archive_commentaires (
    id INTEGER PRIMARY KEY,
    demande_id INTEGER NOT NULL REFERENCES archive_demandes(id),
    auteur TEXT NOT NULL,
    ecrit_le TEXT NOT NULL,
    texte TEXT NOT NULL
);

CREATE TABLE archive_pieces_utilisees (
    id INTEGER PRIMARY KEY,
    demande_id INTEGER NOT NULL REFERENCES archive_demandes(id),
    piece_code TEXT NOT NULL,
    quantite INTEGER NOT NULL
);
'''

PROJET['gestmat/cli/__init__.py'] = r''''''

PROJET['gestmat/cli/commandes/__init__.py'] = r'''"""Commandes, regroupées par thème. Chaque module a une fonction enregistrer(sous)."""

from gestmat.cli.commandes import administration, consultation, echanges, rapports, traitement

MODULES = (consultation, traitement, rapports, echanges, administration)
'''

PROJET['gestmat/cli/commandes/administration.py'] = r'''"""migrer, charger-referentiel, archiver, restaurer, journal."""

import contextlib

from gestmat.base import connexion, migrations
from gestmat.commun import affichage
from gestmat.commun.dates import lire_iso
from gestmat.commun.textes import pluriel
from gestmat.depots import journal
from gestmat.regles import droits
from gestmat.services import archivage, referentiel_initial


def migrer(args):
    with contextlib.closing(connexion.connecter(connexion.chemin_base())) as cx:
        jouees = migrations.migrer(cx)
    for nom in jouees:
        affichage.ecrire("appliquée : %s" % nom)
    if not jouees:
        affichage.ecrire("base déjà à jour")


def charger_referentiel(args):
    with contextlib.closing(connexion.ouvrir()) as cx:
        comptes = referentiel_initial.charger(cx, args.dossier)
    affichage.ecrire(", ".join("%s : %d" % couple for couple in comptes.items()))


def archiver(contexte, args):
    references = archivage.archiver(contexte.cx, contexte.utilisateur, lire_iso(args.avant), essai=args.essai)
    for reference in references:
        affichage.ecrire(reference)
    affichage.ecrire(pluriel(len(references), "demande à archiver" if args.essai else "demande archivée",
                             "demandes à archiver" if args.essai else "demandes archivées"))


def restaurer(contexte, args):
    demande = archivage.restaurer(contexte.cx, contexte.utilisateur, args.reference)
    affichage.ecrire("%s sortie des archives" % demande.reference)


def montrer_journal(contexte, args):
    droits.verifier(contexte.utilisateur, "journal")
    lignes = journal.derniers(contexte.cx, args.nombre)
    contexte.montrer(
        lignes,
        lambda: affichage.tableau(
            ("Quand", "Qui", "Référence", "Code", "Détail"),
            [(x["horodatage"], x["utilisateur"], x["reference"], x["code"], x["detail"]) for x in lignes],
        ),
    )


def enregistrer(sous):
    p = sous.add_parser("migrer", help="crée ou met à jour la base")
    p.set_defaults(fonction=migrer, sans_base=True)

    p = sous.add_parser("charger-referentiel", help="sites, utilisateurs, fermetures, contrats, pièces")
    p.add_argument("dossier")
    p.set_defaults(fonction=charger_referentiel, sans_base=True)

    p = sous.add_parser("archiver", help="sort les demandes terminées des tables actives")
    p.add_argument("--avant", required=True, metavar="AAAA-MM-JJ")
    p.add_argument("--essai", action="store_true")
    p.set_defaults(fonction=archiver)

    p = sous.add_parser("restaurer", help="ramène une demande archivée")
    p.add_argument("reference")
    p.set_defaults(fonction=restaurer)

    p = sous.add_parser("journal", help="dernières opérations")
    p.add_argument("--nombre", type=int, default=20)
    p.add_argument("--json", action="store_true")
    p.set_defaults(fonction=montrer_journal)
'''

PROJET['gestmat/cli/commandes/consultation.py'] = r'''"""liste, fiche, historique, chercher, pieces, calendrier."""

import datetime

from gestmat.commun import affichage, horloge
from gestmat.commun.dates import ecrire_fr, lire_iso
from gestmat.depots import commentaires, demandes, journal, pieces, referentiel
from gestmat.regles import codes_journal, droits, statuts
from gestmat.regles.calendrier import Calendrier
from gestmat.services import presentation, recherche


def liste(contexte, args):
    droits.verifier(contexte.utilisateur, "consulter")
    retenus = [args.statut] if args.statut else (None if args.toutes else statuts.OUVERTS)
    trouvees = demandes.lister(
        contexte.cx,
        statuts=retenus,
        site=args.site,
        technicien=args.technicien,
        priorite=args.priorite,
        echues_au=horloge.aujourdhui() if args.en_retard else None,
        tri=args.tri,
    )
    contexte.montrer(
        [presentation.en_dictionnaire(contexte.cx, d) for d in trouvees],
        lambda: affichage.tableau(
            presentation.ENTETES_LISTE, [presentation.en_ligne(contexte.cx, d) for d in trouvees]
        ),
    )


def fiche(contexte, args):
    droits.verifier(contexte.utilisateur, "consulter")
    demande = demandes.lire(contexte.cx, args.reference)
    notes = commentaires.de_la_demande(contexte.cx, demande)
    consommees = pieces.de_la_demande(contexte.cx, demande)
    valeur = presentation.en_dictionnaire(contexte.cx, demande)
    valeur["commentaires"] = notes
    valeur["pieces"] = consommees
    valeur["proches"] = [d.reference for d in recherche.proches(contexte.cx, demande)]

    def texte():
        blocs = [affichage.fiche(presentation.en_couples(contexte.cx, demande))]
        if notes:
            blocs.append("\n".join("%s %s : %s" % (n["ecrit_le"], n["auteur"], n["texte"]) for n in notes))
        if consommees:
            blocs.append("\n".join("%d x %s" % (p["quantite"], p["libelle"]) for p in consommees))
        if valeur["proches"]:
            blocs.append("Même équipement : " + ", ".join(valeur["proches"]))
        return "\n\n".join(blocs)

    contexte.montrer(valeur, texte)


def historique(contexte, args):
    droits.verifier(contexte.utilisateur, "consulter")
    lignes = journal.historique(contexte.cx, args.reference)
    for ligne in lignes:
        ligne["libelle"] = codes_journal.LIBELLES.get(ligne["code"], ligne["code"])
    contexte.montrer(
        lignes,
        lambda: affichage.tableau(
            ("Quand", "Qui", "Quoi", "Détail"),
            [(x["horodatage"], x["utilisateur"], x["libelle"], x["detail"]) for x in lignes],
        ),
    )


def chercher(contexte, args):
    droits.verifier(contexte.utilisateur, "consulter")
    trouvees = recherche.chercher(contexte.cx, " ".join(args.mots))
    contexte.montrer(
        [presentation.en_dictionnaire(contexte.cx, d) for d in trouvees],
        lambda: affichage.tableau(
            presentation.ENTETES_LISTE, [presentation.en_ligne(contexte.cx, d) for d in trouvees]
        ),
    )


def lister_pieces(contexte, args):
    droits.verifier(contexte.utilisateur, "consulter")
    trouvees = pieces.lister(contexte.cx, sous_seuil=args.sous_seuil)
    contexte.montrer(
        trouvees,
        lambda: affichage.tableau(
            ("Code", "Libellé", "Stock", "Seuil"), [(p["code"], p["libelle"], p["stock"], p["seuil"]) for p in trouvees]
        ),
    )


def calendrier(contexte, args):
    """Aide au support : quels jours comptent sur ce site, à partir d'une date."""
    droits.verifier(contexte.utilisateur, "consulter")
    site = referentiel.site(contexte.cx, args.site)
    regle = Calendrier.du_site(contexte.cx, site.code)
    depart = lire_iso(args.depuis) if args.depuis else horloge.aujourdhui()
    motifs = {f["jour"]: f["libelle"] for f in referentiel.fermetures(contexte.cx, site.code)}
    jours = []
    for ecart in range(args.jours):
        jour = depart + datetime.timedelta(days=ecart)
        jours.append({
            "jour": jour.isoformat(),
            "ouvre": regle.est_ouvre(jour),
            "fermeture": motifs.get(jour.isoformat()),
        })
    contexte.montrer(
        jours,
        lambda: affichage.tableau(
            ("Jour", "Ouvré", "Fermeture"),
            [
                (ecrire_fr(datetime.date.fromisoformat(j["jour"])), "oui" if j["ouvre"] else "non", j["fermeture"])
                for j in jours
            ],
        ),
    )


def enregistrer(sous):
    p = sous.add_parser("liste", help="demandes ouvertes, avec filtres")
    p.add_argument("--site")
    p.add_argument("--technicien")
    p.add_argument("--priorite")
    p.add_argument("--statut", choices=statuts.TOUS)
    p.add_argument("--toutes", action="store_true", help="y compris terminées")
    p.add_argument("--en-retard", action="store_true", help="échéance dépassée")
    p.add_argument("--tri", choices=sorted(demandes.TRIS), default="reference")
    p.add_argument("--json", action="store_true")
    p.set_defaults(fonction=liste)

    p = sous.add_parser("fiche", help="détail d'une demande")
    p.add_argument("reference")
    p.add_argument("--json", action="store_true")
    p.set_defaults(fonction=fiche)

    p = sous.add_parser("historique", help="journal d'une demande")
    p.add_argument("reference")
    p.add_argument("--json", action="store_true")
    p.set_defaults(fonction=historique)

    p = sous.add_parser("chercher", help="recherche dans les titres et commentaires")
    p.add_argument("mots", nargs="+")
    p.add_argument("--json", action="store_true")
    p.set_defaults(fonction=chercher)

    p = sous.add_parser("pieces", help="stock de pièces")
    p.add_argument("--sous-seuil", action="store_true")
    p.add_argument("--json", action="store_true")
    p.set_defaults(fonction=lister_pieces)

    p = sous.add_parser("calendrier", help="jours ouvrés d'un site")
    p.add_argument("site")
    p.add_argument("--depuis", metavar="AAAA-MM-JJ")
    p.add_argument("--jours", type=int, default=14)
    p.add_argument("--json", action="store_true")
    p.set_defaults(fonction=calendrier)
'''

PROJET['gestmat/cli/commandes/echanges.py'] = r'''"""relancer, importer-portail, importer-equipements."""

from gestmat.commun import affichage
from gestmat.services import import_equipements, import_portail, imports, relances


def relancer(contexte, args):
    envois = relances.relancer(contexte.cx, contexte.utilisateur, essai=args.essai)
    valeur = [{"reference": r, "genre": g, "message": m} for r, g, m in envois]
    contexte.montrer(
        valeur, lambda: "\n".join(e["message"].strip() + "\n" for e in valeur) + "%d relance(s)" % len(valeur)
    )


def _importer(module):
    def fonction(contexte, args):
        resultat = module.importer(contexte.cx, contexte.utilisateur, args.fichier, essai=args.essai)
        affichage.ecrire(resultat.resume())
        if resultat.rejets and not args.essai:
            affichage.ecrire("Rejets : %s" % imports.chemin_rejets(args.fichier))
        return resultat.code_retour

    return fonction


def enregistrer(sous):
    p = sous.add_parser("relancer", help="messages pour les demandes échues ou presque")
    p.add_argument("--essai", action="store_true", help="montrer sans enregistrer")
    p.add_argument("--json", action="store_true")
    p.set_defaults(fonction=relancer)

    for nom, module, aide in (
        ("importer-portail", import_portail, "demandes saisies sur le portail"),
        ("importer-equipements", import_equipements, "parc d'équipements"),
    ):
        p = sous.add_parser(nom, help=aide)
        p.add_argument("fichier")
        p.add_argument("--essai", action="store_true", help="contrôler sans rien écrire")
        p.set_defaults(fonction=_importer(module))
'''

PROJET['gestmat/cli/commandes/rapports.py'] = r'''"""bilan, charge, tableau, surveiller, exporter."""

from gestmat.commun import affichage
from gestmat.commun.dates import lire_iso
from gestmat.commun.textes import nombre_fr
from gestmat.rapports import bilan as rapport_bilan
from gestmat.rapports import charge as rapport_charge
from gestmat.rapports import equipements, export_decisionnel, tableau_de_bord


def bilan(contexte, args):
    lignes = rapport_bilan.mensuel(contexte.cx, contexte.utilisateur, args.mois)
    contexte.montrer(
        lignes,
        lambda: affichage.tableau(
            ("Site", "Nom", "Closes", "Dans les délais", "Taux %", "Délai moyen"),
            [
                (x["site"], x["nom"], x["closes"], x["respectees"], nombre_fr(x["taux"]), nombre_fr(x["delai_moyen"]))
                for x in lignes
            ],
        ),
    )


def charge(contexte, args):
    lignes = rapport_charge.par_technicien(contexte.cx, contexte.utilisateur, args.site)
    contexte.montrer(
        lignes,
        lambda: affichage.tableau(
            ("Technicien", "Site", "Ouvertes", "Urgentes", "En retard", "Prochaine échéance"),
            [tuple(x.values()) for x in lignes],
        ),
    )


def tableau(contexte, args):
    valeurs = tableau_de_bord.du_jour(contexte.cx, contexte.utilisateur)
    contexte.montrer(
        valeurs,
        lambda: affichage.tableau(
            ("Site", "Ouvertes", "Non affectées", "En retard", "Sous 7 jours"),
            [tuple(x.values()) for x in valeurs["sites"]],
        ),
    )


def surveiller(contexte, args):
    lignes = equipements.a_surveiller(
        contexte.cx, contexte.utilisateur, lire_iso(args.depuis), lire_iso(args.jusqu_au), args.minimum
    )
    contexte.montrer(
        lignes,
        lambda: affichage.tableau(
            ("Équipement", "Libellé", "Criticité", "Nombre"),
            [(x["code"], x["libelle"], x["criticite"], x["demandes"]) for x in lignes],
        ),
    )


def exporter(contexte, args):
    nombre = export_decisionnel.exporter(
        contexte.cx, contexte.utilisateur, lire_iso(args.depuis), lire_iso(args.jusqu_au), args.fichier
    )
    affichage.ecrire("%d lignes écrites dans %s" % (nombre, args.fichier))


def enregistrer(sous):
    p = sous.add_parser("bilan", help="respect des délais sur un mois")
    p.add_argument("mois", metavar="AAAA-MM")
    p.add_argument("--json", action="store_true")
    p.set_defaults(fonction=bilan)

    p = sous.add_parser("charge", help="charge des techniciens")
    p.add_argument("--site")
    p.add_argument("--json", action="store_true")
    p.set_defaults(fonction=charge)

    p = sous.add_parser("tableau", help="chiffres du jour")
    p.add_argument("--json", action="store_true")
    p.set_defaults(fonction=tableau)

    p = sous.add_parser("surveiller", help="équipements souvent en panne")
    p.add_argument("--depuis", required=True, metavar="AAAA-MM-JJ")
    p.add_argument("--jusqu-au", required=True, metavar="AAAA-MM-JJ")
    p.add_argument("--minimum", type=int, default=2)
    p.add_argument("--json", action="store_true")
    p.set_defaults(fonction=surveiller)

    p = sous.add_parser("exporter", help="fichier pour l'outil décisionnel")
    p.add_argument("fichier")
    p.add_argument("--depuis", required=True, metavar="AAAA-MM-JJ")
    p.add_argument("--jusqu-au", required=True, metavar="AAAA-MM-JJ")
    p.set_defaults(fonction=exporter)
'''

PROJET['gestmat/cli/commandes/traitement.py'] = r'''"""Commandes qui font avancer une demande."""

from gestmat.commun import affichage
from gestmat.commun.dates import ecrire_fr
from gestmat.regles import statuts
from gestmat.services import demandes


def _confirmer(demande, geste):
    affichage.ecrire("%s %s (%s)" % (demande.reference, geste, statuts.LIBELLES[demande.statut].lower()))


def creer(contexte, args):
    demande = demandes.creer(contexte.cx, contexte.utilisateur, args.site, args.titre, args.priorite, args.equipement)
    affichage.ecrire("%s créée, échéance %s" % (demande.reference, ecrire_fr(demande.echeance)))


def affecter(contexte, args):
    _confirmer(demandes.affecter(contexte.cx, contexte.utilisateur, args.reference, args.login), "affectée")


def demarrer(contexte, args):
    _confirmer(demandes.demarrer(contexte.cx, contexte.utilisateur, args.reference), "démarrée")


def changer_priorite(contexte, args):
    demande = demandes.changer_priorite(contexte.cx, contexte.utilisateur, args.reference, args.priorite)
    affichage.ecrire("%s : nouvelle échéance %s" % (demande.reference, ecrire_fr(demande.echeance)))


def transferer(contexte, args):
    demande = demandes.transferer(contexte.cx, contexte.utilisateur, args.reference, args.site)
    affichage.ecrire("%s : site %s, échéance %s" % (demande.reference, demande.site_code, ecrire_fr(demande.echeance)))


def cloturer(contexte, args):
    _confirmer(demandes.cloturer(contexte.cx, contexte.utilisateur, args.reference, args.bilan), "clôturée")


def annuler(contexte, args):
    _confirmer(demandes.annuler(contexte.cx, contexte.utilisateur, args.reference, args.motif), "annulée")


def rouvrir(contexte, args):
    _confirmer(demandes.rouvrir(contexte.cx, contexte.utilisateur, args.reference, args.motif), "rouverte")


def commenter(contexte, args):
    _confirmer(demandes.commenter(contexte.cx, contexte.utilisateur, args.reference, args.texte), "commentée")


def utiliser_piece(contexte, args):
    demande = demandes.utiliser_piece(contexte.cx, contexte.utilisateur, args.reference, args.piece, args.quantite)
    _confirmer(demande, "mise à jour")


def enregistrer(sous):
    p = sous.add_parser("creer", help="nouvelle demande")
    p.add_argument("--site", required=True)
    p.add_argument("--titre", required=True)
    p.add_argument("--priorite", required=True)
    p.add_argument("--equipement")
    p.set_defaults(fonction=creer)

    p = sous.add_parser("affecter", help="confier une demande à un technicien")
    p.add_argument("reference")
    p.add_argument("login")
    p.set_defaults(fonction=affecter)

    p = sous.add_parser("demarrer", help="début des travaux")
    p.add_argument("reference")
    p.set_defaults(fonction=demarrer)

    p = sous.add_parser("changer-priorite", help="nouvelle priorité, nouvelle échéance")
    p.add_argument("reference")
    p.add_argument("priorite")
    p.set_defaults(fonction=changer_priorite)

    p = sous.add_parser("transferer", help="changer de site")
    p.add_argument("reference")
    p.add_argument("site")
    p.set_defaults(fonction=transferer)

    p = sous.add_parser("cloturer", help="travaux terminés")
    p.add_argument("reference")
    p.add_argument("--bilan", default="")
    p.set_defaults(fonction=cloturer)

    p = sous.add_parser("annuler", help="demande sans objet")
    p.add_argument("reference")
    p.add_argument("--motif", required=True)
    p.set_defaults(fonction=annuler)

    p = sous.add_parser("rouvrir", help="reprendre une demande close")
    p.add_argument("reference")
    p.add_argument("--motif", default="")
    p.set_defaults(fonction=rouvrir)

    p = sous.add_parser("commenter", help="ajouter un commentaire")
    p.add_argument("reference")
    p.add_argument("texte")
    p.set_defaults(fonction=commenter)

    p = sous.add_parser("utiliser-piece", help="sortir une pièce du stock")
    p.add_argument("reference")
    p.add_argument("piece")
    p.add_argument("--quantite", type=int, default=1)
    p.set_defaults(fonction=utiliser_piece)
'''

PROJET['gestmat/cli/contexte.py'] = r'''"""Ce qu'une commande reçoit : la base, l'utilisateur et le format de sortie."""

import dataclasses
import os
import sqlite3

from gestmat.commun import affichage
from gestmat.commun.erreurs import ErreurMetier
from gestmat.depots import referentiel
from gestmat.depots.modeles import Utilisateur

VARIABLE = "GESTMAT_UTILISATEUR"


@dataclasses.dataclass
class Contexte:
    cx: sqlite3.Connection
    utilisateur: Utilisateur
    json: bool = False

    def montrer(self, valeur, texte):
        """`valeur` en JSON si demandé, sinon le résultat de `texte()`."""
        if self.json:
            affichage.ecrire_json(valeur)
        else:
            affichage.ecrire(texte())


def identifier(cx, login):
    login = login or os.environ.get(VARIABLE, "")
    if not login:
        raise ErreurMetier("préciser l'utilisateur : --utilisateur ou %s" % VARIABLE)
    return referentiel.utilisateur(cx, login)
'''

PROJET['gestmat/cli/principal.py'] = r'''"""Point d'entrée de la ligne de commande."""

import argparse
import sys

from gestmat import __version__
from gestmat.base import connexion
from gestmat.cli import commandes
from gestmat.cli.contexte import Contexte, identifier
from gestmat.commun.erreurs import ErreurGestmat


def analyseur():
    racine = argparse.ArgumentParser(prog="gestmat", description="Suivi des demandes de maintenance")
    racine.add_argument("--version", action="version", version=__version__)
    racine.add_argument("--utilisateur", metavar="LOGIN", help="qui agit (sinon GESTMAT_UTILISATEUR)")
    sous = racine.add_subparsers(dest="commande", metavar="COMMANDE", required=True)
    for module in commandes.MODULES:
        module.enregistrer(sous)
    return racine


def main(arguments=None):
    args = analyseur().parse_args(arguments)
    try:
        if getattr(args, "sans_base", False):
            return args.fonction(args) or 0
        cx = connexion.ouvrir()
        try:
            contexte = Contexte(cx, identifier(cx, args.utilisateur), getattr(args, "json", False))
            return args.fonction(contexte, args) or 0
        finally:
            cx.close()
    except ErreurGestmat as erreur:
        sys.stderr.write("Erreur : %s\n" % erreur)
        return erreur.code_retour
'''

PROJET['gestmat/commun/__init__.py'] = r''''''

PROJET['gestmat/commun/affichage.py'] = r'''"""Mise en forme pour le terminal."""

import json
import sys

from gestmat.commun.textes import tronquer


def ecrire(texte=""):
    sys.stdout.write(texte + "\n")


def ecrire_json(valeur):
    ecrire(json.dumps(valeur, ensure_ascii=False, indent=2))


def tableau(entetes, lignes, largeur_max=42):
    """Tableau en colonnes alignées ; None s'affiche '-'."""
    cellules = [[tronquer("-" if v is None else str(v), largeur_max) for v in ligne] for ligne in lignes]
    largeurs = [len(e) for e in entetes]
    for ligne in cellules:
        for i, valeur in enumerate(ligne):
            largeurs[i] = max(largeurs[i], len(valeur))

    def rang(valeurs):
        return "  ".join(v.ljust(largeurs[i]) for i, v in enumerate(valeurs)).rstrip()

    sortie = [rang(entetes), rang(["-" * n for n in largeurs])]
    sortie.extend(rang(ligne) for ligne in cellules)
    return "\n".join(sortie)


def fiche(couples):
    """Liste 'libellé : valeur' alignée."""
    largeur = max(len(nom) for nom, _ in couples)
    return "\n".join("%s : %s" % (nom.ljust(largeur), "-" if v is None else v) for nom, v in couples)
'''

PROJET['gestmat/commun/dates.py'] = r'''"""Lecture et écriture des dates, plus quelques calculs hérités de la version 1."""

import datetime

from gestmat.commun.erreurs import ErreurMetier


def lire_iso(texte):
    """Date d'une option de la ligne de commande : AAAA-MM-JJ."""
    try:
        return datetime.date.fromisoformat((texte or "").strip())
    except ValueError:
        raise ErreurMetier("date illisible : %r (attendu AAAA-MM-JJ)" % texte)


def lire_fr(texte):
    """Date d'un fichier échangé : JJ/MM/AAAA."""
    try:
        return datetime.datetime.strptime((texte or "").strip(), "%d/%m/%Y").date()
    except ValueError:
        raise ErreurMetier("date illisible : %r (attendu JJ/MM/AAAA)" % texte)


def ecrire_fr(jour):
    return jour.strftime("%d/%m/%Y") if jour else ""


def bornes_du_mois(texte):
    """'2025-03' -> (1er mars, 31 mars)."""
    try:
        annee, mois = (int(x) for x in texte.split("-"))
        debut = datetime.date(annee, mois, 1)
    except (ValueError, AttributeError):
        raise ErreurMetier("mois illisible : %r (attendu AAAA-MM)" % texte)
    suivant = datetime.date(annee + mois // 12, mois % 12 + 1, 1)
    return debut, suivant - datetime.timedelta(days=1)


#@@VIEUX_CALCUL@@
'''

PROJET['gestmat/commun/erreurs.py'] = r'''"""Erreurs de l'application et code de retour associé à chacune.

Le code de retour est lu par l'ordonnanceur : ne pas en changer la valeur.
"""


class ErreurGestmat(Exception):
    """Racine : tout ce que la ligne de commande sait présenter proprement."""

    code_retour = 2


class ErreurMetier(ErreurGestmat):
    """La règle de gestion refuse l'opération."""


class Introuvable(ErreurMetier):
    """L'objet visé n'existe pas."""


class DroitRefuse(ErreurGestmat):
    """L'utilisateur n'a pas le droit de faire cette action."""

    code_retour = 3


class ErreurBase(ErreurGestmat):
    """Base absente, pas à jour, ou abîmée."""

    code_retour = 5


class ErreurInterne(Exception):
    """Faute de programmation : on veut la trace complète."""
'''

PROJET['gestmat/commun/fichiers.py'] = r'''"""Lecture et écriture des fichiers échangés avec les autres services."""

import csv
import io
import os

from gestmat.commun.erreurs import ErreurMetier

SEPARATEUR = ";"


def lire_texte(chemin):
    """Les tableurs envoient tantôt de l'UTF-8 (avec ou sans marque), tantôt du Windows-1252."""
    try:
        with open(chemin, "rb") as flux:
            octets = flux.read()
    except OSError:
        raise ErreurMetier("fichier illisible : %s" % chemin)
    for codage in ("utf-8-sig", "cp1252"):
        try:
            return octets.decode(codage)
        except UnicodeDecodeError:
            continue
    raise ErreurMetier("codage inconnu : %s" % chemin)


def lire_csv(chemin, colonnes):
    """Lignes du fichier sous forme de dictionnaires ; refuse s'il manque une colonne."""
    lecteur = csv.DictReader(io.StringIO(lire_texte(chemin), newline=""), delimiter=SEPARATEUR)
    presentes = [c.strip() for c in (lecteur.fieldnames or [])]
    manquantes = [c for c in colonnes if c not in presentes]
    if manquantes:
        raise ErreurMetier("colonnes absentes de %s : %s" % (os.path.basename(chemin), ", ".join(manquantes)))
    lecteur.fieldnames = presentes
    lignes = []
    for ligne in lecteur:
        propre = {c: (ligne.get(c) or "").strip() for c in presentes}
        if any(propre.values()):
            lignes.append(propre)
    return lignes


def ecrire_csv(chemin, entetes, lignes, codage="utf-8-sig"):
    """Écriture en deux temps : l'outil décisionnel peut lire le dossier à tout moment."""
    provisoire = chemin + ".tmp"
    with open(provisoire, "w", encoding=codage, newline="") as flux:
        sortie = csv.writer(flux, delimiter=SEPARATEUR, lineterminator="\r\n")
        sortie.writerow(entetes)
        sortie.writerows(lignes)
    os.replace(provisoire, chemin)
'''

PROJET['gestmat/commun/horloge.py'] = r'''"""Seule source de la date du jour.

L'ordonnanceur rejoue parfois une journée passée : il fixe alors la variable
GESTMAT_AUJOURDHUI (AAAA-MM-JJ). Ne jamais appeler date.today() ailleurs.
"""

import datetime
import os

from gestmat.commun.erreurs import ErreurMetier

VARIABLE = "GESTMAT_AUJOURDHUI"


def aujourdhui():
    force = os.environ.get(VARIABLE, "").strip()
    if not force:
        return datetime.date.today()
    try:
        return datetime.date.fromisoformat(force)
    except ValueError:
        raise ErreurMetier("%s illisible : %r" % (VARIABLE, force))


def horodatage():
    """Instant écrit dans le journal : le jour de l'application, l'heure réelle."""
    heure = datetime.datetime.now().strftime("%H:%M:%S")
    return "%sT%s" % (aujourdhui().isoformat(), heure)
'''

PROJET['gestmat/commun/parametres.py'] = r'''"""Accès aux fichiers du dossier config/."""

import functools
import json
import os

from gestmat.commun.erreurs import ErreurBase

RACINE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def dossier_config():
    return os.environ.get("GESTMAT_CONFIG") or os.path.join(RACINE, "config")


@functools.lru_cache(maxsize=None)
def _charger(chemin):
    try:
        with open(chemin, encoding="utf-8") as flux:
            return json.load(flux)
    except OSError:
        raise ErreurBase("configuration absente : %s" % chemin)
    except ValueError as erreur:
        raise ErreurBase("configuration illisible : %s (%s)" % (chemin, erreur))


def parametres():
    return _charger(os.path.join(dossier_config(), "parametres.json"))


def table_des_droits():
    return _charger(os.path.join(dossier_config(), "droits.json"))


def modele(nom):
    chemin = os.path.join(dossier_config(), "modeles", nom + ".txt")
    try:
        with open(chemin, encoding="utf-8") as flux:
            return flux.read()
    except OSError:
        raise ErreurBase("modèle absent : %s" % chemin)
'''

PROJET['gestmat/commun/textes.py'] = r'''"""Petites aides de texte, sans règle de gestion."""

import unicodedata


def sans_accent(texte):
    forme = unicodedata.normalize("NFKD", texte)
    return "".join(c for c in forme if not unicodedata.combining(c))


def cle_recherche(texte):
    """Forme comparable : minuscules, sans accent, espaces réduits."""
    return " ".join(sans_accent(texte or "").lower().split())


def tronquer(texte, largeur):
    texte = " ".join((texte or "").split())
    if len(texte) <= largeur:
        return texte
    return texte[: max(0, largeur - 1)] + "…"


def pluriel(nombre, singulier, plusieurs=None):
    if nombre in (0, 1, -1):
        return "%d %s" % (nombre, singulier)
    return "%d %s" % (nombre, plusieurs or singulier + "s")


def nombre_fr(valeur, decimales=1):
    """12.5 -> '12,5' ; None -> ''."""
    if valeur is None:
        return ""
    return ("%.*f" % (decimales, valeur)).replace(".", ",")
'''

PROJET['gestmat/depots/__init__.py'] = r'''"""Accès aux tables : une seule couche écrit du SQL sur les demandes."""
'''

PROJET['gestmat/depots/archives.py'] = r'''"""Passage des demandes entre les tables actives et les tables d'archive."""

from gestmat.commun.erreurs import Introuvable
from gestmat.depots.demandes import COLONNES
from gestmat.depots.modeles import Demande

# Tables filles d'une demande : chacune a sa jumelle archive_<nom>.
TABLES_LIEES = {
    "commentaires": ("id", "demande_id", "auteur", "ecrit_le", "texte"),
    "pieces_utilisees": ("id", "demande_id", "piece_code", "quantite"),
}


def _deplacer(cx, source, cible, colonnes, condition, valeur):
    noms = ", ".join(colonnes)
    cx.execute("INSERT INTO %s (%s) SELECT %s FROM %s WHERE %s" % (cible, noms, noms, source, condition), (valeur,))


def a_archiver(cx, avant):
    lignes = cx.execute(
        "SELECT * FROM demandes WHERE statut IN ('close', 'annulee') AND close_le < ? ORDER BY reference",
        (avant.isoformat(),),
    )
    return [Demande.de_ligne(r) for r in lignes]


def archiver(cx, demande, jour):
    noms = ", ".join(("id",) + COLONNES)
    cx.execute(
        "INSERT INTO archive_demandes (%s, archivee_le) SELECT %s, ? FROM demandes WHERE id = ?" % (noms, noms),
        (jour.isoformat(), demande.id),
    )
    for table, colonnes in TABLES_LIEES.items():
        _deplacer(cx, table, "archive_" + table, colonnes, "demande_id = ?", demande.id)
        cx.execute("DELETE FROM %s WHERE demande_id = ?" % table, (demande.id,))
    cx.execute("DELETE FROM demandes WHERE id = ?", (demande.id,))


def lire(cx, reference):
    ligne = cx.execute("SELECT * FROM archive_demandes WHERE reference = ?", (reference.strip().upper(),)).fetchone()
    if ligne is None:
        raise Introuvable("demande absente des archives : %s" % reference)
    return Demande.de_ligne(ligne)


def restaurer(cx, demande):
    _deplacer(cx, "archive_demandes", "demandes", ("id",) + COLONNES, "id = ?", demande.id)
    for table, colonnes in TABLES_LIEES.items():
        _deplacer(cx, "archive_" + table, table, colonnes, "demande_id = ?", demande.id)
        cx.execute("DELETE FROM archive_%s WHERE demande_id = ?" % table, (demande.id,))
    cx.execute("DELETE FROM archive_demandes WHERE id = ?", (demande.id,))
'''

PROJET['gestmat/depots/commentaires.py'] = r'''"""Table commentaires."""

from gestmat.commun import horloge


def ajouter(cx, demande, auteur, texte):
    cx.execute(
        "INSERT INTO commentaires (demande_id, auteur, ecrit_le, texte) VALUES (?, ?, ?, ?)",
        (demande.id, auteur, horloge.aujourdhui().isoformat(), texte),
    )


def de_la_demande(cx, demande):
    lignes = cx.execute(
        "SELECT auteur, ecrit_le, texte FROM commentaires WHERE demande_id = ? ORDER BY id", (demande.id,)
    )
    return [dict(r) for r in lignes]


def compter(cx, demande):
    return cx.execute("SELECT COUNT(*) AS n FROM commentaires WHERE demande_id = ?", (demande.id,)).fetchone()["n"]
'''

PROJET['gestmat/depots/demandes.py'] = r'''"""Table demandes."""

from gestmat.commun.erreurs import Introuvable
from gestmat.depots.modeles import Demande

COLONNES = (
    "reference", "site_code", "equipement_code", "titre", "priorite", "statut",
    "emetteur", "technicien", "creee_le", "echeance", "close_le", "ref_externe",
)

TRIS = {
    "reference": "reference",
    "creation": "creee_le, reference",
    "echeance": "echeance, reference",
    "site": "site_code, reference",
}


def _texte(valeur):
    return valeur.isoformat() if hasattr(valeur, "isoformat") else valeur


def prochaine_reference(cx):
    """Les numéros ne resservent pas, même après archivage."""
    plus_haut = 0
    for table in ("demandes", "archive_demandes"):
        ligne = cx.execute("SELECT MAX(CAST(SUBSTR(reference, 4) AS INTEGER)) AS n FROM %s" % table).fetchone()
        plus_haut = max(plus_haut, ligne["n"] or 0)
    return "DM-%05d" % (plus_haut + 1)


def ajouter(cx, demande):
    valeurs = [_texte(getattr(demande, c)) for c in COLONNES]
    curseur = cx.execute(
        "INSERT INTO demandes (%s) VALUES (%s)" % (", ".join(COLONNES), ", ".join("?" * len(COLONNES))), valeurs
    )
    demande.id = curseur.lastrowid
    return demande


def enregistrer(cx, demande):
    """Réécrit toutes les colonnes de la demande."""
    valeurs = [_texte(getattr(demande, c)) for c in COLONNES]
    cx.execute(
        "UPDATE demandes SET %s WHERE id = ?" % ", ".join("%s = ?" % c for c in COLONNES), valeurs + [demande.id]
    )


def lire(cx, reference):
    ligne = cx.execute("SELECT * FROM demandes WHERE reference = ?", (reference.strip().upper(),)).fetchone()
    if ligne is None:
        archivee = cx.execute(
            "SELECT 1 FROM archive_demandes WHERE reference = ?", (reference.strip().upper(),)
        ).fetchone()
        raise Introuvable("%s est archivée" % reference if archivee else "demande inconnue : %s" % reference)
    return Demande.de_ligne(ligne)


def par_ref_externe(cx, ref_externe):
    ligne = cx.execute("SELECT * FROM demandes WHERE ref_externe = ?", (ref_externe,)).fetchone()
    return Demande.de_ligne(ligne) if ligne else None


def lister(cx, statuts=None, site=None, technicien=None, priorite=None, echues_au=None, tri="reference"):
    """Recherche par critères exacts ; `echues_au` garde celles dont l'échéance est avant ce jour."""
    conditions, valeurs = [], []
    if statuts:
        conditions.append("statut IN (%s)" % ", ".join("?" * len(statuts)))
        valeurs.extend(statuts)
    for colonne, valeur in (("site_code", site), ("technicien", technicien), ("priorite", priorite)):
        if valeur:
            conditions.append("%s = ?" % colonne)
            valeurs.append(valeur)
    if echues_au:
        conditions.append("echeance < ?")
        valeurs.append(echues_au.isoformat())
    requete = "SELECT * FROM demandes"
    if conditions:
        requete += " WHERE " + " AND ".join(conditions)
    requete += " ORDER BY " + TRIS[tri]
    return [Demande.de_ligne(r) for r in cx.execute(requete, valeurs)]


def creees_entre(cx, debut, fin):
    """Actives et archivées, pour les exports."""
    return _partout(cx, "creee_le BETWEEN ? AND ?", (debut.isoformat(), fin.isoformat()))


def closes_entre(cx, debut, fin):
    """Actives et archivées, pour les bilans."""
    return _partout(cx, "statut = 'close' AND close_le BETWEEN ? AND ?", (debut.isoformat(), fin.isoformat()))


def _partout(cx, condition, valeurs):
    trouvees = []
    for table in ("demandes", "archive_demandes"):
        lignes = cx.execute("SELECT * FROM %s WHERE %s" % (table, condition), valeurs)
        trouvees.extend(Demande.de_ligne(r) for r in lignes)
    return sorted(trouvees, key=lambda d: d.reference)
'''

PROJET['gestmat/depots/journal.py'] = r'''"""Journal des opérations : on ajoute, on ne modifie jamais."""

from gestmat.commun import horloge
from gestmat.commun.erreurs import ErreurInterne
from gestmat.regles import codes_journal


def tracer(cx, utilisateur, code, reference=None, detail=""):
    """À appeler dans la transaction de l'opération : l'une ne va pas sans l'autre."""
    if code not in codes_journal.LIBELLES:
        raise ErreurInterne("code de journal inconnu : %s" % code)
    if not cx.in_transaction:
        raise ErreurInterne("journal écrit hors transaction")
    cx.execute(
        "INSERT INTO journal (horodatage, utilisateur, reference, code, detail) VALUES (?, ?, ?, ?, ?)",
        (horloge.horodatage(), utilisateur.login, reference, code, detail),
    )


def historique(cx, reference):
    lignes = cx.execute("SELECT * FROM journal WHERE reference = ? ORDER BY id", (reference.strip().upper(),))
    return [dict(r) for r in lignes]


def derniers(cx, nombre):
    lignes = cx.execute("SELECT * FROM journal ORDER BY id DESC LIMIT ?", (nombre,)).fetchall()
    return [dict(r) for r in reversed(lignes)]
'''

PROJET['gestmat/depots/modeles.py'] = r'''"""Objets lus en base."""

import dataclasses
import datetime
from typing import Optional


def _date(texte):
    return datetime.date.fromisoformat(texte) if texte else None


@dataclasses.dataclass
class Demande:
    id: Optional[int]
    reference: str
    site_code: str
    equipement_code: Optional[str]
    titre: str
    priorite: str
    statut: str
    emetteur: str
    technicien: Optional[str]
    creee_le: datetime.date
    echeance: Optional[datetime.date]
    close_le: Optional[datetime.date]
    ref_externe: Optional[str] = None
    archivee_le: Optional[datetime.date] = None

    @classmethod
    def de_ligne(cls, ligne):
        valeurs = {c.name: ligne[c.name] for c in dataclasses.fields(cls) if c.name in ligne.keys()}
        for champ in ("creee_le", "echeance", "close_le", "archivee_le"):
            if champ in valeurs:
                valeurs[champ] = _date(valeurs[champ])
        return cls(**valeurs)


@dataclasses.dataclass(frozen=True)
class Utilisateur:
    login: str
    nom: str
    role: str
    site_code: Optional[str]
    actif: bool = True


@dataclasses.dataclass(frozen=True)
class Site:
    code: str
    nom: str
    region: str
    jours_ouverts: str
'''

PROJET['gestmat/depots/pieces.py'] = r'''"""Pièces détachées et consommations."""

from gestmat.commun.erreurs import Introuvable


def lire(cx, code):
    ligne = cx.execute("SELECT * FROM pieces WHERE code = ?", (code.strip().upper(),)).fetchone()
    if ligne is None:
        raise Introuvable("pièce inconnue : %s" % code)
    return dict(ligne)


def lister(cx, sous_seuil=False):
    requete = "SELECT * FROM pieces"
    if sous_seuil:
        requete += " WHERE stock < seuil"
    return [dict(r) for r in cx.execute(requete + " ORDER BY code")]


def poser(cx, code, libelle, stock, seuil):
    cx.execute(
        "INSERT INTO pieces (code, libelle, stock, seuil) VALUES (?, ?, ?, ?)"
        " ON CONFLICT(code) DO UPDATE SET libelle = excluded.libelle, seuil = excluded.seuil",
        (code, libelle, stock, seuil),
    )


def consommer(cx, demande, code, quantite):
    cx.execute("UPDATE pieces SET stock = stock - ? WHERE code = ?", (quantite, code))
    cx.execute(
        "INSERT INTO pieces_utilisees (demande_id, piece_code, quantite) VALUES (?, ?, ?)",
        (demande.id, code, quantite),
    )


def de_la_demande(cx, demande):
    lignes = cx.execute(
        "SELECT p.code, p.libelle, u.quantite FROM pieces_utilisees u JOIN pieces p ON p.code = u.piece_code"
        " WHERE u.demande_id = ? ORDER BY u.id",
        (demande.id,),
    )
    return [dict(r) for r in lignes]
'''

PROJET['gestmat/depots/referentiel.py'] = r'''"""Sites, utilisateurs, équipements, fermetures et contrats."""

from gestmat.commun.erreurs import Introuvable
from gestmat.depots.modeles import Site, Utilisateur


def site(cx, code):
    ligne = cx.execute("SELECT * FROM sites WHERE code = ?", (code.strip().upper(),)).fetchone()
    if ligne is None:
        raise Introuvable("site inconnu : %s" % code)
    return Site(**dict(ligne))


def sites(cx):
    return [Site(**dict(r)) for r in cx.execute("SELECT * FROM sites ORDER BY code")]


def utilisateur(cx, login):
    ligne = cx.execute("SELECT * FROM utilisateurs WHERE login = ? AND actif = 1", (login,)).fetchone()
    if ligne is None:
        raise Introuvable("utilisateur inconnu ou inactif : %s" % login)
    return Utilisateur(ligne["login"], ligne["nom"], ligne["role"], ligne["site_code"], bool(ligne["actif"]))


def utilisateurs(cx, role=None):
    requete, valeurs = "SELECT * FROM utilisateurs", ()
    if role:
        requete, valeurs = requete + " WHERE role = ?", (role,)
    return [dict(r) for r in cx.execute(requete + " ORDER BY login", valeurs)]


def equipement(cx, code):
    ligne = cx.execute("SELECT * FROM equipements WHERE code = ?", (code.strip().upper(),)).fetchone()
    if ligne is None:
        raise Introuvable("équipement inconnu : %s" % code)
    return dict(ligne)


def equipements(cx, site_code=None):
    requete, valeurs = "SELECT * FROM equipements", ()
    if site_code:
        requete, valeurs = requete + " WHERE site_code = ?", (site_code,)
    return [dict(r) for r in cx.execute(requete + " ORDER BY code", valeurs)]


def fermetures(cx, site_code=None):
    requete, valeurs = "SELECT site_code, jour, libelle FROM fermetures", ()
    if site_code:
        requete, valeurs = requete + " WHERE site_code IS NULL OR site_code = ?", (site_code,)
    return [dict(r) for r in cx.execute(requete + " ORDER BY jour", valeurs)]


def poser(cx, table, cle, valeurs):
    """Ajoute ou met à jour une ligne ; rend 'creee', 'modifiee' ou 'inchangee'."""
    actuelle = cx.execute("SELECT * FROM %s WHERE %s = ?" % (table, cle), (valeurs[cle],)).fetchone()
    noms = list(valeurs)
    if actuelle is None:
        cx.execute(
            "INSERT INTO %s (%s) VALUES (%s)" % (table, ", ".join(noms), ", ".join("?" * len(noms))),
            [valeurs[n] for n in noms],
        )
        return "creee"
    if all(actuelle[n] == valeurs[n] for n in noms):
        return "inchangee"
    cx.execute(
        "UPDATE %s SET %s WHERE %s = ?" % (table, ", ".join("%s = ?" % n for n in noms), cle),
        [valeurs[n] for n in noms] + [valeurs[cle]],
    )
    return "modifiee"
'''

PROJET['gestmat/rapports/__init__.py'] = r'''"""Rapports et exports : lecture seule."""
'''

PROJET['gestmat/rapports/bilan.py'] = r'''"""Bilan mensuel des délais, site par site (règles : docs/bilan.md)."""

from gestmat.commun.dates import bornes_du_mois
from gestmat.depots import demandes, referentiel
from gestmat.regles import droits, priorites
from gestmat.regles.calendrier import Calendrier


def _ligne(site, traitees):
    total = len(traitees)
    respectees = sum(1 for reel, prevu in traitees if reel <= prevu)
    return {
        "site": site.code,
        "nom": site.nom,
        "closes": total,
        "respectees": respectees,
        "taux": round(100.0 * respectees / total, 1) if total else None,
        "delai_moyen": round(sum(reel for reel, _ in traitees) / total, 1) if total else None,
    }


def mensuel(cx, utilisateur, mois):
    droits.verifier(utilisateur, "bilan")
    debut, fin = bornes_du_mois(mois)
    par_site = {}
    for demande in demandes.closes_entre(cx, debut, fin):
        calendrier = Calendrier.du_site(cx, demande.site_code)
        reel = calendrier.compter(demande.creee_le, demande.close_le)
        prevu = priorites.delai_prevu(cx, demande.site_code, demande.priorite)
        par_site.setdefault(demande.site_code, []).append((reel, prevu))
    return [_ligne(site, par_site.get(site.code, [])) for site in referentiel.sites(cx)]
'''

PROJET['gestmat/rapports/charge.py'] = r'''"""Charge des techniciens : ce que chacun a sur les bras et sa prochaine échéance."""

from gestmat.commun import horloge
from gestmat.depots import demandes, referentiel
from gestmat.regles import droits, echeances, priorites, statuts


def par_technicien(cx, utilisateur, site=None):
    droits.verifier(utilisateur, "charge")
    jour = horloge.aujourdhui()
    urgences = priorites.connues()[:2]
    sortie = []
    for technicien in referentiel.utilisateurs(cx, role=droits.TECHNICIEN):
        if site and technicien["site_code"] != site:
            continue
        siennes = demandes.lister(cx, statuts=statuts.OUVERTS, technicien=technicien["login"])
        siennes.sort(key=lambda d: (d.echeance, d.reference))
        sortie.append({
            "technicien": technicien["login"],
            "site": technicien["site_code"],
            "ouvertes": len(siennes),
            "urgentes": sum(1 for d in siennes if d.priorite in urgences),
            "en_retard": sum(1 for d in siennes if echeances.est_en_retard(d, jour)),
            "prochaine_echeance": siennes[0].echeance.isoformat() if siennes else None,
        })
    return sortie
'''

PROJET['gestmat/rapports/equipements.py'] = r'''"""Équipements qui tombent le plus souvent en panne."""

import collections

from gestmat.depots import demandes, referentiel
from gestmat.regles import droits, statuts


def a_surveiller(cx, utilisateur, debut, fin, minimum=2):
    """Équipements ayant au moins `minimum` demandes créées sur la période, annulées exclues."""
    droits.verifier(utilisateur, "surveiller")
    comptes = collections.Counter()
    for demande in demandes.creees_entre(cx, debut, fin):
        if demande.equipement_code and demande.statut != statuts.ANNULEE:
            comptes[demande.equipement_code] += 1
    parc = {e["code"]: e for e in referentiel.equipements(cx)}
    sortie = []
    for code, nombre in comptes.items():
        if nombre < minimum:
            continue
        equipement = parc.get(code, {})
        sortie.append({
            "code": code,
            "libelle": equipement.get("libelle", ""),
            "criticite": equipement.get("criticite", 3),
            "demandes": nombre,
        })
    return sorted(sortie, key=lambda e: (-e["demandes"], e["criticite"], e["code"]))
'''

PROJET['gestmat/rapports/export_decisionnel.py'] = r'''"""Export pour l'outil décisionnel (format : docs/exports.md)."""

from gestmat.commun import horloge
from gestmat.commun.dates import ecrire_fr
from gestmat.commun.erreurs import ErreurMetier
from gestmat.commun.fichiers import ecrire_csv
from gestmat.depots import demandes, referentiel
from gestmat.regles import droits, priorites, statuts
from gestmat.regles.calendrier import Calendrier

ENTETES = (
    "reference", "site", "region", "equipement", "famille", "priorite", "statut", "technicien",
    "creee_le", "echeance", "close_le", "delai_prevu", "delai_reel", "en_retard",
)


def _en_retard(demande, echeance, jour):
    if demande.statut == statuts.ANNULEE:
        return "N"
    return "O" if (demande.close_le or jour) > echeance else "N"


def lignes(cx, debut, fin):
    jour = horloge.aujourdhui()
    sites = {s.code: s for s in referentiel.sites(cx)}
    familles = {e["code"]: e["famille"] for e in referentiel.equipements(cx)}
    sortie = []
    for demande in demandes.creees_entre(cx, debut, fin):
        calendrier = Calendrier.du_site(cx, demande.site_code)
        prevu = priorites.delai_prevu(cx, demande.site_code, demande.priorite)
        echeance = calendrier.ajouter(demande.creee_le, prevu)
        reel = calendrier.compter(demande.creee_le, demande.close_le) if demande.close_le else ""
        sortie.append((
            demande.reference,
            demande.site_code,
            sites[demande.site_code].region,
            demande.equipement_code or "",
            familles.get(demande.equipement_code, ""),
            demande.priorite,
            demande.statut,
            demande.technicien or "",
            ecrire_fr(demande.creee_le),
            ecrire_fr(echeance),
            ecrire_fr(demande.close_le),
            prevu,
            reel,
            _en_retard(demande, echeance, jour),
        ))
    return sortie


def exporter(cx, utilisateur, debut, fin, chemin):
    droits.verifier(utilisateur, "exporter")
    if fin < debut:
        raise ErreurMetier("la période est à l'envers")
    contenu = lignes(cx, debut, fin)
    ecrire_csv(chemin, ENTETES, contenu)
    return len(contenu)
'''

PROJET['gestmat/rapports/tableau_de_bord.py'] = r'''"""Chiffres du jour, affichés sur l'écran de l'atelier."""

import datetime

from gestmat.commun import horloge
from gestmat.depots import demandes, pieces, referentiel
from gestmat.regles import droits, echeances, statuts


def du_jour(cx, utilisateur):
    droits.verifier(utilisateur, "tableau")
    jour = horloge.aujourdhui()
    semaine = jour + datetime.timedelta(days=7)
    sites = []
    for site in referentiel.sites(cx):
        ouvertes = demandes.lister(cx, statuts=statuts.OUVERTS, site=site.code)
        sites.append({
            "site": site.code,
            "ouvertes": len(ouvertes),
            "non_affectees": sum(1 for d in ouvertes if d.technicien is None),
            "en_retard": sum(1 for d in ouvertes if echeances.est_en_retard(d, jour)),
            "a_rendre_sous_7_jours": sum(1 for d in ouvertes if jour <= d.echeance <= semaine),
        })
    return {"jour": jour.isoformat(), "sites": sites, "pieces_a_commander": len(pieces.lister(cx, sous_seuil=True))}
'''

PROJET['gestmat/regles/__init__.py'] = r''''''

PROJET['gestmat/regles/calendrier.py'] = r'''"""Jours ouvrés d'un site : ses jours d'ouverture habituels, moins les fermetures.

Chaque site a ses propres jours d'ouverture (colonne sites.jours_ouverts, du
lundi au dimanche) et ses propres fermetures, en plus des fermetures communes.
"""

import datetime

from gestmat.commun.erreurs import Introuvable

UN_JOUR = datetime.timedelta(days=1)


class Calendrier:
    def __init__(self, jours_ouverts, fermetures=()):
        self.jours_ouverts = [c == "1" for c in jours_ouverts]
        self.fermetures = frozenset(fermetures)

    @classmethod
    def du_site(cls, cx, site_code):
        site = cx.execute("SELECT jours_ouverts FROM sites WHERE code = ?", (site_code,)).fetchone()
        if site is None:
            raise Introuvable("site inconnu : %s" % site_code)
        jours = cx.execute("SELECT jour FROM fermetures WHERE site_code IS NULL OR site_code = ?", (site_code,))
        return cls(site["jours_ouverts"], [datetime.date.fromisoformat(r["jour"]) for r in jours])

    def est_ouvre(self, jour):
        return self.jours_ouverts[jour.weekday()] and jour not in self.fermetures

    def ajouter(self, depart, nombre):
        """Le nombre-ième jour ouvré après `depart` (qui ne compte pas lui-même)."""
        jour = depart
        while nombre > 0:
            jour += UN_JOUR
            if self.est_ouvre(jour):
                nombre -= 1
        return jour

    def compter(self, debut, fin):
        """Jours ouvrés après `debut`, jusqu'à `fin` compris."""
        total, jour = 0, debut
        while jour < fin:
            jour += UN_JOUR
            if self.est_ouvre(jour):
                total += 1
        return total
'''

PROJET['gestmat/regles/codes_journal.py'] = r'''"""Opérations inscrites au journal, avec leur libellé dans l'historique."""

CREATION = "CREATION"
AFFECTATION = "AFFECTATION"
DEMARRAGE = "DEMARRAGE"
PRIORITE = "PRIORITE"
TRANSFERT = "TRANSFERT"
CLOTURE = "CLOTURE"
ANNULATION = "ANNULATION"
REOUVERTURE = "REOUVERTURE"
COMMENTAIRE = "COMMENTAIRE"
PIECE = "PIECE"
RELANCE = "RELANCE"
IMPORT = "IMPORT"
ARCHIVAGE = "ARCHIVAGE"
RESTAURATION = "RESTAURATION"
REFERENTIEL = "REFERENTIEL"

LIBELLES = {
    CREATION: "Création",
    AFFECTATION: "Affectation",
    DEMARRAGE: "Début des travaux",
    PRIORITE: "Changement de priorité",
    TRANSFERT: "Transfert de site",
    CLOTURE: "Clôture",
    ANNULATION: "Annulation",
    REOUVERTURE: "Réouverture",
    COMMENTAIRE: "Commentaire",
    PIECE: "Pièce utilisée",
    RELANCE: "Relance envoyée",
    IMPORT: "Import",
    ARCHIVAGE: "Archivage",
    RESTAURATION: "Sortie d'archive",
    REFERENTIEL: "Référentiel",
}
'''

PROJET['gestmat/regles/droits.py'] = r'''"""Qui a le droit de faire quoi.

config/droits.json donne, pour chaque action, les rôles admis. S'y ajoute une
règle de portée pour les actions sur une demande précise : un technicien n'agit
que sur celles qui lui sont affectées, un responsable que sur celles de son site.
"""

from gestmat.commun.erreurs import DroitRefuse, ErreurInterne
from gestmat.commun.parametres import table_des_droits

LECTEUR = "lecteur"
TECHNICIEN = "technicien"
RESPONSABLE = "responsable"
ADMINISTRATEUR = "administrateur"
ROLES = (LECTEUR, TECHNICIEN, RESPONSABLE, ADMINISTRATEUR)


def roles_admis(action):
    actions = table_des_droits()["actions"]
    if action not in actions:
        raise ErreurInterne("action absente de config/droits.json : %s" % action)
    return actions[action]


def verifier(utilisateur, action):
    if utilisateur.role not in roles_admis(action):
        raise DroitRefuse("%s (%s) n'a pas le droit : %s" % (utilisateur.login, utilisateur.role, action))


def verifier_sur(utilisateur, action, demande):
    """Comme verifier, plus la portée."""
    verifier(utilisateur, action)
    if utilisateur.role == TECHNICIEN and demande.technicien != utilisateur.login:
        raise DroitRefuse("%s n'est pas affectée à %s" % (demande.reference, utilisateur.login))
    if utilisateur.role == RESPONSABLE and demande.site_code != utilisateur.site_code:
        raise DroitRefuse("%s n'est pas sur le site de %s" % (demande.reference, utilisateur.login))
'''

PROJET['gestmat/regles/echeances.py'] = r'''"""Échéance et retard.

L'échéance est enregistrée avec la demande (colonne echeance) : les listes et
les relances la lisent directement en base. Qui change une donnée dont elle
dépend la recalcule et l'enregistre.
"""

from gestmat.regles import statuts
from gestmat.regles.calendrier import Calendrier
from gestmat.regles.priorites import delai_prevu


def calculer(cx, demande):
    """Dernier jour pour traiter la demande dans les délais."""
    delai = delai_prevu(cx, demande.site_code, demande.priorite)
    return Calendrier.du_site(cx, demande.site_code).ajouter(demande.creee_le, delai)


def est_en_retard(demande, jour):
    """Une demande close est jugée au jour de sa clôture, une annulée jamais."""
    if demande.statut == statuts.ANNULEE:
        return False
    return (demande.close_le or jour) > demande.echeance
'''

PROJET['gestmat/regles/priorites.py'] = r'''"""Priorités et délais de traitement, en jours ouvrés."""

from gestmat.commun.erreurs import ErreurMetier
from gestmat.commun.parametres import parametres


def connues():
    """Priorités dans l'ordre d'urgence."""
    return list(parametres()["delais"])


def verifier(priorite):
    if priorite not in connues():
        raise ErreurMetier("priorité inconnue : %s (attendu : %s)" % (priorite, ", ".join(connues())))
    return priorite


def delai_prevu(cx, site_code, priorite):
    """Le contrat du site l'emporte sur le délai général."""
    ligne = cx.execute(
        "SELECT delai FROM contrats WHERE site_code = ? AND priorite = ?", (site_code, priorite)
    ).fetchone()
    if ligne:
        return ligne["delai"]
    return parametres()["delais"][verifier(priorite)]
'''

PROJET['gestmat/regles/statuts.py'] = r'''"""Vie d'une demande."""

from gestmat.commun.erreurs import ErreurMetier

NOUVELLE = "nouvelle"
AFFECTEE = "affectee"
EN_COURS = "en_cours"
CLOSE = "close"
ANNULEE = "annulee"

OUVERTS = (NOUVELLE, AFFECTEE, EN_COURS)
TERMINES = (CLOSE, ANNULEE)
TOUS = OUVERTS + TERMINES

PASSAGES = {
    NOUVELLE: (AFFECTEE, ANNULEE),
    AFFECTEE: (EN_COURS, CLOSE, NOUVELLE, ANNULEE),
    EN_COURS: (CLOSE, AFFECTEE, ANNULEE),
    CLOSE: (EN_COURS,),
    ANNULEE: (),
}

LIBELLES = {
    NOUVELLE: "Nouvelle",
    AFFECTEE: "Affectée",
    EN_COURS: "En cours",
    CLOSE: "Close",
    ANNULEE: "Annulée",
}


def est_ouverte(demande):
    return demande.statut in OUVERTS


def verifier_passage(demande, vers):
    if vers not in PASSAGES[demande.statut]:
        raise ErreurMetier(
            "%s est %s : passage à %s impossible"
            % (demande.reference, LIBELLES[demande.statut].lower(), LIBELLES[vers].lower())
        )
'''

PROJET['gestmat/services/__init__.py'] = r'''"""Opérations de l'application : droits, règles, écritures et journal."""
'''

PROJET['gestmat/services/archivage.py'] = r'''"""Mise en archive des demandes terminées, et retour."""

from gestmat.base.connexion import transaction
from gestmat.commun import horloge
from gestmat.commun.erreurs import ErreurMetier
from gestmat.depots import archives, journal
from gestmat.regles import codes_journal, droits


def archiver(cx, utilisateur, avant, essai=False):
    """Archive ce qui est terminé avant le jour donné ; rend les références."""
    droits.verifier(utilisateur, "archiver")
    jour = horloge.aujourdhui()
    if avant > jour:
        raise ErreurMetier("la date limite est dans le futur")
    retenues = archives.a_archiver(cx, avant)
    if essai:
        return [d.reference for d in retenues]
    with transaction(cx):
        for demande in retenues:
            archives.archiver(cx, demande, jour)
            journal.tracer(cx, utilisateur, codes_journal.ARCHIVAGE, demande.reference)
    return [d.reference for d in retenues]


def restaurer(cx, utilisateur, reference):
    droits.verifier(utilisateur, "restaurer")
    demande = archives.lire(cx, reference)
    with transaction(cx):
        archives.restaurer(cx, demande)
        journal.tracer(cx, utilisateur, codes_journal.RESTAURATION, demande.reference)
    return demande
'''

PROJET['gestmat/services/demandes.py'] = r'''"""Vie d'une demande, de la création à la clôture."""

from gestmat.base.connexion import transaction
from gestmat.commun import horloge
from gestmat.commun.erreurs import ErreurMetier
from gestmat.depots import commentaires, demandes, journal, pieces, referentiel
from gestmat.depots.modeles import Demande
from gestmat.regles import codes_journal, droits, echeances, priorites, statuts


def creer(cx, utilisateur, site_code, titre, priorite, equipement_code=None):
    droits.verifier(utilisateur, "creer")
    if not titre.strip():
        raise ErreurMetier("le titre est obligatoire")
    priorites.verifier(priorite)
    site = referentiel.site(cx, site_code)
    if equipement_code:
        equipement = referentiel.equipement(cx, equipement_code)
        if equipement["site_code"] != site.code:
            raise ErreurMetier("%s n'est pas sur le site %s" % (equipement["code"], site.code))
        equipement_code = equipement["code"]
    with transaction(cx):
        demande = Demande(
            id=None,
            reference=demandes.prochaine_reference(cx),
            site_code=site.code,
            equipement_code=equipement_code or None,
            titre=titre.strip(),
            priorite=priorite,
            statut=statuts.NOUVELLE,
            emetteur=utilisateur.login,
            technicien=None,
            creee_le=horloge.aujourdhui(),
            echeance=None,
            close_le=None,
        )
        demande.echeance = echeances.calculer(cx, demande)
        demandes.ajouter(cx, demande)
        journal.tracer(cx, utilisateur, codes_journal.CREATION, demande.reference, demande.titre)
    return demande


def affecter(cx, utilisateur, reference, login):
    demande = demandes.lire(cx, reference)
    droits.verifier_sur(utilisateur, "affecter", demande)
    technicien = referentiel.utilisateur(cx, login)
    if technicien.role != droits.TECHNICIEN:
        raise ErreurMetier("%s n'est pas technicien" % login)
    if demande.statut == statuts.NOUVELLE:
        demande.statut = statuts.AFFECTEE
    elif not statuts.est_ouverte(demande):
        raise ErreurMetier("%s est terminée" % demande.reference)
    demande.technicien = technicien.login
    with transaction(cx):
        demandes.enregistrer(cx, demande)
        journal.tracer(cx, utilisateur, codes_journal.AFFECTATION, demande.reference, technicien.login)
    return demande


def demarrer(cx, utilisateur, reference):
    demande = demandes.lire(cx, reference)
    droits.verifier_sur(utilisateur, "demarrer", demande)
    statuts.verifier_passage(demande, statuts.EN_COURS)
    if demande.statut == statuts.CLOSE:
        raise ErreurMetier("%s est close : utiliser rouvrir" % demande.reference)
    demande.statut = statuts.EN_COURS
    with transaction(cx):
        demandes.enregistrer(cx, demande)
        journal.tracer(cx, utilisateur, codes_journal.DEMARRAGE, demande.reference)
    return demande


def changer_priorite(cx, utilisateur, reference, priorite):
    demande = demandes.lire(cx, reference)
    droits.verifier_sur(utilisateur, "changer-priorite", demande)
    priorites.verifier(priorite)
    if not statuts.est_ouverte(demande):
        raise ErreurMetier("%s est terminée" % demande.reference)
    if demande.priorite == priorite:
        raise ErreurMetier("%s est déjà en priorité %s" % (demande.reference, priorite))
    detail = "%s -> %s" % (demande.priorite, priorite)
    demande.priorite = priorite
    with transaction(cx):
        demande.echeance = echeances.calculer(cx, demande)
        demandes.enregistrer(cx, demande)
        journal.tracer(cx, utilisateur, codes_journal.PRIORITE, demande.reference, detail)
    return demande


def transferer(cx, utilisateur, reference, site_code):
    """Change de site : le calendrier et le contrat ne sont plus les mêmes."""
    demande = demandes.lire(cx, reference)
    droits.verifier_sur(utilisateur, "transferer", demande)
    site = referentiel.site(cx, site_code)
    if not statuts.est_ouverte(demande):
        raise ErreurMetier("%s est terminée" % demande.reference)
    if demande.site_code == site.code:
        raise ErreurMetier("%s est déjà sur le site %s" % (demande.reference, site.code))
    detail = "%s -> %s" % (demande.site_code, site.code)
    demande.site_code = site.code
    demande.equipement_code = None
    with transaction(cx):
        demande.echeance = echeances.calculer(cx, demande)
        demandes.enregistrer(cx, demande)
        journal.tracer(cx, utilisateur, codes_journal.TRANSFERT, demande.reference, detail)
    return demande


def _terminer(cx, utilisateur, reference, action, statut, code, detail):
    demande = demandes.lire(cx, reference)
    droits.verifier_sur(utilisateur, action, demande)
    statuts.verifier_passage(demande, statut)
    demande.statut = statut
    demande.close_le = horloge.aujourdhui()
    with transaction(cx):
        demandes.enregistrer(cx, demande)
        journal.tracer(cx, utilisateur, code, demande.reference, detail)
    return demande


def cloturer(cx, utilisateur, reference, bilan=""):
    return _terminer(cx, utilisateur, reference, "cloturer", statuts.CLOSE, codes_journal.CLOTURE, bilan)


def annuler(cx, utilisateur, reference, motif):
    if not motif.strip():
        raise ErreurMetier("le motif est obligatoire")
    return _terminer(cx, utilisateur, reference, "annuler", statuts.ANNULEE, codes_journal.ANNULATION, motif.strip())


def rouvrir(cx, utilisateur, reference, motif):
    demande = demandes.lire(cx, reference)
    droits.verifier_sur(utilisateur, "rouvrir", demande)
    if demande.statut != statuts.CLOSE:
        raise ErreurMetier("%s n'est pas close" % demande.reference)
    demande.statut = statuts.EN_COURS
    demande.close_le = None
    with transaction(cx):
        demandes.enregistrer(cx, demande)
        journal.tracer(cx, utilisateur, codes_journal.REOUVERTURE, demande.reference, motif)
    return demande


def commenter(cx, utilisateur, reference, texte):
    demande = demandes.lire(cx, reference)
    droits.verifier(utilisateur, "commenter")
    if not texte.strip():
        raise ErreurMetier("le commentaire est vide")
    with transaction(cx):
        commentaires.ajouter(cx, demande, utilisateur.login, texte.strip())
        journal.tracer(cx, utilisateur, codes_journal.COMMENTAIRE, demande.reference)
    return demande


def utiliser_piece(cx, utilisateur, reference, code, quantite):
    demande = demandes.lire(cx, reference)
    droits.verifier_sur(utilisateur, "utiliser-piece", demande)
    if not statuts.est_ouverte(demande):
        raise ErreurMetier("%s est terminée" % demande.reference)
    if quantite < 1:
        raise ErreurMetier("quantité invalide : %d" % quantite)
    piece = pieces.lire(cx, code)
    if piece["stock"] < quantite:
        raise ErreurMetier("stock insuffisant pour %s : %d" % (piece["code"], piece["stock"]))
    with transaction(cx):
        pieces.consommer(cx, demande, piece["code"], quantite)
        journal.tracer(
            cx, utilisateur, codes_journal.PIECE, demande.reference, "%s x %d" % (piece["code"], quantite)
        )
    return demande
'''

PROJET['gestmat/services/import_equipements.py'] = r'''"""Import du parc d'équipements, envoyé par le service patrimoine."""

from gestmat.commun.dates import lire_fr
from gestmat.commun.erreurs import ErreurMetier
from gestmat.depots import journal, referentiel
from gestmat.regles import codes_journal
from gestmat.services import imports

COLONNES = ("code", "site", "famille", "libelle", "mise_en_service", "criticite")


def importer(cx, utilisateur, chemin, essai=False):
    def traiter(ligne):
        if not ligne["code"]:
            raise ErreurMetier("code absent")
        if ligne["criticite"] not in ("1", "2", "3", "4"):
            raise ErreurMetier("criticité invalide : %r" % ligne["criticite"])
        service = lire_fr(ligne["mise_en_service"]).isoformat() if ligne["mise_en_service"] else None
        issue = referentiel.poser(
            cx,
            "equipements",
            "code",
            {
                "code": ligne["code"].upper(),
                "site_code": referentiel.site(cx, ligne["site"]).code,
                "famille": ligne["famille"],
                "libelle": ligne["libelle"],
                "mise_en_service": service,
                "criticite": int(ligne["criticite"]),
            },
        )
        if issue != imports.INCHANGEE:
            journal.tracer(cx, utilisateur, codes_journal.REFERENTIEL, None, "équipement %s" % ligne["code"].upper())
        return issue

    return imports.importer(cx, utilisateur, chemin, COLONNES, traiter, essai)
'''

PROJET['gestmat/services/import_portail.py'] = r'''"""Import nocturne des demandes saisies par les occupants sur le portail."""

from gestmat.commun.dates import lire_fr
from gestmat.commun import horloge
from gestmat.commun.erreurs import ErreurMetier
from gestmat.depots import demandes, journal, referentiel
from gestmat.depots.modeles import Demande
from gestmat.regles import codes_journal, priorites, statuts
from gestmat.regles.calendrier import Calendrier
from gestmat.services import imports

COLONNES = ("ref_externe", "site", "equipement", "titre", "priorite", "date", "emetteur")


def _echeance(cx, site_code, priorite, creee_le):
    delai = priorites.delai_prevu(cx, site_code, priorite)
    return Calendrier.du_site(cx, site_code).ajouter(creee_le, delai)


def _creer(cx, utilisateur, ligne, site, creee_le):
    equipement = None
    if ligne["equipement"]:
        equipement = referentiel.equipement(cx, ligne["equipement"])["code"]
    demande = Demande(
        id=None,
        reference=demandes.prochaine_reference(cx),
        site_code=site.code,
        equipement_code=equipement,
        titre=ligne["titre"],
        priorite=ligne["priorite"],
        statut=statuts.NOUVELLE,
        emetteur=ligne["emetteur"],
        technicien=None,
        creee_le=creee_le,
        echeance=_echeance(cx, site.code, ligne["priorite"], creee_le),
        close_le=None,
        ref_externe=ligne["ref_externe"],
    )
    demandes.ajouter(cx, demande)
    journal.tracer(cx, utilisateur, codes_journal.IMPORT, demande.reference, "portail %s" % ligne["ref_externe"])
    return imports.CREEE


def _mettre_a_jour(cx, utilisateur, demande, ligne):
    """Le portail ne fait foi que pour le titre et la priorité."""
    if (demande.titre, demande.priorite) == (ligne["titre"], ligne["priorite"]):
        return imports.INCHANGEE
    if not statuts.est_ouverte(demande):
        raise ErreurMetier("%s est terminée" % demande.reference)
    demande.titre = ligne["titre"]
    if demande.priorite != ligne["priorite"]:
        demande.priorite = ligne["priorite"]
        demande.echeance = _echeance(cx, demande.site_code, demande.priorite, demande.creee_le)
    demandes.enregistrer(cx, demande)
    journal.tracer(cx, utilisateur, codes_journal.IMPORT, demande.reference, "mise à jour portail")
    return imports.MODIFIEE


def importer(cx, utilisateur, chemin, essai=False):
    def traiter(ligne):
        if not ligne["ref_externe"] or not ligne["titre"]:
            raise ErreurMetier("référence ou titre absent")
        priorites.verifier(ligne["priorite"])
        site = referentiel.site(cx, ligne["site"])
        creee_le = lire_fr(ligne["date"])
        if creee_le > horloge.aujourdhui():
            raise ErreurMetier("date dans le futur")
        if cx.execute("SELECT 1 FROM archive_demandes WHERE ref_externe = ?", (ligne["ref_externe"],)).fetchone():
            return imports.INCHANGEE
        demande = demandes.par_ref_externe(cx, ligne["ref_externe"])
        if demande is None:
            return _creer(cx, utilisateur, ligne, site, creee_le)
        return _mettre_a_jour(cx, utilisateur, demande, ligne)

    return imports.importer(cx, utilisateur, chemin, COLONNES, traiter, essai)
'''

PROJET['gestmat/services/imports.py'] = r'''"""Socle des imports de fichiers (règles communes : docs/imports.md)."""

import os

from gestmat.base.connexion import transaction
from gestmat.commun.erreurs import ErreurMetier
from gestmat.commun.fichiers import ecrire_csv, lire_csv
from gestmat.commun.textes import pluriel
from gestmat.regles import droits

CREEE, MODIFIEE, INCHANGEE = "creee", "modifiee", "inchangee"
CODE_REJETS = 4


class _Annulation(Exception):
    """Sert à défaire la transaction d'un essai."""


class Resultat:
    def __init__(self):
        self.comptes = {CREEE: 0, MODIFIEE: 0, INCHANGEE: 0}
        self.rejets = []
        self.lues = 0

    @property
    def code_retour(self):
        return CODE_REJETS if self.rejets else 0

    def resume(self):
        return "%s, %s, %s, %s, %s" % (
            pluriel(self.lues, "ligne lue", "lignes lues"),
            pluriel(self.comptes[CREEE], "créée"),
            pluriel(self.comptes[MODIFIEE], "modifiée"),
            pluriel(self.comptes[INCHANGEE], "inchangée"),
            pluriel(len(self.rejets), "rejetée"),
        )


def chemin_rejets(chemin):
    return os.path.splitext(chemin)[0] + ".rejets.csv"


def importer(cx, utilisateur, chemin, colonnes, traiter, essai=False):
    """Applique `traiter(ligne)` à chaque ligne ; une ligne refusée n'arrête pas les autres.

    `traiter` rend CREEE, MODIFIEE ou INCHANGEE, ou lève ErreurMetier.
    """
    droits.verifier(utilisateur, "importer")
    lignes = lire_csv(chemin, colonnes)
    resultat = Resultat()
    try:
        with transaction(cx):
            for ligne in lignes:
                resultat.lues += 1
                try:
                    with transaction(cx):
                        issue = traiter(ligne)
                except ErreurMetier as erreur:
                    resultat.rejets.append((ligne, str(erreur)))
                else:
                    resultat.comptes[issue] += 1
            if essai:
                raise _Annulation()
    except _Annulation:
        return resultat
    _ecrire_rejets(chemin, resultat)
    return resultat


def _ecrire_rejets(chemin, resultat):
    """Le fichier de rejets reprend les colonnes d'origine : on le corrige et on le rejoue."""
    cible = chemin_rejets(chemin)
    if not resultat.rejets:
        if os.path.exists(cible):
            os.remove(cible)
        return
    entetes = list(resultat.rejets[0][0])
    ecrire_csv(cible, entetes + ["erreur"], [[ligne[c] for c in entetes] + [erreur] for ligne, erreur in resultat.rejets])
'''

PROJET['gestmat/services/presentation.py'] = r'''"""Ce qu'on montre d'une demande, à l'écran comme en JSON."""

from gestmat.commun import horloge
from gestmat.commun.dates import ecrire_fr
from gestmat.regles import echeances, statuts


def _iso(jour):
    return jour.isoformat() if jour else None


def en_dictionnaire(cx, demande):
    """Forme JSON : les clés sont lues par le portail, on peut en ajouter mais pas en retirer."""
    return {
        "reference": demande.reference,
        "site": demande.site_code,
        "equipement": demande.equipement_code,
        "titre": demande.titre,
        "priorite": demande.priorite,
        "statut": demande.statut,
        "emetteur": demande.emetteur,
        "technicien": demande.technicien,
        "creee_le": _iso(demande.creee_le),
        "echeance": _iso(demande.echeance),
        "close_le": _iso(demande.close_le),
        "en_retard": echeances.est_en_retard(demande, horloge.aujourdhui()),
        "ref_externe": demande.ref_externe,
    }


def en_couples(cx, demande):
    """Forme écran de la fiche."""
    vue = en_dictionnaire(cx, demande)
    return [
        ("Référence", demande.reference),
        ("Titre", demande.titre),
        ("Site", demande.site_code),
        ("Équipement", demande.equipement_code),
        ("Priorité", demande.priorite),
        ("Statut", statuts.LIBELLES[demande.statut]),
        ("Émetteur", demande.emetteur),
        ("Technicien", demande.technicien),
        ("Créée le", ecrire_fr(demande.creee_le)),
        ("Échéance", ecrire_fr(demande.echeance)),
        ("Close le", ecrire_fr(demande.close_le)),
        ("En retard", "oui" if vue["en_retard"] else "non"),
    ]


ENTETES_LISTE = ("Référence", "Site", "Priorité", "Statut", "Technicien", "Échéance", "Retard", "Titre")


def en_ligne(cx, demande):
    """Une ligne du tableau de la commande liste."""
    vue = en_dictionnaire(cx, demande)
    return (
        demande.reference,
        demande.site_code,
        demande.priorite,
        statuts.LIBELLES[demande.statut],
        demande.technicien,
        ecrire_fr(demande.echeance),
        "oui" if vue["en_retard"] else "",
        demande.titre,
    )
'''

PROJET['gestmat/services/recherche.py'] = r'''"""Recherche plein texte simple, dans les titres et les commentaires."""

from gestmat.commun.erreurs import ErreurMetier
from gestmat.commun.textes import cle_recherche
from gestmat.depots import commentaires, demandes


def chercher(cx, mots):
    """Demandes actives dont le titre ou un commentaire contient tous les mots."""
    attendus = cle_recherche(mots).split()
    if not attendus:
        raise ErreurMetier("rien à chercher")
    trouvees = []
    for demande in demandes.lister(cx):
        texte = cle_recherche(demande.titre)
        if not all(mot in texte for mot in attendus):
            notes = " ".join(c["texte"] for c in commentaires.de_la_demande(cx, demande))
            texte = texte + " " + cle_recherche(notes)
        if all(mot in texte for mot in attendus):
            trouvees.append(demande)
    return trouvees


def proches(cx, demande):
    """Autres demandes ouvertes sur le même équipement : souvent des doublons."""
    if not demande.equipement_code:
        return []
    return [
        autre
        for autre in demandes.lister(cx, statuts=("nouvelle", "affectee", "en_cours"), site=demande.site_code)
        if autre.equipement_code == demande.equipement_code and autre.reference != demande.reference
    ]
'''

PROJET['gestmat/services/referentiel_initial.py'] = r'''"""Chargement du référentiel (dossier donnees/) dans une base neuve ou à rafraîchir."""

import os

from gestmat.base.connexion import transaction
from gestmat.commun.dates import lire_fr
from gestmat.commun.fichiers import lire_csv
from gestmat.depots import pieces, referentiel


def charger(cx, dossier):
    """Rend le nombre de lignes lues par fichier. Rejouable sans risque."""
    comptes = {}
    with transaction(cx):
        lignes = lire_csv(os.path.join(dossier, "sites.csv"), ("code", "nom", "region", "jours_ouverts"))
        for ligne in lignes:
            referentiel.poser(cx, "sites", "code", dict(ligne))
        comptes["sites"] = len(lignes)

        lignes = lire_csv(os.path.join(dossier, "utilisateurs.csv"), ("login", "nom", "role", "site"))
        for ligne in lignes:
            referentiel.poser(
                cx,
                "utilisateurs",
                "login",
                {
                    "login": ligne["login"],
                    "nom": ligne["nom"],
                    "role": ligne["role"],
                    "site_code": ligne["site"] or None,
                },
            )
        comptes["utilisateurs"] = len(lignes)

        lignes = lire_csv(os.path.join(dossier, "fermetures.csv"), ("site", "jour", "libelle"))
        for ligne in lignes:
            cx.execute(
                "INSERT OR IGNORE INTO fermetures (site_code, jour, libelle) VALUES (?, ?, ?)",
                (ligne["site"] or None, lire_fr(ligne["jour"]).isoformat(), ligne["libelle"]),
            )
        comptes["fermetures"] = len(lignes)

        lignes = lire_csv(os.path.join(dossier, "contrats.csv"), ("site", "priorite", "delai"))
        for ligne in lignes:
            cx.execute(
                "INSERT OR REPLACE INTO contrats (site_code, priorite, delai) VALUES (?, ?, ?)",
                (ligne["site"], ligne["priorite"], int(ligne["delai"])),
            )
        comptes["contrats"] = len(lignes)

        lignes = lire_csv(os.path.join(dossier, "pieces.csv"), ("code", "libelle", "stock", "seuil"))
        for ligne in lignes:
            pieces.poser(cx, ligne["code"], ligne["libelle"], int(ligne["stock"]), int(ligne["seuil"]))
        comptes["pieces"] = len(lignes)
    return comptes
'''

PROJET['gestmat/services/relances.py'] = r'''"""Relances quotidiennes : un message par demande échue ou proche de l'échéance."""

import datetime

from gestmat.base.connexion import transaction
from gestmat.commun import horloge
from gestmat.commun.dates import ecrire_fr
from gestmat.commun.parametres import modele, parametres
from gestmat.depots import demandes, journal
from gestmat.regles import codes_journal, droits, statuts

RETARD = "retard"
RAPPEL = "rappel"


def _deja_envoyee(cx, demande, jour):
    return cx.execute(
        "SELECT 1 FROM relances WHERE reference = ? AND envoyee_le = ?", (demande.reference, jour.isoformat())
    ).fetchone()


def a_envoyer(cx, jour):
    """[(demande, genre)] : les retards d'abord, puis les rappels."""
    avance = datetime.timedelta(days=parametres()["relances"]["jours_avant"])
    candidates = demandes.lister(cx, statuts=statuts.OUVERTS, echues_au=jour + avance, tri="echeance")
    triees = []
    for demande in candidates:
        if _deja_envoyee(cx, demande, jour):
            continue
        triees.append((demande, RETARD if demande.echeance < jour else RAPPEL))
    return sorted(triees, key=lambda couple: couple[1] != RETARD)


def rediger(demande, genre):
    return modele("relance_" + genre).format(
        reference=demande.reference,
        titre=demande.titre,
        site=demande.site_code,
        echeance=ecrire_fr(demande.echeance),
        destinataire=demande.technicien or parametres()["relances"]["destinataire_par_defaut"],
    )


def relancer(cx, utilisateur, essai=False):
    """Rend [(reference, genre, message)] ; avec `essai`, rien n'est enregistré."""
    droits.verifier(utilisateur, "relancer")
    jour = horloge.aujourdhui()
    envois = [(d.reference, genre, rediger(d, genre)) for d, genre in a_envoyer(cx, jour)]
    if essai or not envois:
        return envois
    with transaction(cx):
        for reference, genre, _ in envois:
            cx.execute(
                "INSERT INTO relances (reference, envoyee_le, genre) VALUES (?, ?, ?)",
                (reference, jour.isoformat(), genre),
            )
            journal.tracer(cx, utilisateur, codes_journal.RELANCE, reference, genre)
    return envois
'''

PROJET['outils/ancien_bilan.py'] = r'''"""Bilan de la version 1, gardé pour comparer avec les tableaux imprimés d'avant 2023.

    PYTHON outils/ancien_bilan.py demandes.csv

Le fichier a les colonnes site;creee_le;close_le (JJ/MM/AAAA).
"""

import collections
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from gestmat.commun.dates import VIEUX_NOM, lire_fr  # noqa: E402
from gestmat.commun.fichiers import lire_csv  # noqa: E402


def main(chemin):
    delais = collections.defaultdict(list)
    for ligne in lire_csv(chemin, ("site", "creee_le", "close_le")):
        delais[ligne["site"]].append(VIEUX_NOM(lire_fr(ligne["creee_le"]), lire_fr(ligne["close_le"])))
    for site, valeurs in sorted(delais.items()):
        print("%s : %d demandes, %.1f jours" % (site, len(valeurs), sum(valeurs) / len(valeurs)))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
'''

PROJET['outils/anonymiser.py'] = r'''"""Copie une base en remplaçant les noms, pour la donner au support de l'éditeur.

    PYTHON outils/anonymiser.py gestmat.db copie.db
"""

import shutil
import sqlite3
import sys


def anonymiser(source, cible):
    shutil.copyfile(source, cible)
    cx = sqlite3.connect(cible)
    try:
        with cx:
            for rang, (login,) in enumerate(cx.execute("SELECT login FROM utilisateurs ORDER BY login").fetchall(), 1):
                cx.execute("UPDATE utilisateurs SET nom = ? WHERE login = ?", ("Personne %d" % rang, login))
            cx.execute("UPDATE commentaires SET texte = 'texte retiré'")
            cx.execute("UPDATE archive_commentaires SET texte = 'texte retiré'")
    finally:
        cx.close()


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    anonymiser(sys.argv[1], sys.argv[2])
'''

PROJET['tests/__init__.py'] = r''''''

PROJET['tests/base.py'] = r'''"""Base d'essai : deux sites aux calendriers différents, quelques utilisateurs.

Mars 2025 : le 1er est un samedi, le 3 un lundi.
  AAA  lundi-vendredi, fermé le mercredi 12 mars
  BBB  mardi-samedi, aucune fermeture propre
  Tous les sites sont fermés le lundi 21 avril et le jeudi 1er mai.
"""

import contextlib
import io
import json
import os
import shutil
import tempfile
import unittest

from gestmat.base import connexion, migrations
from gestmat.cli.principal import main
from gestmat.depots import referentiel

P1, P2, P3, P4 = "PRIO1", "PRIO2", "PRIO3", "PRIO4"
DELAIS = {P1: 2, P2: 5, P3: 10, P4: 20}

SITES = (("AAA", "Site A", "Nord", "1111100"), ("BBB", "Site B", "Sud", "0111110"))
UTILISATEURS = (
    ("admin", "Ada", "administrateur", None),
    ("lise", "Lise", "lecteur", "AAA"),
    ("tom", "Tom", "technicien", "AAA"),
    ("tess", "Tess", "technicien", "BBB"),
    ("rose", "Rose", "responsable", "AAA"),
    ("remi", "Rémi", "responsable", "BBB"),
)
FERMETURES = (
    ("AAA", "2025-03-12", "Inventaire"),
    (None, "2025-04-21", "Lundi de Pâques"),
    (None, "2025-05-01", "Fête du travail"),
)


class CasBase(unittest.TestCase):
    """Chaque test a sa base, ses fichiers et sa date du jour."""

    def setUp(self):
        self.dossier = tempfile.mkdtemp(prefix="gestmat-test-")
        self.addCleanup(shutil.rmtree, self.dossier, ignore_errors=True)
        self.chemin = os.path.join(self.dossier, "essai.db")
        self._avant = {n: os.environ.get(n) for n in ("GESTMAT_BASE", "GESTMAT_AUJOURDHUI", "GESTMAT_UTILISATEUR")}
        self.addCleanup(self._remettre)
        os.environ["GESTMAT_BASE"] = self.chemin
        os.environ.pop("GESTMAT_UTILISATEUR", None)
        self.jour("2025-03-03")
        with contextlib.closing(connexion.connecter(self.chemin)) as cx:
            migrations.migrer(cx)
            self._peupler(cx)

    def _remettre(self):
        for nom, valeur in self._avant.items():
            if valeur is None:
                os.environ.pop(nom, None)
            else:
                os.environ[nom] = valeur

    def _peupler(self, cx):
        with connexion.transaction(cx):
            for code, nom, region, jours in SITES:
                referentiel.poser(
                    cx, "sites", "code", {"code": code, "nom": nom, "region": region, "jours_ouverts": jours}
                )
                for priorite, delai in DELAIS.items():
                    cx.execute("INSERT INTO contrats VALUES (?, ?, ?)", (code, priorite, delai))
            for login, nom, role, site in UTILISATEURS:
                referentiel.poser(
                    cx, "utilisateurs", "login", {"login": login, "nom": nom, "role": role, "site_code": site}
                )
            for site, jour, libelle in FERMETURES:
                cx.execute("INSERT INTO fermetures (site_code, jour, libelle) VALUES (?, ?, ?)", (site, jour, libelle))
            cx.execute("INSERT INTO equipements VALUES ('EQ-1', 'AAA', 'CVC', 'Chaudière 1', '2015-09-01', 1)")
            cx.execute("INSERT INTO equipements VALUES ('EQ-2', 'BBB', 'Levage', 'Monte-charge', NULL, 2)")
            cx.execute("INSERT INTO pieces VALUES ('FIL-10', 'Filtre 10 µm', 4, 2)")

    def jour(self, texte):
        os.environ["GESTMAT_AUJOURDHUI"] = texte

    def lancer(self, *arguments, qui="admin"):
        """Joue une commande ; rend (code, sortie, erreurs)."""
        sortie, erreurs = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(sortie), contextlib.redirect_stderr(erreurs):
            code = main(["--utilisateur", qui, *arguments])
        return code, sortie.getvalue(), erreurs.getvalue()

    def faire(self, *arguments, qui="admin"):
        """Comme lancer, mais la commande doit réussir ; rend la sortie."""
        code, sortie, erreurs = self.lancer(*arguments, qui=qui)
        self.assertEqual(code, 0, erreurs)
        return sortie

    def lire(self, *arguments, qui="admin"):
        return json.loads(self.faire(*arguments, "--json", qui=qui))

    def creer(self, priorite=P2, site="AAA", titre="Fuite au plafond", technicien=None, equipement=None):
        options = ["--equipement", equipement] if equipement else []
        reference = self.faire("creer", "--site", site, "--titre", titre, "--priorite", priorite, *options).split()[0]
        if technicien:
            self.faire("affecter", reference, technicien)
        return reference

    def ecrire_fichier(self, nom, texte, codage="utf-8"):
        chemin = os.path.join(self.dossier, nom)
        with open(chemin, "w", encoding=codage, newline="") as flux:
            flux.write(texte)
        return chemin
'''

PROJET['tests/test_archivage.py'] = r'''from tests.base import CasBase


class TestArchivage(CasBase):
    def setUp(self):
        super().setUp()
        self.reference = self.creer(technicien="tom", equipement="EQ-1")
        self.faire("commenter", self.reference, "pièce commandée")
        self.faire("utiliser-piece", self.reference, "FIL-10")
        self.jour("2025-03-06")
        self.faire("cloturer", self.reference)
        self.jour("2025-07-01")

    def test_aller_retour(self):
        avant = self.lire("fiche", self.reference)
        self.assertIn(self.reference, self.faire("archiver", "--avant", "2025-06-01"))
        code, _, erreurs = self.lancer("fiche", self.reference)
        self.assertEqual(code, 2)
        self.assertIn("archivée", erreurs)
        self.faire("restaurer", self.reference)
        self.assertEqual(self.lire("fiche", self.reference), avant)

    def test_essai(self):
        self.assertIn(self.reference, self.faire("archiver", "--avant", "2025-06-01", "--essai"))
        self.faire("fiche", self.reference)

    def test_trop_recente_ou_ouverte(self):
        self.creer()
        self.assertEqual(self.faire("archiver", "--avant", "2025-03-06").strip(), "0 demande archivée")

    def test_numeros_non_reutilises(self):
        self.faire("archiver", "--avant", "2025-06-01")
        self.assertNotEqual(self.creer(), self.reference)

    def test_historique_conserve(self):
        self.faire("archiver", "--avant", "2025-06-01")
        codes = [x["code"] for x in self.lire("historique", self.reference)]
        self.assertEqual(codes[-2:], ["CLOTURE", "ARCHIVAGE"])
'''

PROJET['tests/test_calendrier.py'] = r'''import datetime
import unittest

from gestmat.regles.calendrier import Calendrier

J = datetime.date


class TestCalendrier(unittest.TestCase):
    def setUp(self):
        self.semaine = Calendrier("1111100", [J(2025, 3, 12)])
        self.samedi = Calendrier("0111110")

    def test_le_depart_ne_compte_pas(self):
        self.assertEqual(self.semaine.ajouter(J(2025, 3, 3), 1), J(2025, 3, 4))
        self.assertEqual(self.semaine.compter(J(2025, 3, 3), J(2025, 3, 3)), 0)

    def test_saute_la_fin_de_semaine_et_la_fermeture(self):
        self.assertEqual(self.semaine.ajouter(J(2025, 3, 7), 3), J(2025, 3, 13))

    def test_site_ouvert_le_samedi(self):
        self.assertEqual(self.samedi.ajouter(J(2025, 3, 7), 2), J(2025, 3, 11))

    def test_compter_est_l_inverse_d_ajouter(self):
        for calendrier in (self.semaine, self.samedi):
            for nombre in range(1, 25):
                fin = calendrier.ajouter(J(2025, 3, 5), nombre)
                self.assertEqual(calendrier.compter(J(2025, 3, 5), fin), nombre)
'''

PROJET['tests/test_demandes.py'] = r'''from tests.base import P1, P2, P3, CasBase


class TestVieDemande(CasBase):
    def test_creation(self):
        reference = self.creer(P2, equipement="EQ-1")
        fiche = self.lire("fiche", reference)
        self.assertEqual(fiche["statut"], "nouvelle")
        self.assertEqual(fiche["echeance"], "2025-03-10")
        self.assertEqual(fiche["equipement"], "EQ-1")
        self.assertFalse(fiche["en_retard"])

    def test_echeance_suit_le_calendrier_du_site(self):
        self.assertEqual(self.lire("fiche", self.creer(P3, "AAA"))["echeance"], "2025-03-18")
        self.assertEqual(self.lire("fiche", self.creer(P3, "BBB"))["echeance"], "2025-03-15")

    def test_equipement_d_un_autre_site(self):
        code, _, erreurs = self.lancer(
            "creer", "--site", "AAA", "--titre", "x", "--priorite", P2, "--equipement", "EQ-2"
        )
        self.assertEqual(code, 2)
        self.assertIn("EQ-2", erreurs)

    def test_parcours_complet(self):
        reference = self.creer(technicien="tom")
        self.faire("demarrer", reference, qui="tom")
        self.jour("2025-03-06")
        self.faire("cloturer", reference, "--bilan", "joint changé", qui="tom")
        fiche = self.lire("fiche", reference)
        self.assertEqual((fiche["statut"], fiche["close_le"]), ("close", "2025-03-06"))
        codes = [x["code"] for x in self.lire("historique", reference)]
        self.assertEqual(codes, ["CREATION", "AFFECTATION", "DEMARRAGE", "CLOTURE"])

    def test_changer_priorite(self):
        reference = self.creer(P2)
        self.faire("changer-priorite", reference, P1)
        self.assertEqual(self.lire("fiche", reference)["echeance"], "2025-03-05")
        self.assertEqual(self.lancer("changer-priorite", reference, P1)[0], 2)

    def test_transferer(self):
        reference = self.creer(P2)
        self.faire("transferer", reference, "BBB")
        fiche = self.lire("fiche", reference)
        self.assertEqual((fiche["site"], fiche["echeance"]), ("BBB", "2025-03-08"))

    def test_rouvrir(self):
        reference = self.creer(technicien="tom")
        self.faire("cloturer", reference)
        self.faire("rouvrir", reference, "--motif", "fuit encore")
        fiche = self.lire("fiche", reference)
        self.assertEqual((fiche["statut"], fiche["close_le"]), ("en_cours", None))

    def test_passages_interdits(self):
        reference = self.creer()
        self.assertEqual(self.lancer("cloturer", reference)[0], 2)
        self.faire("annuler", reference, "--motif", "doublon")
        for commande in (("demarrer", reference), ("rouvrir", reference), ("affecter", reference, "tom")):
            self.assertEqual(self.lancer(*commande)[0], 2, commande)

    def test_refus_sans_trace(self):
        reference = self.creer()
        avant = self.lire("historique", reference)
        self.lancer("cloturer", reference)
        self.assertEqual(self.lire("historique", reference), avant)
'''

PROJET['tests/test_documentation.py'] = r'''"""Garde-fous : la documentation et la configuration suivent le code."""

import argparse
import os
import re
import unittest

from gestmat.cli.principal import analyseur
from gestmat.commun.parametres import RACINE
from gestmat.regles import codes_journal


def _commandes():
    for action in analyseur()._actions:
        if isinstance(action, argparse._SubParsersAction):
            return sorted(action.choices)
    return []


class TestDocumentation(unittest.TestCase):
    def test_chaque_commande_est_decrite(self):
        with open(os.path.join(RACINE, "docs", "commandes.md"), encoding="utf-8") as flux:
            decrites = set(re.findall(r"^\| `([a-z-]+)", flux.read(), re.M))
        self.assertEqual([c for c in _commandes() if c not in decrites], [])

    def test_codes_du_journal(self):
        codes = {v for n, v in vars(codes_journal).items() if n.isupper() and isinstance(v, str)}
        self.assertEqual(codes, set(codes_journal.LIBELLES))
'''

PROJET['tests/test_droits.py'] = r'''from gestmat.commun.parametres import table_des_droits
from gestmat.regles import droits
from tests.base import CasBase


class TestDroits(CasBase):
    def test_roles_connus(self):
        for action, roles in table_des_droits()["actions"].items():
            self.assertTrue(set(roles) <= set(droits.ROLES), action)

    def test_lecteur(self):
        reference = self.creer(technicien="tom")
        for commande in (("demarrer", reference), ("cloturer", reference), ("bilan", "2025-03")):
            self.assertEqual(self.lancer(*commande, qui="lise")[0], 3, commande)
        self.faire("commenter", reference, "toujours en panne", qui="lise")

    def test_technicien_limite_aux_siennes(self):
        reference = self.creer(technicien="tom")
        self.assertEqual(self.lancer("cloturer", reference, qui="tess")[0], 3)
        self.faire("cloturer", reference, qui="tom")

    def test_responsable_limite_a_son_site(self):
        reference = self.creer(technicien="tom")
        self.assertEqual(self.lancer("cloturer", reference, qui="remi")[0], 3)
        self.faire("cloturer", reference, qui="rose")

    def test_utilisateur_inconnu(self):
        self.assertEqual(self.lancer("liste", qui="personne")[0], 2)
'''

PROJET['tests/test_imports.py'] = r'''import os

from gestmat.commun.fichiers import lire_csv
from tests.base import P1, P2, CasBase

ENTETE = "ref_externe;site;equipement;titre;priorite;date;emetteur\n"


class TestPortail(CasBase):
    def _fichier(self, *lignes, codage="utf-8"):
        return self.ecrire_fichier("portail.csv", ENTETE + "".join(x + "\n" for x in lignes), codage)

    def test_creation_puis_rejeu(self):
        chemin = self._fichier("W1;AAA;EQ-1;Chaudière arrêtée;%s;27/02/2025;mme b" % P2, codage="cp1252")
        self.assertIn("1 créée", self.faire("importer-portail", chemin))
        demande = self.lire("liste")[0]
        self.assertEqual((demande["titre"], demande["echeance"]), ("Chaudière arrêtée", "2025-03-06"))
        journal = self.lire("journal")
        self.assertIn("1 inchangée", self.faire("importer-portail", chemin))
        self.assertEqual(self.lire("journal"), journal)

    def test_mise_a_jour(self):
        self.faire("importer-portail", self._fichier("W1;AAA;;Porte;%s;27/02/2025;mme b" % P2))
        self.assertIn("1 modifiée", self.faire(
            "importer-portail", self._fichier("W1;AAA;;Porte;%s;27/02/2025;mme b" % P1)))
        self.assertEqual(self.lire("liste")[0]["echeance"], "2025-03-03")

    def test_rejets(self):
        chemin = self._fichier(
            "W1;AAA;;Porte;%s;27/02/2025;mme b" % P2,
            "W2;ZZZ;;Porte;%s;27/02/2025;mme b" % P2,
            "W3;AAA;;Porte;%s;2025-02-27;mme b" % P2,
        )
        code, sortie, _ = self.lancer("importer-portail", chemin)
        self.assertEqual(code, 4)
        self.assertIn("3 lignes lues, 1 créée, 0 modifiée, 0 inchangée, 2 rejetées", sortie)
        rejets = lire_csv(os.path.join(self.dossier, "portail.rejets.csv"), ("ref_externe", "erreur"))
        self.assertEqual([r["ref_externe"] for r in rejets], ["W2", "W3"])
        self.assertIn("ZZZ", rejets[0]["erreur"])

    def test_essai_n_ecrit_rien(self):
        chemin = self._fichier("W1;AAA;;Porte;%s;27/02/2025;mme b" % P2, "W2;ZZZ;;x;%s;27/02/2025;mme b" % P2)
        code, sortie, _ = self.lancer("importer-portail", chemin, "--essai")
        self.assertEqual(code, 4)
        self.assertIn("1 créée", sortie)
        self.assertEqual(self.lire("liste"), [])
        self.assertFalse(os.path.exists(os.path.join(self.dossier, "portail.rejets.csv")))

    def test_reserve_a_l_administrateur(self):
        self.assertEqual(self.lancer("importer-portail", self._fichier(), qui="rose")[0], 3)

    def test_colonne_absente(self):
        chemin = self.ecrire_fichier("portail.csv", "ref_externe;site\nW1;AAA\n")
        code, _, erreurs = self.lancer("importer-portail", chemin)
        self.assertEqual(code, 2)
        self.assertIn("priorite", erreurs)


class TestEquipements(CasBase):
    def test_ajout_et_modification(self):
        chemin = self.ecrire_fichier(
            "parc.csv",
            "code;site;famille;libelle;mise_en_service;criticite\n"
            "EQ-1;AAA;CVC;Chaudière 1 bis;01/09/2015;1\nEQ-9;BBB;Serrurerie;Portail;;3\nEQ-8;BBB;x;y;;9\n",
        )
        code, sortie, _ = self.lancer("importer-equipements", chemin)
        self.assertEqual(code, 4)
        self.assertIn("1 créée, 1 modifiée, 0 inchangée, 1 rejetée", sortie)
'''

PROJET['tests/test_listes.py'] = r'''from tests.base import P1, P2, P3, CasBase


class TestListes(CasBase):
    def setUp(self):
        super().setUp()
        self.fuite = self.creer(P1, "AAA", "Fuite d'eau", "tom")
        self.porte = self.creer(P3, "BBB", "Porte bloquée")
        self.lampe = self.creer(P2, "AAA", "Éclairage en panne")

    def _references(self, *arguments):
        return [d["reference"] for d in self.lire(*arguments)]

    def test_filtres(self):
        self.assertEqual(self._references("liste"), [self.fuite, self.porte, self.lampe])
        self.assertEqual(self._references("liste", "--site", "BBB"), [self.porte])
        self.assertEqual(self._references("liste", "--technicien", "tom"), [self.fuite])
        self.assertEqual(self._references("liste", "--tri", "echeance"), [self.fuite, self.lampe, self.porte])

    def test_en_retard(self):
        self.jour("2025-03-05")
        self.assertEqual(self._references("liste", "--en-retard"), [])
        self.jour("2025-03-06")
        self.assertEqual(self._references("liste", "--en-retard"), [self.fuite])

    def test_terminees(self):
        self.faire("annuler", self.porte, "--motif", "erreur")
        self.assertEqual(len(self._references("liste")), 2)
        self.assertEqual(len(self._references("liste", "--toutes")), 3)
        self.assertEqual(self._references("liste", "--statut", "annulee"), [self.porte])

    def test_tableau_lisible(self):
        texte = self.faire("liste")
        self.assertIn("Éclairage en panne", texte)
        self.assertIn("05/03/2025", texte)

    def test_chercher(self):
        self.faire("commenter", self.porte, "la poignée côté cour est cassée")
        self.assertEqual(self._references("chercher", "eclairage"), [self.lampe])
        self.assertEqual(self._references("chercher", "poignee", "porte"), [self.porte])

    def test_fiche_complete(self):
        autre = self.creer(P2, "AAA", "Chaudière froide", equipement="EQ-1")
        jumelle = self.creer(P2, "AAA", "Plus de chauffage", equipement="EQ-1")
        self.faire("commenter", autre, "vu ce matin")
        texte = self.faire("fiche", autre)
        for attendu in ("Chaudière froide", "vu ce matin", jumelle):
            self.assertIn(attendu, texte)

    def test_calendrier(self):
        jours = self.lire("calendrier", "AAA", "--depuis", "2025-03-10", "--jours", "4")
        self.assertEqual([j["ouvre"] for j in jours], [True, True, False, True])
        self.assertEqual(jours[2]["fermeture"], "Inventaire")
'''

PROJET['tests/test_migrations.py'] = r'''import contextlib
import os
import shutil
import tempfile
import unittest

from gestmat.base import connexion, migrations
from gestmat.commun.erreurs import ErreurBase


class TestMigrations(unittest.TestCase):
    def setUp(self):
        self.dossier = tempfile.mkdtemp(prefix="gestmat-test-")
        self.addCleanup(shutil.rmtree, self.dossier, ignore_errors=True)

    def _sql(self, nom, texte):
        with open(os.path.join(self.dossier, nom), "w", encoding="utf-8") as flux:
            flux.write(texte)

    def test_rejouer_ne_fait_rien(self):
        with contextlib.closing(connexion.connecter(":memory:")) as cx:
            self.assertEqual(len(migrations.migrer(cx)), len(migrations.disponibles()))
            self.assertEqual(migrations.migrer(cx), [])
            migrations.verifier(cx)

    def test_fichier_modifie_refuse(self):
        self._sql("001_a.sql", "CREATE TABLE a (x TEXT);\n")
        with contextlib.closing(connexion.connecter(":memory:")) as cx:
            migrations.migrer(cx, self.dossier)
            self._sql("001_a.sql", "CREATE TABLE a (x TEXT, y TEXT);\n")
            with self.assertRaises(ErreurBase):
                migrations.migrer(cx, self.dossier)

    def test_echec_laisse_la_version_precedente(self):
        self._sql("001_a.sql", "CREATE TABLE a (x TEXT);\n")
        self._sql("002_b.sql", "CREATE TABLE b (x TEXT);\nINSERT INTO inconnue VALUES (1);\n")
        with contextlib.closing(connexion.connecter(":memory:")) as cx:
            with self.assertRaises(Exception):
                migrations.migrer(cx, self.dossier)
            self.assertEqual(list(migrations.appliquees(cx)), [1])
            self.assertIsNone(cx.execute("SELECT 1 FROM sqlite_master WHERE name = 'b'").fetchone())

    def test_trou_dans_les_numeros(self):
        self._sql("001_a.sql", "CREATE TABLE a (x TEXT);\n")
        self._sql("003_c.sql", "CREATE TABLE c (x TEXT);\n")
        with self.assertRaises(ErreurBase):
            migrations.disponibles(self.dossier)

    def test_commentaires_et_declencheurs(self):
        texte = "-- titre\n\nCREATE TABLE a (x TEXT);\nCREATE TRIGGER t AFTER INSERT ON a\nBEGIN\n  DELETE FROM a;\nEND;\n"
        self.assertEqual(len(list(migrations.instructions(texte))), 2)
'''

PROJET['tests/test_pieces.py'] = r'''from tests.base import CasBase


class TestPieces(CasBase):
    def test_consommation(self):
        reference = self.creer(technicien="tom")
        self.faire("utiliser-piece", reference, "FIL-10", "--quantite", "3", qui="tom")
        self.assertEqual(self.lire("fiche", reference)["pieces"][0]["quantite"], 3)
        self.assertEqual(self.lire("pieces", "--sous-seuil")[0]["stock"], 1)

    def test_stock_insuffisant(self):
        reference = self.creer(technicien="tom")
        self.assertEqual(self.lancer("utiliser-piece", reference, "FIL-10", "--quantite", "5")[0], 2)
        self.assertEqual(self.lire("pieces")[0]["stock"], 4)
'''

PROJET['tests/test_rapports.py'] = r'''import os

from gestmat.commun.fichiers import lire_csv
from tests.base import P1, P2, P3, CasBase


class TestBilan(CasBase):
    def _site(self, mois, code):
        return next(x for x in self.lire("bilan", mois) if x["site"] == code)

    def test_taux_et_delai_moyen(self):
        a, b = self.creer(P1, technicien="tom"), self.creer(P1, technicien="tom")
        self.jour("2025-03-05")
        self.faire("cloturer", a)
        self.jour("2025-03-10")
        self.faire("cloturer", b)
        ligne = self._site("2025-03", "AAA")
        self.assertEqual((ligne["closes"], ligne["respectees"]), (2, 1))
        self.assertEqual((ligne["taux"], ligne["delai_moyen"]), (50.0, 3.5))

    def test_site_sans_demande(self):
        ligne = self._site("2025-03", "BBB")
        self.assertEqual((ligne["closes"], ligne["taux"]), (0, None))
        self.assertIn("Site B", self.faire("bilan", "2025-03"))

    def test_ne_change_pas_apres_archivage(self):
        reference = self.creer(P2, technicien="tom")
        self.jour("2025-03-07")
        self.faire("cloturer", reference)
        avant = self.lire("bilan", "2025-03")
        self.jour("2025-06-02")
        self.faire("archiver", "--avant", "2025-06-01")
        self.assertEqual(self.lire("bilan", "2025-03"), avant)


class TestExport(CasBase):
    def _exporter(self):
        chemin = os.path.join(self.dossier, "sortie.csv")
        self.faire("exporter", chemin, "--depuis", "2025-03-01", "--jusqu-au", "2025-03-31")
        return lire_csv(chemin, ("reference",))

    def test_contenu(self):
        a = self.creer(P1, equipement="EQ-1", technicien="tom")
        self.creer(P3, "BBB")
        self.jour("2025-03-06")
        self.faire("cloturer", a)
        premiere, seconde = self._exporter()
        self.assertEqual(premiere["famille"], "CVC")
        self.assertEqual((premiere["delai_reel"], premiere["en_retard"]), ("3", "O"))
        self.assertEqual((seconde["delai_reel"], seconde["en_retard"]), ("", "N"))
        self.assertEqual(seconde["echeance"], "15/03/2025")

    def test_positions_des_colonnes(self):
        self.creer()
        entetes = list(self._exporter()[0])
        self.assertEqual(entetes[:3] + entetes[8:14], [
            "reference", "site", "region",
            "creee_le", "echeance", "close_le", "delai_prevu", "delai_reel", "en_retard",
        ])


class TestAutresRapports(CasBase):
    def test_charge(self):
        self.creer(P3, technicien="tom")
        self.creer(P1, technicien="tom")
        self.jour("2025-03-10")
        tom = next(x for x in self.lire("charge") if x["technicien"] == "tom")
        self.assertEqual((tom["ouvertes"], tom["urgentes"], tom["en_retard"]), (2, 1, 1))
        self.assertEqual(tom["prochaine_echeance"], "2025-03-05")

    def test_tableau(self):
        self.creer(P1)
        self.creer(P3)
        valeurs = self.lire("tableau")["sites"][0]
        self.assertEqual((valeurs["ouvertes"], valeurs["non_affectees"]), (2, 2))
        self.assertEqual(valeurs["a_rendre_sous_7_jours"], 1)

    def test_surveiller(self):
        for _ in range(2):
            self.creer(equipement="EQ-1")
        self.creer(site="BBB", equipement="EQ-2")
        lignes = self.lire("surveiller", "--depuis", "2025-03-01", "--jusqu-au", "2025-03-31")
        self.assertEqual([x["code"] for x in lignes], ["EQ-1"])
'''

PROJET['tests/test_relances.py'] = r'''from tests.base import P1, P3, CasBase


class TestRelances(CasBase):
    def setUp(self):
        super().setUp()
        self.courte = self.creer(P1, technicien="tom")
        self.longue = self.creer(P3)

    def test_retard_et_rappel(self):
        self.jour("2025-03-18")
        envois = self.lire("relancer")
        self.assertEqual([(e["reference"], e["genre"]) for e in envois],
                         [(self.courte, "retard"), (self.longue, "rappel")])
        self.assertIn("05/03/2025", envois[0]["message"])

    def test_une_seule_par_jour(self):
        self.jour("2025-03-10")
        self.assertEqual(len(self.lire("relancer", "--essai")), 1)
        self.assertEqual(len(self.lire("relancer")), 1)
        self.assertEqual(self.lire("relancer"), [])
        self.jour("2025-03-11")
        self.assertEqual(len(self.lire("relancer")), 1)

    def test_rien_pour_une_demande_close(self):
        self.faire("cloturer", self.courte)
        self.jour("2025-03-10")
        self.assertEqual(self.lire("relancer"), [])
'''

PROJET['tests/test_textes_dates.py'] = r'''import datetime
import unittest

from gestmat.commun import dates, textes
from gestmat.commun.erreurs import ErreurMetier

J = datetime.date


class TestTextes(unittest.TestCase):
    def test_cle_recherche(self):
        self.assertEqual(textes.cle_recherche("  Éclairage   DÉFAILLANT "), "eclairage defaillant")

    def test_tronquer(self):
        self.assertEqual(textes.tronquer("abcdef", 4), "abc…")
        self.assertEqual(textes.tronquer("abc", 4), "abc")

    def test_nombre_fr(self):
        self.assertEqual(textes.nombre_fr(12.5), "12,5")
        self.assertEqual(textes.nombre_fr(None), "")

    def test_pluriel(self):
        self.assertEqual(textes.pluriel(1, "ligne"), "1 ligne")
        self.assertEqual(textes.pluriel(3, "ligne lue", "lignes lues"), "3 lignes lues")


class TestDates(unittest.TestCase):
    def test_bornes_du_mois(self):
        self.assertEqual(dates.bornes_du_mois("2024-02"), (J(2024, 2, 1), J(2024, 2, 29)))
        self.assertEqual(dates.bornes_du_mois("2025-12"), (J(2025, 12, 1), J(2025, 12, 31)))

    def test_lectures(self):
        self.assertEqual(dates.lire_iso("2025-03-04"), J(2025, 3, 4))
        self.assertEqual(dates.lire_fr("04/03/2025"), J(2025, 3, 4))
        for fonction, texte in ((dates.lire_iso, "04/03/2025"), (dates.lire_fr, "2025-03-04"), (dates.lire_fr, "")):
            with self.assertRaises(ErreurMetier):
                fonction(texte)

    def test_calcul_version_1(self):
        self.assertEqual(dates.VIEUX_NOM(J(2025, 3, 3), J(2025, 3, 7)), VIEUX_CINQ)
'''
