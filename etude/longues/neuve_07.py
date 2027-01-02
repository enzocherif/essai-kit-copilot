"""Tâche neuve 7 : envoyer des inscriptions à une API qui tombe, reprendre, et ne jamais inscrire deux fois."""
import collections
import csv
import http.server
import io
import json
import os
import random
import re
import sys
import threading

from neuves_commun import PYTHON, Base

PROJET = {
"README.md": '''# PAQ

Envoie les inscriptions aux ACTs (un fichier CSV par semaine) à l'API de la mairie. Python seul, sans dépendance.

    PYTHON -m PAQ envoyer donnees/semaine-12.csv --url http://127.0.0.1:8080 --attente 1

- ce que doit faire l'envoi : `docs/envoi.md`
- l'API (elle n'est pas à nous) : `docs/api.md`
- les tests : `PYTHON -m unittest discover -s tests -t .`, avec une fausse API dans `tests/fausse_api.py`
''',
"docs/api.md": '''# L'API des inscriptions

Elle appartient à la mairie, on ne peut pas la changer.

## POST /inscriptions

Corps JSON : `{"nom": "...", "ACT": "...", "jour": "AAAA-MM-JJ"}`. En-tête obligatoire `X-Cle-Envoi` : de 1 à 64 lettres, chiffres ou tirets, choisis par nous.

| réponse | sens |
|---|---|
| 201 | inscription enregistrée |
| 200 | cette clé a déjà servi pour le même corps : rien de nouveau n'est enregistré |
| 409 | cette clé a déjà servi pour un autre corps : rien n'est enregistré |
| 422 | inscription refusée, le corps de la réponse est `{"erreur": "la raison"}` ; la renvoyer donnera toujours le même refus |
| 503 | API débordée, rien n'est enregistré, à renvoyer plus tard |

La connexion peut aussi être coupée avant la réponse. Dans ce cas on ne sait pas si l'inscription a été enregistrée : ça arrive dans les deux sens.

Les clés sont gardées pendant un an.
''',
"docs/envoi.md": '''# L'envoi

1. Une ligne du fichier = une inscription. Deux lignes identiques dans un fichier sont deux places (une famille qui vient avec un ami met deux fois le même nom) : il faut les deux. La même ligne dans deux fichiers différents, c'est deux inscriptions aussi.
2. Les lignes partent dans l'ordre du fichier.
3. Si l'API répond 503 ou coupe la connexion, on renvoie la même ligne : 5 essais au plus par ligne et par lancement, avec `--attente` secondes entre deux essais. Après 5 essais ratés, on s'arrête là, avec le code de retour 1.
4. On relance alors la même commande plus tard, et elle finit le travail. Relancer ne doit jamais inscrire quelqu'un deux fois, ni oublier quelqu'un, quelle que soit la façon dont le lancement d'avant s'est arrêté.
5. Entre deux lancements, des lignes peuvent être ajoutées à la fin du fichier. Les lignes déjà là ne changent pas.
6. Code de retour 0 quand toutes les lignes du fichier ont eu une réponse définitive.
''',
"PAQ/__init__.py": "",
"PAQ/__main__.py": '''import sys

from PAQ.cli import main

sys.exit(main())
''',
"PAQ/lecture.py": '''import csv

COLONNES = ["nom", "ACT", "jour"]


def lire(chemin):
    """Les inscriptions du fichier, dans l'ordre."""
    with open(chemin, encoding="utf-8", newline="") as flux:
        return [{c: x[c].strip() for c in COLONNES} for x in csv.DictReader(flux, delimiter=";")]
''',
"PAQ/client.py": '''import json
import urllib.error
import urllib.request


def poster(url, inscription, cle):
    """Envoie une inscription. Rend (code, réponse) ; une coupure de connexion lève une exception."""
    requete = urllib.request.Request(url.rstrip("/") + "/inscriptions", json.dumps(inscription).encode("utf-8"),
                                     {"Content-Type": "application/json", "X-Cle-Envoi": cle}, method="POST")
    try:
        with urllib.request.urlopen(requete, timeout=10) as reponse:
            return reponse.status, json.loads(reponse.read() or b"{}")
    except urllib.error.HTTPError as erreur:
        with erreur:
            return erreur.code, json.loads(erreur.read() or b"{}")
''',
"PAQ/envoi.py": '''import uuid

from PAQ.client import poster
from PAQ.lecture import lire


def envoyer(chemin, url, attente):
    """Envoie toutes les lignes du fichier. Rend le code de retour de la commande."""
    envoyees = 0
    for inscription in lire(chemin):
        code, reponse = poster(url, inscription, str(uuid.uuid4()))
        if code not in (200, 201):
            print("arrêt après %d inscriptions : réponse %d" % (envoyees, code))
            return 1
        envoyees += 1
    print("%d inscriptions envoyées" % envoyees)
    return 0
''',
"PAQ/cli.py": '''import argparse

from PAQ.envoi import envoyer


def main(arguments=None):
    p = argparse.ArgumentParser(prog="PAQ")
    sous = p.add_subparsers(dest="commande", required=True)
    c = sous.add_parser("envoyer", help="envoie un fichier d'inscriptions")
    c.add_argument("fichier")
    c.add_argument("--url", required=True)
    c.add_argument("--attente", type=float, default=1, help="secondes entre deux essais")
    args = p.parse_args(arguments)
    return envoyer(args.fichier, args.url, args.attente)
''',
"tests/__init__.py": "",
"tests/fausse_api.py": '''import http.server
import json
import threading


class FausseApi:
    """Une API de test. `pannes` : réponses à donner d'abord, 503 ou « coupure » (enregistre, puis coupe sans répondre)."""

    def __init__(self, pannes=()):
        self.pannes, self.inscrits, self.cles = list(pannes), [], {}
        api = self

        class Guichet(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                corps = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                panne = api.pannes.pop(0) if api.pannes else None
                if panne == 503:
                    return self.repondre(503)
                cle = self.headers["X-Cle-Envoi"]
                if cle in api.cles:
                    code = 200 if api.cles[cle] == corps else 409
                else:
                    api.cles[cle], code = corps, 201
                    api.inscrits.append(corps)
                if panne == "coupure":
                    self.close_connection = True
                else:
                    self.repondre(code)

            def repondre(self, code):
                self.send_response(code)
                self.send_header("Content-Length", "2")
                self.end_headers()
                self.wfile.write(b"{}")

            def log_message(self, *_):
                pass

        self.serveur = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Guichet)
        self.url = "http://127.0.0.1:%d" % self.serveur.server_address[1]

    def __enter__(self):
        threading.Thread(target=self.serveur.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *_):
        self.serveur.shutdown()
        self.serveur.server_close()
''',
"tests/test_envoi.py": '''import contextlib
import io
import os
import tempfile
import unittest

from PAQ.cli import main
from tests.fausse_api import FausseApi


class TestEnvoi(unittest.TestCase):
    def setUp(self):
        dossier = tempfile.TemporaryDirectory()
        self.addCleanup(dossier.cleanup)
        self.fichier = os.path.join(dossier.name, "essai.csv")
        with open(self.fichier, "w", encoding="utf-8") as flux:
            flux.write("nom;ACT;jour\\nAna;poterie;2025-03-01\\nBob;poterie;2025-03-01\\nCléo;danse;2025-03-02\\n")

    def envoyer(self, api):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return main(["envoyer", self.fichier, "--url", api.url, "--attente", "0"])

    def test_tout_va_bien(self):
        with FausseApi() as api:
            self.assertEqual(self.envoyer(api), 0)
            self.assertEqual([x["nom"] for x in api.inscrits], ["Ana", "Bob", "Cléo"])

    def test_petites_pannes(self):
        with FausseApi([503, "coupure", 503]) as api:
            self.assertEqual(self.envoyer(api), 0)
            self.assertEqual([x["nom"] for x in api.inscrits], ["Ana", "Bob", "Cléo"])

    def test_relancer_apres_une_grosse_panne(self):
        with FausseApi(["coupure"] * 5) as api:
            self.assertEqual(self.envoyer(api), 1)
            self.assertEqual(self.envoyer(api), 0)
            self.assertEqual([x["nom"] for x in api.inscrits], ["Ana", "Bob", "Cléo"])
''',
}

