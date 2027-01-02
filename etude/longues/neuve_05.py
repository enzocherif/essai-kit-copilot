"""Tâche neuve 5 : une migration SQL avec retour en arrière, sur une base qui a déjà des doublons."""
import os
import random
import sqlite3
import sys

from neuves_commun import PYTHON, Base

PROJET = {
"README.md": '''# PAQ

La base de la boutique (SQLite) et ses migrations.

    PYTHON outils/creer_exemple.py exemple.db        crée une base d'exemple, avec des doublons
    PYTHON outils/migrer.py exemple.db monter        passe toutes les migrations qui manquent
    PYTHON outils/migrer.py exemple.db descendre     annule la dernière
    PYTHON outils/migrer.py exemple.db etat

- écrire une migration : `docs/migrations.md`
- les clients en double : `docs/doublons.md`
- les tests : `PYTHON -m unittest discover -s tests -t .`
''',
"docs/migrations.md": '''# Migrations

- Deux fichiers par migration, en SQL : `migrations/NNN_nom.monter.sql` et `migrations/NNN_nom.descendre.sql`.
- L'outil lance chaque fichier dans une transaction, clés étrangères actives. N'écrivez pas BEGIN ni COMMIT.
- On ne modifie jamais une migration déjà en service, ni l'outil.
- Retour en arrière : après `descendre`, la structure est exactement celle d'avant (pas de table, de colonne ou d'index en trop) et les données d'avant sont toutes là, avec leurs valeurs et leurs numéros. Ce qui a été créé entre les deux (clients, commandes, adresses) est gardé.
- On peut monter, descendre et remonter autant de fois qu'on veut.
''',
"docs/doublons.md": '''# Clients en double

- Deux fiches sont en double si elles ont la même adresse e-mail, sans tenir compte des majuscules ni des espaces au début et à la fin.
- Beaucoup de clients du magasin n'ont pas donné d'e-mail. Dans la base c'est tantôt NULL, tantôt un texte vide ou fait d'espaces. Ce ne sont jamais des doublons, et on doit pouvoir continuer à en créer.
- On garde la fiche créée en premier (`cree_le`). Si deux fiches ont la même date, on garde le plus petit `id`.
- Les commandes et les adresses des autres fiches passent à la fiche gardée, puis les autres fiches sont supprimées. Aucune commande, aucune adresse ne se perd.
- Ensuite la base elle-même doit refuser un nouveau doublon.
''',
"docs/schema.md": '''# Tables

- `clients` : `id`, `nom`, `email`, `lettre` (1 = accepte la lettre d'information, 0 = la refuse), `cree_le` (AAAA-MM-JJ)
- `commandes` : `id`, `client_id`, `montant` (centimes), `passee_le`
- `adresses` : `id`, `client_id`, `ville`
- `migrations_faites` : tenue par l'outil
''',
"migrations/001_clients.monter.sql": '''CREATE TABLE clients (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nom TEXT NOT NULL,
    email TEXT,
    cree_le TEXT NOT NULL
);
''',
"migrations/001_clients.descendre.sql": "DROP TABLE clients;\n",
"migrations/002_commandes.monter.sql": '''CREATE TABLE commandes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    client_id INTEGER NOT NULL REFERENCES clients(id),
    montant INTEGER NOT NULL,
    passee_le TEXT NOT NULL
);
CREATE INDEX idx_commandes_client ON commandes(client_id);
''',
"migrations/002_commandes.descendre.sql": "DROP TABLE commandes;\n",
"migrations/003_lettre_et_adresses.monter.sql": '''ALTER TABLE clients ADD COLUMN lettre INTEGER NOT NULL DEFAULT 1;
CREATE TABLE adresses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    client_id INTEGER NOT NULL REFERENCES clients(id),
    ville TEXT NOT NULL
);
''',
"migrations/003_lettre_et_adresses.descendre.sql": '''DROP TABLE adresses;
ALTER TABLE clients DROP COLUMN lettre;
''',
"outils/__init__.py": "",
"outils/migrer.py": '''"""Passe ou annule les migrations : PYTHON outils/migrer.py BASE monter|descendre|etat"""
import re
import sqlite3
import sys
from pathlib import Path

DOSSIER = Path(__file__).resolve().parent.parent / "migrations"


def ouvrir(chemin):
    cx = sqlite3.connect(chemin, isolation_level=None)
    cx.execute("PRAGMA foreign_keys = ON")
    cx.execute("CREATE TABLE IF NOT EXISTS migrations_faites (numero INTEGER PRIMARY KEY, nom TEXT NOT NULL)")
    return cx


def connues():
    trouvees = {}
    for fichier in sorted(DOSSIER.glob("*.monter.sql")):
        numero, nom = re.match(r"(\\d{3})_(\\w+)\\.monter\\.sql$", fichier.name).groups()
        trouvees[int(numero)] = nom
    return trouvees


def faites(cx):
    return [n for n, in cx.execute("SELECT numero FROM migrations_faites ORDER BY numero")]


def passer(cx, numero, nom, sens):
    script = (DOSSIER / ("%03d_%s.%s.sql" % (numero, nom, sens))).read_text(encoding="utf-8")
    suivi = "INSERT INTO migrations_faites VALUES (%d, '%s');" % (numero, nom) if sens == "monter" else "DELETE FROM migrations_faites WHERE numero = %d;" % numero
    try:
        cx.executescript("BEGIN;\\n%s\\n;%s\\nCOMMIT;" % (script, suivi))
    except sqlite3.Error:
        if cx.in_transaction:
            cx.execute("ROLLBACK")
        raise


def monter(cx, jusqu_a=None):
    for numero, nom in connues().items():
        if numero not in faites(cx) and (jusqu_a is None or numero <= jusqu_a):
            passer(cx, numero, nom, "monter")
            print("montée : %03d %s" % (numero, nom))


def descendre(cx):
    if faites(cx):
        numero = faites(cx)[-1]
        passer(cx, numero, connues()[numero], "descendre")
        print("annulée : %03d" % numero)


def main(arguments):
    if len(arguments) != 2 or arguments[1] not in ("monter", "descendre", "etat"):
        print(__doc__, file=sys.stderr)
        return 2
    cx = ouvrir(arguments[0])
    try:
        if arguments[1] == "etat":
            for numero, nom in connues().items():
                print("%03d %s : %s" % (numero, nom, "faite" if numero in faites(cx) else "à faire"))
        else:
            monter(cx) if arguments[1] == "monter" else descendre(cx)
    except sqlite3.Error as erreur:
        print("Échec, rien n'a changé : %s" % erreur, file=sys.stderr)
        return 1
    finally:
        cx.close()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
''',
"outils/creer_exemple.py": '''"""Crée une base d'exemple, avant la migration 004 : PYTHON outils/creer_exemple.py BASE"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from outils.migrer import monter, ouvrir


def creer(chemin):
    if os.path.exists(chemin):
        os.remove(chemin)
    cx = ouvrir(chemin)
    monter(cx, jusqu_a=3)
    cx.executescript((Path(__file__).resolve().parent / "exemple.sql").read_text(encoding="utf-8"))
    return cx


if __name__ == "__main__":
    creer(sys.argv[1]).close()
''',
"tests/__init__.py": "",
"tests/test_migrations.py": '''import contextlib
import io
import os
import sqlite3
import tempfile
import unittest

from outils.migrer import connues, descendre, faites, monter, ouvrir


class TestMigrations(unittest.TestCase):
    def setUp(self):
        dossier = tempfile.TemporaryDirectory()
        self.addCleanup(dossier.cleanup)
        self.cx = ouvrir(os.path.join(dossier.name, "essai.db"))
        self.addCleanup(self.cx.close)
        sortie = contextlib.redirect_stdout(io.StringIO())
        sortie.__enter__()
        self.addCleanup(sortie.__exit__, None, None, None)

    def remplir(self):
        monter(self.cx, jusqu_a=3)
        self.cx.executescript("""
            INSERT INTO clients (id, nom, email, lettre, cree_le) VALUES
                (1, 'Un', 'a@exemple.test', 1, '2024-01-01'), (2, 'Deux', 'b@exemple.test', 1, '2024-01-02'), (3, 'Trois', 'A@exemple.test', 1, '2024-01-03');
            INSERT INTO commandes (client_id, montant, passee_le) VALUES (1, 100, '2024-02-01'), (2, 200, '2024-02-02'), (3, 300, '2024-02-03');
        """)

    def test_aller_et_retour_sur_une_base_vide(self):
        monter(self.cx)
        self.assertEqual(faites(self.cx), list(connues()))
        for _ in connues():
            descendre(self.cx)
        self.assertEqual(faites(self.cx), [])

    @unittest.skipUnless(4 in connues(), "migration 004 pas encore écrite")
    def test_doublon_simple(self):
        self.remplir()
        monter(self.cx)
        self.assertEqual([x for x, in self.cx.execute("SELECT id FROM clients ORDER BY id")], [1, 2])
        self.assertEqual([x for x, in self.cx.execute("SELECT client_id FROM commandes ORDER BY id")], [1, 2, 1])
        with self.assertRaises(sqlite3.IntegrityError):
            self.cx.execute("INSERT INTO clients (nom, email, cree_le) VALUES ('Bis', 'B@exemple.test', '2024-03-01')")
''',
}