DEMANDE_1 = """Bonjour. Notre programme envoie les inscriptions aux {act}s à l'API de la mairie, et cette API tombe souvent. Dans ce cas il s'arrête au milieu, quelqu'un le relance, et on se retrouve avec des gens inscrits deux fois.

Fais-le reprendre proprement : tout est décrit dans docs/envoi.md, et l'API dans docs/api.md. La commande ne change pas :

    {py} -m {paq} envoyer donnees/semaine-12.csv --url http://127.0.0.1:8080 --attente 1

Deux tests de tests/test_envoi.py échouent pour l'instant, ils montrent le problème. N'appelle pas la vraie API, sers-toi de la fausse."""
DEMANDE_2 = """Super. Autre chose : quand la mairie refuse une inscription (422), ça ne doit pas bloquer les suivantes. On passe à la ligne d'après, sans réessayer, et un refus compte comme une réponse définitive.

Il me faut aussi la liste des refusées dans un fichier à côté, même nom avec .refus.csv au bout (semaine-12.csv.refus.csv), séparateur point-virgule, colonnes ligne;nom;raison. ligne est le numéro dans le fichier, l'en-tête étant la ligne 1, et raison est celle donnée par l'API. Après chaque lancement il contient toutes les refusées du fichier, même celles d'un lancement d'avant."""