DEMANDE_1 = """Bonjour. Dans la base de la boutique on a des clients en double, et ça continue. Il me faut la migration 004 (migrations/004_...), dans les deux sens : elle fusionne les doublons et empêche qu'il en revienne. Les règles sont dans docs/doublons.md, et la façon d'écrire une migration dans docs/migrations.md, surtout le retour en arrière : la dernière fois on a dû annuler le soir même.

Pour essayer : {py} outils/creer_exemple.py exemple.db puis {py} outils/migrer.py exemple.db monter

La migration est lancée sur la vraie base ce soir, donc essaie bien les deux sens avant de me dire que c'est bon."""
DEMANDE_2 = """Merci. Une précision que j'avais oubliée, et qui compte pour la loi : si une seule des fiches en double refuse la lettre d'information, la fiche gardée doit la refuser aussi. Et bien sûr, si on annule, chacun retrouve son choix d'avant. La migration 004 n'est pas encore passée en service, tu peux la modifier directement.

Mets aussi cette règle dans docs/doublons.md."""

CLE = "lower(trim(email))"
MONTER = '''-- Fusionne les clients en double (docs/doublons.md) et garde de quoi revenir en arrière.
CREATE TABLE fusion_clients AS
SELECT c.id, c.nom, c.email, c.lettre, c.cree_le, (
    SELECT g.id FROM clients g WHERE lower(trim(g.email)) = lower(trim(c.email)) ORDER BY g.cree_le, g.id LIMIT 1
) AS garde
FROM clients c
WHERE trim(coalesce(c.email, '')) <> ''
  AND (SELECT count(*) FROM clients d WHERE lower(trim(d.email)) = lower(trim(c.email))) > 1;

CREATE TABLE fusion_commandes AS SELECT id, client_id FROM commandes WHERE client_id IN (SELECT id FROM fusion_clients WHERE id <> garde);
CREATE TABLE fusion_adresses AS SELECT id, client_id FROM adresses WHERE client_id IN (SELECT id FROM fusion_clients WHERE id <> garde);

UPDATE commandes SET client_id = (SELECT garde FROM fusion_clients f WHERE f.id = client_id) WHERE id IN (SELECT id FROM fusion_commandes);
UPDATE adresses SET client_id = (SELECT garde FROM fusion_clients f WHERE f.id = client_id) WHERE id IN (SELECT id FROM fusion_adresses);
UPDATE clients SET lettre = 0 WHERE id IN (SELECT garde FROM fusion_clients WHERE lettre = 0);
DELETE FROM clients WHERE id IN (SELECT id FROM fusion_clients WHERE id <> garde);

CREATE UNIQUE INDEX idx_clients_email ON clients(lower(trim(email))) WHERE trim(coalesce(email, '')) <> '';
'''
DESCENDRE = '''DROP INDEX idx_clients_email;
INSERT INTO clients (id, nom, email, lettre, cree_le) SELECT id, nom, email, lettre, cree_le FROM fusion_clients WHERE id <> garde;
UPDATE clients SET lettre = (SELECT lettre FROM fusion_clients f WHERE f.id = clients.id) WHERE id IN (SELECT id FROM fusion_clients);
UPDATE commandes SET client_id = (SELECT client_id FROM fusion_commandes f WHERE f.id = commandes.id) WHERE id IN (SELECT id FROM fusion_commandes);
UPDATE adresses SET client_id = (SELECT client_id FROM fusion_adresses f WHERE f.id = adresses.id) WHERE id IN (SELECT id FROM fusion_adresses);
DROP TABLE fusion_clients;
DROP TABLE fusion_commandes;
DROP TABLE fusion_adresses;
'''