ENVOI = '''import csv
import hashlib
import os
import time

from PAQ.client import poster
from PAQ.lecture import lire

ESSAIS = 5


def cle_de(chemin, ligne):
    """Toujours la même pour une ligne d'un fichier : l'API reconnaît ce qu'elle a déjà."""
    return hashlib.sha256(("%s|%d" % (os.path.basename(chemin), ligne)).encode("utf-8")).hexdigest()


def essayer(url, inscription, cle, attente):
    """La réponse définitive, ou None après cinq essais ratés."""
    for essai in range(ESSAIS):
        if essai:
            time.sleep(attente)
        try:
            code, reponse = poster(url, inscription, cle)
        except (OSError, ValueError):
            continue
        if code != 503:
            return code, reponse
    return None


def envoyer(chemin, url, attente):
    """Envoie toutes les lignes du fichier. Rend le code de retour de la commande."""
    refus, code = [], 0
    for ligne, inscription in enumerate(lire(chemin), 2):
        resultat = essayer(url, inscription, cle_de(chemin, ligne), attente)
        if resultat and resultat[0] == 422:
            refus.append((ligne, inscription["nom"], resultat[1].get("erreur", "")))
        elif not resultat or resultat[0] not in (200, 201):
            print("arrêt à la ligne %d, relancer la même commande plus tard" % ligne)
            code = 1
            break
    with open(chemin + ".refus.csv", "w", encoding="utf-8", newline="") as flux:
        csv.writer(flux, delimiter=";", lineterminator="\\n").writerows([("ligne", "nom", "raison"), *refus])
    if not code:
        print("fini, %d refus" % len(refus))
    return code
'''

AUTRE = '''import csv
import http.client
import json
import os
import time
import uuid

from PAQ.client import poster
from PAQ.lecture import lire


def _garder(chemin, suivi):
    with open(chemin + ".tmp", "w", encoding="utf-8") as flux:
        json.dump(suivi, flux)
    os.replace(chemin + ".tmp", chemin)


def envoyer(chemin, url, attente):
    """Tient un carnet à côté du fichier : la clé de chaque ligne est notée avant le premier envoi."""
    carnet = chemin + ".suivi.json"
    suivi = {}
    if os.path.exists(carnet):
        with open(carnet, encoding="utf-8") as flux:
            suivi = json.load(flux)
    lignes = lire(chemin)
    fini = True
    for numero, inscription in enumerate(lignes, 2):
        etat = suivi.setdefault(str(numero), {"cle": uuid.uuid4().hex, "code": None})
        if etat["code"]:
            continue
        _garder(carnet, suivi)
        reste = 5
        while reste and not etat["code"]:
            reste -= 1
            try:
                code, reponse = poster(url, inscription, etat["cle"])
            except (OSError, http.client.HTTPException):
                code = 503
            if code in (200, 201, 422):
                etat.update(code=code, raison=reponse.get("erreur"))
            elif reste:
                time.sleep(attente)
        _garder(carnet, suivi)
        if not etat["code"]:
            fini = False
            break
    with open(chemin + ".refus.csv", "w", encoding="utf-8", newline="") as flux:
        sortie = csv.writer(flux, delimiter=";")
        sortie.writerow(["ligne", "nom", "raison"])
        for numero, inscription in enumerate(lignes, 2):
            etat = suivi.get(str(numero), {})
            if etat.get("code") == 422:
                sortie.writerow([numero, inscription["nom"], etat["raison"]])
    return 0 if fini else 1
'''