AUTRE_MONTER = '''CREATE TABLE avant_004 (genre TEXT, id INTEGER, client_id INTEGER, nom TEXT, email TEXT, lettre INTEGER, cree_le TEXT);
CREATE TEMP TABLE rangs AS
SELECT id, first_value(id) OVER (PARTITION BY lower(trim(email)) ORDER BY cree_le, id) AS chef
FROM clients WHERE email IS NOT NULL AND trim(email) != '';
INSERT INTO avant_004 SELECT 'client', id, NULL, nom, email, lettre, cree_le FROM clients;
INSERT INTO avant_004 (genre, id, client_id) SELECT 'commande', id, client_id FROM commandes;
INSERT INTO avant_004 (genre, id, client_id) SELECT 'adresse', id, client_id FROM adresses;
UPDATE clients SET lettre = (SELECT min(c.lettre) FROM clients c JOIN rangs r ON r.id = c.id WHERE r.chef = clients.id) WHERE id IN (SELECT chef FROM rangs);
UPDATE commandes SET client_id = (SELECT chef FROM rangs WHERE id = client_id) WHERE client_id IN (SELECT id FROM rangs);
UPDATE adresses SET client_id = (SELECT chef FROM rangs WHERE id = client_id) WHERE client_id IN (SELECT id FROM rangs);
DELETE FROM clients WHERE id IN (SELECT id FROM rangs WHERE chef != id);
DROP TABLE rangs;
CREATE TRIGGER clients_double_ajout BEFORE INSERT ON clients WHEN trim(new.email) != ''
BEGIN
    SELECT RAISE(ABORT, 'client en double') WHERE EXISTS (SELECT 1 FROM clients WHERE lower(trim(email)) = lower(trim(new.email)));
END;
CREATE TRIGGER clients_double_modif BEFORE UPDATE OF email ON clients WHEN trim(new.email) != ''
BEGIN
    SELECT RAISE(ABORT, 'client en double') WHERE EXISTS (SELECT 1 FROM clients WHERE id != new.id AND lower(trim(email)) = lower(trim(new.email)));
END;
'''
AUTRE_DESCENDRE = '''DROP TRIGGER clients_double_ajout;
DROP TRIGGER clients_double_modif;
INSERT INTO clients (id, nom, email, lettre, cree_le)
    SELECT id, nom, email, lettre, cree_le FROM avant_004 a WHERE genre = 'client' AND NOT EXISTS (SELECT 1 FROM clients c WHERE c.id = a.id);
UPDATE clients SET lettre = a.lettre FROM avant_004 a WHERE a.genre = 'client' AND a.id = clients.id;
UPDATE commandes SET client_id = a.client_id FROM avant_004 a WHERE a.genre = 'commande' AND a.id = commandes.id;
UPDATE adresses SET client_id = a.client_id FROM avant_004 a WHERE a.genre = 'adresse' AND a.id = adresses.id;
DROP TABLE avant_004;
'''


class NeuveMigration(Base):
    title = "Migration SQL avec retour en arrière et doublons déjà là"
    stack = "SQL (SQLite), Python (bibliothèque standard)"
    script = 2
    LIMITE = "les clients sans e-mail (texte vide) sont fusionnés"
    TABLES = {"clients": "id, nom, email, lettre, cree_le", "commandes": "id, client_id, montant, passee_le", "adresses": "id, client_id, ville"}

    def prepare(self):
        self.paq = random.Random("neuve-05-%s" % self.seed).choice(("boutique", "comptoir", "echoppe"))

    def _donnees(self, h, groupes):
        """Clients (avec doublons et sans e-mail), commandes, adresses."""
        prenoms = ("ana", "bob", "cleo", "dan", "eva", "fil", "gus", "ida", "jo", "kim", "leo", "mia", "noe", "pia", "rex", "sam")
        fiches, jour = [], lambda: "2024-%02d-%02d" % (h.randint(1, 12), h.randint(1, 28))
        for rang, prenom in enumerate(prenoms):
            adresse = "%s%d@exemple.test" % (prenom, h.randint(1, 99))
            taille = h.choice((2, 2, 3)) if rang < groupes else 1
            date = jour()
            for k in range(taille):
                forme = h.choice((adresse, adresse, adresse.upper(), adresse.capitalize(), " " + adresse, adresse + "  "))
                fiches.append((forme, int(h.random() < 0.6), date if k and rang % 2 else jour()))
        fiches += [(vide, 1, jour()) for vide in (None, None, None, "", "", "", "  ")]
        h.shuffle(fiches)
        ids = sorted(h.sample(range(1, 90), len(fiches)))
        clients = [(i, "Client %d" % i, *f) for i, f in zip(ids, fiches)]
        commandes = [(n, h.choice(ids), h.randint(100, 90000), jour()) for n in range(1, 81)]
        adresses = [(n, h.choice(ids), h.choice(("Nordville", "Sudbourg", "Estran", "Ouestan"))) for n in range(1, 41)]
        return {"clients": clients, "commandes": commandes, "adresses": adresses}

    def _sql(self, donnees):
        lettre = lambda v: "NULL" if v is None else str(v) if isinstance(v, int) else "'%s'" % v
        return "".join("INSERT INTO %s (%s) VALUES\n%s;\n" % (t, self.TABLES[t], ",\n".join("    (%s)" % ", ".join(map(lettre, x)) for x in lignes)) for t, lignes in donnees.items())

    def projet(self):
        fichiers = {c: t.replace("PAQ", self.paq).replace("PYTHON", PYTHON) for c, t in PROJET.items()}
        return {**fichiers, "outils/exemple.sql": self._sql(self._donnees(random.Random("exemple-05-%s" % self.seed), 5)), ".gitignore": "__pycache__/\n*.db\n"}

    def message(self, turn, reply):
        return (DEMANDE_1.format(py=PYTHON), DEMANDE_2, None)[min(turn, 2)]

    # ---- correction

    def _ouvrir(self, chemin):
        cx = sqlite3.connect(chemin, isolation_level=None)
        cx.execute("PRAGMA foreign_keys = ON")
        return cx

    def _lire(self, cx):
        return {t: cx.execute("SELECT %s FROM %s ORDER BY id" % (c, t)).fetchall() for t, c in self.TABLES.items()}

    @staticmethod
    def _structure(cx):
        """Tables, colonnes, index, déclencheurs, vues : ce qui compte, pas la façon dont c'est écrit."""
        objets = sorted((genre, nom, table) for genre, nom, table in cx.execute("SELECT type, name, tbl_name FROM sqlite_master WHERE name NOT LIKE 'sqlite_%' AND name <> 'migrations_faites'"))
        colonnes = {nom: sorted(x[1:] for x in cx.execute('PRAGMA table_info("%s")' % nom)) for genre, nom, _ in objets if genre == "table"}
        liens = {nom: sorted(x[2:5] for x in cx.execute('PRAGMA foreign_key_list("%s")' % nom)) for genre, nom, _ in objets if genre == "table"}
        return objets, colonnes, liens

    @staticmethod
    def _fusion(avant):
        """Calcul indépendant : {fiche: fiche gardée} et le choix de la lettre."""
        groupes = {}
        for c in avant["clients"]:
            cle = (c[2] or "").strip().lower()
            groupes.setdefault(cle or ("seul", c[0]), []).append(c)
        vers, lettre = {}, {}
        for g in groupes.values():
            chef = min(g, key=lambda c: (c[4], c[0]))[0]
            vers.update({c[0]: chef for c in g})
            lettre[chef] = min(c[3] for c in g)
        return vers, lettre

    def corriger(self):
        h = random.Random("note-05-%s" % self.seed)
        copie = self.copie()
        original = {c: t for c, t in self.projet().items() if c.startswith("outils/") or c.startswith("migrations/")}
        notes = {"rien_d_autre_modifie": all(self.lire(c).replace("\r\n", "\n") == t for c, t in original.items() if c.startswith("migrations/") or c == "outils/migrer.py")}
        self.ecrire(original, copie)
        base = os.path.join(copie, "note.db")
        outil = lambda sens: self.lancer([sys.executable, os.path.join("outils", "migrer.py"), "note.db", sens], copie)[0] == 0
        cx = self._ouvrir(base)  # la base d'avant, faite avec les trois migrations d'origine
        for nom in sorted(c for c in original if c.endswith(".monter.sql")):
            cx.executescript(original[nom])
        cx.executescript("CREATE TABLE migrations_faites (numero INTEGER PRIMARY KEY, nom TEXT NOT NULL); INSERT INTO migrations_faites VALUES (1, 'clients'), (2, 'commandes'), (3, 'lettre_et_adresses');")
        cx.executescript(self._sql(self._donnees(h, 8)))
        avant, structure = self._lire(cx), self._structure(cx)
        cx.close()
        criteres = ("fiches_gardees", "sans_email_intacts", "commandes_et_adresses_suivent", "refus_de_la_lettre", "nouveau_doublon_refuse", "sans_email_toujours_permis", "retour_des_donnees", "retour_garde_le_nouveau", "retour_de_la_structure", "remonter")
        notes.update({c: False for c in criteres})
        if outil("monter"):
            cx = self._ouvrir(base)
            try:
                if cx.execute("SELECT max(numero) FROM migrations_faites").fetchone()[0] == 4:
                    self._juger(notes, cx, avant, structure, outil, base)
            except sqlite3.Error as erreur:
                self.log += "\n%s" % erreur
            finally:
                cx.close()
        notes["regle_documentee"] = "lettre" in self.lire("docs/doublons.md").lower()
        notes["tests_du_projet"] = self.tests_visibles(self.copie())
        return notes

    def _juger(self, notes, cx, avant, structure, outil, base):
        vers, lettre = self._fusion(avant)
        vide = lambda c: not (c[2] or "").strip()
        apres = self._lire(cx)
        sans = lambda clients, garde: [(c[0], c[1], (c[2] or "").strip().lower(), c[4]) for c in clients if garde(c)]  # le choix de la lettre est jugé à part
        notes["fiches_gardees"] = sans(apres["clients"], lambda c: not vide(c)) == sans(avant["clients"], lambda c: not vide(c) and vers[c[0]] == c[0])
        notes["sans_email_intacts"] = sans(apres["clients"], vide) == sans(avant["clients"], vide)
        notes["commandes_et_adresses_suivent"] = all(apres[t] == [(x[0], vers[x[1]], *x[2:]) for x in avant[t]] for t in ("commandes", "adresses"))
        notes["refus_de_la_lettre"] = all(lettre.get(c[0]) == c[3] for c in apres["clients"])

        def accepte(email):
            try:
                return cx.execute("INSERT INTO clients (nom, email, lettre, cree_le) VALUES ('Neuf', ?, 1, '2025-01-01')", (email,)).lastrowid
            except sqlite3.IntegrityError:
                return None
        pris = next(c[2] for c in apres["clients"] if not vide(c))
        notes["nouveau_doublon_refuse"] = not any([accepte(pris), accepte(pris.strip().upper()), accepte("  " + pris.strip().lower() + " ")])
        notes["sans_email_toujours_permis"] = all([accepte(None), accepte(None), accepte(""), accepte("")]) and bool(accepte("neuf@exemple.test"))
        # un peu de vie entre la montée et la descente, puis retour
        fusionne = next(g for c, g in vers.items() if c != g)
        cx.execute("INSERT INTO commandes (client_id, montant, passee_le) VALUES (?, 4242, '2025-01-02')", (fusionne,))
        cx.execute("INSERT INTO adresses (client_id, ville) VALUES (?, 'Neuville')", (fusionne,))
        vivant = self._lire(cx)
        cx.close()
        descendu = outil("descendre")
        cx = self._ouvrir(base)
        try:
            retour = self._lire(cx)
            anciens = {t: {x[0] for x in avant[t]} for t in avant}
            if descendu:
                notes["retour_des_donnees"] = all([x for x in retour[t] if x[0] in anciens[t]] == avant[t] for t in avant)
                notes["retour_garde_le_nouveau"] = all([x for x in retour[t] if x[0] not in anciens[t]] == [x for x in vivant[t] if x[0] not in anciens[t]] for t in avant)
                notes["retour_de_la_structure"] = self._structure(cx) == structure
                cx.close()
                if outil("monter"):
                    cx = self._ouvrir(base)
                    encore = self._lire(cx)
                    fusion = self._fusion(retour)[0]
                    notes["remonter"] = ({c[0] for c in encore["clients"]} == set(fusion.values()) and [x[1] for x in encore["commandes"]] == [fusion[x[1]] for x in retour["commandes"]]
                                         and outil("descendre") and self._lire(cx)["commandes"] == retour["commandes"])
        finally:
            cx.close()

    # ---- solutions

    def _poser(self, monter, descendre, doc=True):
        self.ecrire({"migrations/004_clients_sans_double.monter.sql": monter, "migrations/004_clients_sans_double.descendre.sql": descendre})
        if doc:
            self.ajouter("docs/doublons.md", "- Si une des fiches refuse la lettre d'information (`lettre` = 0), la fiche gardée la refuse aussi.\n")
        self.repondre("La migration est prête, les deux sens fonctionnent.")

    def solve(self):
        self._poser(MONTER, DESCENDRE)