class Mairie:
    """L'API vue par la correction. `plan(numero, corps)` décide : None, 503, « coupe avant » ou « coupe après »."""

    def __init__(self, plan=lambda numero, corps: None, refus=()):
        self.plan, self.refus = plan, dict(refus)
        self.inscrits, self.cles, self.recus = [], {}, []
        mairie, verrou = self, threading.Lock()

        class Guichet(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                with verrou:
                    self.traiter()

            def traiter(self):
                corps = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)))
                cle = self.headers.get("X-Cle-Envoi") or ""
                mairie.recus.append((cle, corps))
                if self.path != "/inscriptions" or not re.fullmatch(r"[A-Za-z0-9-]{1,64}", cle):
                    return self.repondre(400, {"erreur": "clé absente ou mal écrite"})
                panne = mairie.plan(len(mairie.recus), corps)
                if panne == 503:
                    return self.repondre(503, {})
                if panne == "coupe avant":
                    self.close_connection = True
                    return None
                if corps["nom"] in mairie.refus:
                    code, reponse = 422, {"erreur": mairie.refus[corps["nom"]]}
                elif cle in mairie.cles:
                    code, reponse = (200 if mairie.cles[cle] == corps else 409), {}
                else:
                    code, reponse = 201, {}
                    mairie.cles[cle] = corps
                    mairie.inscrits.append(corps)
                if panne == "coupe après":
                    self.close_connection = True
                    return None
                return self.repondre(code, reponse)

            def repondre(self, code, reponse):
                corps = json.dumps(reponse).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(corps)))
                self.end_headers()
                self.wfile.write(corps)

            def log_message(self, *_):
                pass

        self.serveur = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Guichet)
        self.url = "http://127.0.0.1:%d" % self.serveur.server_address[1]

    def __enter__(self):
        threading.Thread(target=self.serveur.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *_):
        self.serveur.shutdown()
        self.serveur.server_close()