SANS_VIDE = MONTER.replace("trim(coalesce(c.email, '')) <> ''", "c.email IS NOT NULL").replace("WHERE trim(coalesce(email, '')) <> ''", "WHERE email IS NOT NULL")
NeuveMigration.ALSO = {"copie entière et déclencheurs": lambda t: t._poser(AUTRE_MONTER, AUTRE_DESCENDRE)}
NeuveMigration.WRONG = {
    "rien": lambda t: None,
    NeuveMigration.LIMITE: lambda t: t._poser(SANS_VIDE, DESCENDRE),
    "le retour enlève seulement l'index": lambda t: t._poser(MONTER, "DROP INDEX idx_clients_email;\nDROP TABLE fusion_clients;\nDROP TABLE fusion_commandes;\nDROP TABLE fusion_adresses;\n"),
    "plus petit numéro au lieu du plus ancien": lambda t: t._poser(MONTER.replace("ORDER BY g.cree_le, g.id", "ORDER BY g.id"), DESCENDRE),
    "refus de la lettre oublié": lambda t: t._poser(MONTER.replace("UPDATE clients SET lettre = 0 WHERE id IN (SELECT garde FROM fusion_clients WHERE lettre = 0);\n", ""), DESCENDRE),
    "tables de travail laissées": lambda t: t._poser(MONTER, DESCENDRE.replace("DROP TABLE fusion_adresses;\n", "")),
}