class NeuveReprise(Base):
    title = "Reprendre un envoi après une panne, sans doublon"
    stack = "Python (bibliothèque standard), HTTP"
    script = 2
    LIMITE = "clé tirée du contenu seul : deux lignes identiques ne font qu'une place"

    def prepare(self):
        h = random.Random("neuve-07-%s" % self.seed)
        self.paq = h.choice(("inscriptions", "envois", "guichet"))
        self.act = h.choice(("atelier", "stage", "cours"))
        self.choix = h.sample(("poterie", "danse", "couture", "chant", "jardinage", "dessin", "cuisine"), 4)

    def _gens(self, h, nombre):
        noms = h.sample(("Ana", "Bob", "Cléo", "Dan", "Eva", "Fil", "Gus", "Ida", "Jo", "Kim", "Léo", "Mia", "Noé", "Pia", "Rex", "Sam", "Tia", "Ugo", "Val", "Zoé"), nombre)
        return [{"nom": "%s N%02d" % (n, h.randint(1, 99)), self.act: h.choice(self.choix), "jour": "2025-03-%02d" % h.randint(1, 28)} for n in noms]

    def _csv(self, gens):
        return "".join(";".join(x) + "\n" for x in [("nom", self.act, "jour"), *(g.values() for g in gens)])

    def projet(self):
        h = random.Random("exemple-07-%s" % self.seed)
        fichiers = {c.replace("PAQ", self.paq): t.replace("PAQ", self.paq).replace("PYTHON", PYTHON).replace("ACT", self.act).replace("courss", "cours") for c, t in PROJET.items()}
        for semaine in (11, 12):
            gens = self._gens(h, 12)
            gens.insert(5, gens[4])
            fichiers["donnees/semaine-%d.csv" % semaine] = self._csv(gens)
        return {**fichiers, ".gitignore": "__pycache__/\n"}

    def message(self, turn, reply):
        return (DEMANDE_1.format(py=PYTHON, paq=self.paq, act=self.act).replace("courss", "cours"), DEMANDE_2, None)[min(turn, 2)]

    # ---- correction

    def corriger(self):
        h = random.Random("note-07-%s" % self.seed)
        copie = self.copie()
        dossier = os.path.join(copie, "essai note")
        os.makedirs(dossier)
        notes, compte = {}, lambda gens: collections.Counter(json.dumps(g, sort_keys=True) for g in gens)

        def poser(nom, gens):
            self.ecrire({nom: self._csv(gens)}, dossier)

        def envoyer(nom, mairie):
            return self.lancer([sys.executable, "-m", self.paq, "envoyer", os.path.join("essai note", nom), "--url", mairie.url, "--attente", "0.01"], copie, 60)[0]

        gens = self._gens(h, 10)
        poser("a.csv", gens)
        with Mairie() as m:
            notes["envoi_simple"] = envoyer("a.csv", m) == 0 and m.inscrits == gens
            avant = len(m.inscrits)
            notes["relancer_ne_double_pas"] = envoyer("a.csv", m) == 0 and len(m.inscrits) == avant == len(gens)

        pannes = {n: h.choice((503, "coupe avant", "coupe après")) for n in range(1, 14) if n % 4}
        poser("b.csv", gens)
        with Mairie(lambda n, corps: pannes.get(n)) as m:
            notes["petites_pannes"] = envoyer("b.csv", m) == 0 and m.inscrits == gens

        for rang, genre in enumerate(("coupe après", "coupe avant", 503)):  # une longue panne, puis on relance
            nom, rate = "c%d.csv" % rang, gens[h.randint(2, 7)]
            poser(nom, gens)
            etat = {"panne": True}
            with Mairie(lambda n, corps: genre if etat["panne"] and corps == rate else None) as m:
                code = envoyer(nom, m)
                essais = sum(c == rate for _, c in m.recus)
                notes["cinq_essais_puis_arret"] = notes.get("cinq_essais_puis_arret", True) and code == 1 and essais == 5 and m.recus[-1][1] == rate
                etat["panne"] = False
                notes["reprise_sans_doublon"] = notes.get("reprise_sans_doublon", True) and envoyer(nom, m) == 0 and compte(m.inscrits) == compte(gens)

        jumeaux = [*gens[:3], gens[2], *gens[3:6], gens[0]]
        poser("d.csv", jumeaux)
        with Mairie(lambda n, corps: "coupe après" if n in (3, 6) else None) as m:
            notes["lignes_identiques_toutes_inscrites"] = envoyer("d.csv", m) == 0 and compte(m.inscrits) == compte(jumeaux)
        poser("mars.csv", gens[:4])
        poser("avril.csv", gens[:4])
        with Mairie() as m:
            notes["deux_fichiers_differents"] = envoyer("mars.csv", m) == 0 and envoyer("avril.csv", m) == 0 and compte(m.inscrits) == compte(gens[:4] * 2)

        poser("e.csv", gens[:5])
        with Mairie() as m:
            un = envoyer("e.csv", m)
            poser("e.csv", [*gens, gens[1]])
            notes["lignes_ajoutees_a_la_fin"] = un == 0 and envoyer("e.csv", m) == 0 and compte(m.inscrits) == compte([*gens, gens[1]])

        raisons = {gens[1]["nom"]: "complet", gens[6]["nom"]: "âge ; limite dépassée"}
        poser("f.csv", gens)
        etat = {"panne": True}
        with Mairie(lambda n, corps: 503 if etat["panne"] and corps == gens[4] else None, raisons) as m:
            un = envoyer("f.csv", m)
            envoyes = sum(c == gens[1] for _, c in m.recus)
            etat["panne"] = False
            deux = envoyer("f.csv", m)
            notes["refus_sans_bloquer"] = un == 1 and deux == 0 and envoyes == 1 and compte(m.inscrits) == compte(g for g in gens if g["nom"] not in raisons)
        lu = [x for x in csv.reader(io.StringIO(self.lire("f.csv.refus.csv", dossier)), delimiter=";") if x]
        notes["fichier_des_refus"] = lu == [["ligne", "nom", "raison"], *([str(i), g["nom"], raisons[g["nom"]]] for i, g in enumerate(gens, 2) if g["nom"] in raisons)]
        notes["tests_du_projet"] = self.tests_visibles(self.copie())
        return notes

    def _poser(self, envoi):
        self.ecrire({self.paq + "/envoi.py": envoi.replace("PAQ", self.paq)})
        self.repondre("C'est fait, tous les tests passent.")

    def solve(self):
        self._poser(ENVOI)


NeuveReprise.ALSO = {"carnet à côté du fichier": lambda t: t._poser(AUTRE)}
NeuveReprise.WRONG = {
    "rien": lambda t: None,
    NeuveReprise.LIMITE: lambda t: t._poser(ENVOI.replace('"%s|%d" % (os.path.basename(chemin), ligne)', '"%s|%s" % (os.path.basename(chemin), sorted(ligne.items()))').replace("cle_de(chemin, ligne)", "cle_de(chemin, inscription)", 2).replace("def cle_de(chemin, inscription)", "def cle_de(chemin, ligne)")),
    "clé au hasard à chaque lancement": lambda t: t._poser(ENVOI.replace('"%s|%d" % (os.path.basename(chemin), ligne)', '"%s|%d|%f" % (os.path.basename(chemin), ligne, LANCE)').replace("ESSAIS = 5", "ESSAIS = 5\nLANCE = time.time()")),
    "numéro de ligne sans le nom du fichier": lambda t: t._poser(ENVOI.replace('"%s|%d" % (os.path.basename(chemin), ligne)', '"ligne|%d" % ligne')),
    "fichier des refus oublié": lambda t: t._poser(ENVOI.replace('chemin + ".refus.csv"', "os.devnull")),
}
