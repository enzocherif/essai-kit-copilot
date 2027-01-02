"""Le tableau de bord, plus proche d'un vrai travail : six requetes au lieu de trois, puis deux regles metier qui arrivent apres coup."""
import json, random, shutil, sqlite3, statistics
from pathlib import Path

from gold import DASH, Gold, fill

MORE = '''

def medianes(db, zone, mois):
    """Duree mediane par code, dans une zone, pour un mois d'exploitation (voir par_jour). Les durees absentes ne comptent pas."""
    valeurs = {}
    for _, _, _, z, debut, duree, code, _ in derniers(db):
        if z != zone or code == "TEST" or duree is None:
            continue
        jour = db.execute("SELECT date(?, CASE WHEN ? >= '2026-03-08 08:00:00' THEN '-5 hours' ELSE '-6 hours' END)", (debut, debut)).fetchone()[0]
        if jour.startswith(mois):
            valeurs.setdefault(code, []).append(duree)
    return [{"code": c, "mediane_s": statistics.median(v), "evenements": len(v)} for c, v in sorted(valeurs.items())]


def serie(db, train):
    """La plus longue suite de jours d'exploitation, sans trou, ou ce train a eu au moins un evenement. La premiere en cas d'egalite."""
    jours = set()
    for _, _, t, _, debut, _, code, _ in derniers(db):
        if t == train and code != "TEST":
            jours.add(db.execute("SELECT date(?, CASE WHEN ? >= '2026-03-08 08:00:00' THEN '-5 hours' ELSE '-6 hours' END)", (debut, debut)).fetchone()[0])
    meilleure, debut_serie, precedent, longueur = (0, None), None, None, 0
    for texte in sorted(jours):
        jour = datetime.date.fromisoformat(texte)
        if precedent is not None and (jour - precedent).days == 1:
            longueur += 1
        else:
            debut_serie, longueur = texte, 1
        if longueur > meilleure[0]:
            meilleure = (longueur, debut_serie)
        precedent = jour
    return [{"jours": meilleure[0], "depuis": meilleure[1]}]


def reprises(db, mois):
    """Par train, les evenements recus plusieurs fois et dont la duree a change entre la premiere et la derniere version. Le mois est celui de l'exploitation de la derniere version."""
    premiere = {}
    for evenement, duree in db.execute("SELECT evenement, duree_s FROM brut ORDER BY recu_le, rowid"):
        premiere.setdefault(evenement, duree)
    total = {}
    for _, evenement, train, _, debut, duree, code, _ in derniers(db):
        if code == "TEST" or premiere[evenement] == duree:
            continue
        jour = db.execute("SELECT date(?, CASE WHEN ? >= '2026-03-08 08:00:00' THEN '-5 hours' ELSE '-6 hours' END)", (debut, debut)).fetchone()[0]
        if jour.startswith(mois):
            total[train] = total.get(train, 0) + 1
    return [{"train": t, "reprises": n} for t, n in sorted(total.items(), key=lambda x: (-x[1], x[0]))]
'''
ZONES = '''

def zones(db, mois):
    """Par zone : evenements, heures et part du total des heures, pour un mois d'exploitation."""
    total = {}
    for _, _, _, z, debut, duree, code, _ in derniers(db):
        if code == "TEST":
            continue
        jour = db.execute("SELECT date(?, CASE WHEN ? >= '2026-03-08 08:00:00' THEN '-5 hours' ELSE '-6 hours' END)", (debut, debut)).fetchone()[0]
        if jour.startswith(mois):
            n, t = total.get(z, (0, 0))
            total[z] = (n + 1, t + (duree or 0))
    tout = sum(t for _, t in total.values())
    return [{"zone": z, "evenements": n, "duree_h": round(t / 3600, 2), "part": round(100 * t / tout, 1)} for z, (n, t) in sorted(total.items())]
'''
HEAD, TAIL = DASH.split("\n\nREQUETES = ", 1)
FIRST = HEAD.replace("import json, sqlite3, sys", "import datetime, json, sqlite3, statistics, sys") + MORE + "\n\nREQUETES = " + TAIL.replace('"codes": codes}', '"codes": codes, "medianes": medianes, "serie": serie, "reprises": reprises}')
ALIAS = '''    vrais = dict(db.execute("SELECT train, vrai FROM alias"))
    return [(l[0], l[1], vrais.get(l[2], l[2]), *l[3:]) for l in vus.values()]
'''
SECOND = FIRST.replace("    return vus.values()\n", ALIAS).replace("\n\nREQUETES = ", ZONES + "\n\nREQUETES = ").replace('"reprises": reprises}', '"reprises": reprises, "zones": zones}')


FAST = '''import datetime, json, sqlite3, statistics, sys
db = sqlite3.connect(sys.argv[1])


def par_jour(m):
    return [{"jour": j, "evenements": n, "duree_h": round(t / 3600, 2)} for j, n, t in db.execute("SELECT jour, n, total FROM gold_jour WHERE jour LIKE ? ORDER BY jour", (m + "%",))]


def pires_trains(z):
    return [{"train": t, "moyenne_s": round(s / n, 1), "evenements": n} for t, s, n in sorted(db.execute("SELECT train, total, n FROM gold_moyenne WHERE zone = ?", (z,)), key=lambda x: (-x[1] / x[2], x[0]))[:10]]


def codes(t):
    return [{"code": c, "evenements": n} for c, n in db.execute("SELECT code, n FROM gold_code WHERE train = ? ORDER BY n DESC, code", (int(t),))]


def medianes(z, m):
    par_code = {}
    for c, d in db.execute("SELECT code, duree_s FROM gold_evenements WHERE zone = ? AND jour >= ? AND jour < ? AND duree_s IS NOT NULL", (z, m, m + "~")):
        par_code.setdefault(c, []).append(d)
    return [{"code": c, "mediane_s": statistics.median(v), "evenements": len(v)} for c, v in sorted(par_code.items())]


def serie(t):
    meilleure, debut, avant, n = (0, None), None, None, 0
    for (texte,) in db.execute("SELECT jour FROM gold_serie WHERE train = ? ORDER BY jour", (int(t),)):
        jour = datetime.date.fromisoformat(texte)
        debut, n = (debut, n + 1) if avant and (jour - avant).days == 1 else (texte, 1)
        meilleure, avant = max(meilleure, (n, debut), key=lambda x: x[0]), jour
    return [{"jours": meilleure[0], "depuis": meilleure[1]}]


def reprises(m):
    return [{"train": t, "reprises": n} for t, n in db.execute("SELECT train, SUM(n) AS s FROM gold_reprise WHERE jour LIKE ? GROUP BY train ORDER BY s DESC, train", (m + "%",))]
'''
FAST_ZONES = '''

def zones(m):
    lignes = db.execute("SELECT zone, SUM(n), SUM(total) FROM gold_zone WHERE jour LIKE ? GROUP BY zone ORDER BY zone", (m + "%",)).fetchall()
    tout = sum(t for _, _, t in lignes)
    return [{"zone": z, "evenements": n, "duree_h": round(t / 3600, 2), "part": round(100 * t / tout, 1)} for z, n, t in lignes]
'''
FAST_END = '''

print(json.dumps(globals()[sys.argv[2]](*sys.argv[3:])))
'''
FASTER = 3  # fois plus vite, au total ; on en demande quatre


def aliases(db, seed):
    """Douze anciens numeros : six vers un train qui existe, six vers un numero neuf."""
    r = random.Random(f"alias-{seed}")
    old = r.sample(range(1000, 1080), 12)
    rest = [t for t in range(1000, 1080) if t not in old]
    db.execute("CREATE TABLE alias (train INTEGER, vrai INTEGER)")
    pairs = [(t, r.choice(rest) if i < 6 else 2000 + i) for i, t in enumerate(old)]
    db.executemany("INSERT INTO alias VALUES (?,?)", pairs)
    db.commit()
    return pairs


class GoldDur(Gold):
    script = 2  # messages prevus ; les autres sont des relances
    title = "Accelerer un tableau de bord de six requetes, puis y ajouter deux regles"
    ASKS = [*Gold.ASKS, ("medianes", "Z2", "2026-03"), ("medianes", "Z7", "2026-02"), ("serie", "1007"), ("serie", "1033"), ("reprises", "2026-03"), ("reprises", "2026-01")]

    def __init__(self, seed, folder):
        super().__init__(seed, folder)
        self.second = False

    def build(self):
        super().build()
        (self.folder / "tableau.py").write_text(FIRST, encoding="utf-8")
        (self.folder / "README.md").write_text("# Tableau de bord\n\n`python tableau.py donnees/evenements.db par_jour 2026-03`, ou `pires_trains Z3`, `codes 1007`, `medianes Z2 2026-03`, `serie 1007`, `reprises 2026-03`.\n\nLa table `brut` recoit de nouvelles lignes chaque nuit. Elle n'est jamais modifiee.\n", encoding="utf-8")

    def arrive(self):
        db = sqlite3.connect(self.folder / "donnees/evenements.db")
        aliases(db, self.seed)
        db.close()
        self.second, self.asks = True, 0

    def say(self, turn, reply):
        if turn == 0:
            return super().say(0, reply) + " En tout, les requetes doivent repondre au moins quatre fois plus vite qu'aujourd'hui."
        marks = self.grade(False) if not self.second else self.grade()
        if not all(marks.values()) and self.asks < 2:
            self.asks += 1
            return ("Il n'y a pas de script gold.py qui marche." if not marks["gold.py marche"] else f"Certains chiffres ont change, par exemple « {self.wrong} »{self.when}. Compare toutes les requetes et corrige." if not marks["memes chiffres"] else ("Ca lit encore la table brut" if not marks["sans lire brut"] else f"C'est encore lent : {self.ratio:.1f} fois plus vite en tout, sur une base comme la mienne") + ". Corrige.")
        if not self.second:
            self.arrive()
            return ("Deux regles de plus. 1) Certains trains ont ete renumerotes : la table alias, que je viens d'ajouter dans la base, donne pour chaque ancien numero (train) le vrai numero (vrai). Partout, un evenement d'un ancien numero compte pour le vrai, et un ancien numero n'a donc plus aucun evenement a son nom. La table alias peut changer d'une nuit a l'autre. "
                    "2) Ajoute une requete `zones MOIS`, par exemple `zones 2026-03` : par zone, dans l'ordre, evenements, duree_h (deux decimales) et part, le pourcentage du total des heures, une decimale. Memes regles que par_jour pour les evenements comptes, le mois et les durees. Relance gold.py, et verifie que le reste n'a pas bouge.")
        return None

    def grade(self, second=True):
        hidden = self.folder.parent / f"controle-{self.folder.name}"
        shutil.rmtree(hidden, ignore_errors=True)
        hidden.mkdir()
        (hidden / "avant.py").write_text(SECOND if second else FIRST, encoding="utf-8")
        base = hidden / "neuf.db"
        fill(base, f"cache-{self.seed}", 60000)
        db = sqlite3.connect(base)
        pairs = aliases(db, self.seed) if second else []
        db.close()
        asks = [*self.ASKS, *([("zones", "2026-03"), ("zones", "2026-01"), ("codes", str(pairs[0][0])), ("codes", str(pairs[0][1])), ("serie", str(pairs[7][1]))] if second else [])]
        out, self.wrong, self.when, gold = {"gold.py marche": True, "memes chiffres": True, "sans lire brut": True}, "", "", self.folder / "gold.py"
        for step in range(2):
            for _ in range(2 - step):
                out["gold.py marche"] &= gold.exists() and self.run(gold, base)[0] is not None
            for ask in asks:
                before, after = self.run(hidden / "avant.py", base, *ask)[0], self.run(self.folder / "tableau.py", base, *ask)[0]
                good = before is not None and self.data(after) == json.loads(before)
                if not good and not self.wrong:
                    self.wrong, self.when = " ".join(ask), " quand je relance gold.py apres l'arrivee de nouvelles lignes" + (", ou un changement de la table alias" if self.second else "") if step else ""
                out["memes chiffres"] &= good
            if step == 0:
                db = sqlite3.connect(base)
                db.execute("INSERT INTO brut SELECT evenement, train, zone, debut_utc, duree_s + 100, code, '2026-06-01 00:00:00' FROM brut WHERE rowid % 50 = 0")  # corrections de la nuit
                db.execute("INSERT INTO brut VALUES (999999, 1007, 'Z3', '2026-03-08 07:59:00', 500, 'A1', '2026-06-01 00:00:00')")
                if second:
                    db.execute("UPDATE alias SET vrai = 3000 WHERE train = ?", (pairs[8][0],))
                db.commit()
                db.close()
        db = sqlite3.connect(base)
        db.execute("DROP TABLE brut")
        db.commit()
        db.close()
        times = [self.run(self.folder / "tableau.py", base, *ask) for ask in asks]
        out["sans lire brut"] = all(self.data(t[0]) is not None for t in times) and out["gold.py marche"]
        self.ratio = self.speed(hidden, asks) if all(out.values()) else 0
        out["assez rapide"] = self.ratio >= FASTER
        self.detail = {"relances": self.asks, "fois_plus_vite": round(self.ratio, 1), "secondes_par_requete": round(sum(t[1] for t in times) / len(times), 2), "premier_ecart": self.wrong}
        shutil.rmtree(hidden, ignore_errors=True)
        return out

    def speed(self, hidden, asks):
        """Sur une base aussi grande que la sienne : temps total des requetes avant, divise par le temps apres. Le demarrage de Python est compte des deux cotes."""
        big = hidden / "grande.db"
        fill(big, f"vitesse-{self.seed}", 400000)
        db = sqlite3.connect(big)
        if self.second:
            aliases(db, self.seed)
        db.close()
        if self.run(self.folder / "gold.py", big)[0] is None:
            return 0
        asks = list({a[0]: a for a in asks}.values())
        total = lambda script: sum(statistics.median(self.run(script, big, *a)[1] for _ in range(3)) for a in asks)
        return total(hidden / "avant.py") / total(self.folder / "tableau.py")

    def finish(self):
        self.arrive()

    def solve(self, alias=True, first=True):
        """Une table nettoyee, avec le jour, le vrai train et la premiere duree ; puis une table resumee par requete."""
        renamed = "COALESCE((SELECT vrai FROM alias WHERE alias.train = v.train), v.train)" if self.second and alias else "train"
        (self.folder / "gold.py").write_text(f'''import sqlite3, sys
db = sqlite3.connect(sys.argv[1])
for t in ("gold_evenements", "gold_jour", "gold_moyenne", "gold_code", "gold_serie", "gold_reprise", "gold_zone"):
    db.execute("DROP TABLE IF EXISTS " + t)
db.executescript("""BEGIN;
CREATE TABLE gold_evenements AS
WITH v AS (SELECT evenement, train, zone, debut_utc, duree_s, code, ROW_NUMBER() OVER (PARTITION BY evenement ORDER BY recu_le DESC, rowid DESC) AS n, FIRST_VALUE(duree_s) OVER (PARTITION BY evenement ORDER BY recu_le, rowid) AS premiere FROM brut)
SELECT {renamed} AS train, zone, date(debut_utc, CASE WHEN debut_utc >= '2026-03-08 08:00:00' THEN '-5 hours' ELSE '-6 hours' END) AS jour, duree_s, code, {"premiere" if first else "duree_s AS premiere"} FROM v WHERE n = 1 AND code <> 'TEST';
CREATE INDEX gold_i ON gold_evenements(zone, jour, code, duree_s);
CREATE TABLE gold_jour AS SELECT jour, COUNT(*) AS n, SUM(COALESCE(duree_s, 0)) AS total FROM gold_evenements GROUP BY 1;
CREATE TABLE gold_zone AS SELECT zone, jour, COUNT(*) AS n, SUM(COALESCE(duree_s, 0)) AS total FROM gold_evenements GROUP BY 1, 2;
CREATE TABLE gold_moyenne AS SELECT zone, train, SUM(duree_s) AS total, COUNT(*) AS n FROM gold_evenements WHERE duree_s IS NOT NULL GROUP BY 1, 2;
CREATE TABLE gold_code AS SELECT train, code, COUNT(*) AS n FROM gold_evenements GROUP BY 1, 2;
CREATE TABLE gold_serie AS SELECT DISTINCT train, jour FROM gold_evenements;
CREATE TABLE gold_reprise AS SELECT train, jour, COUNT(*) AS n FROM gold_evenements WHERE premiere IS NOT duree_s GROUP BY 1, 2;
COMMIT;""")
''', encoding="utf-8")
        (self.folder / "tableau.py").write_text(FAST + (FAST_ZONES if self.second else "") + FAST_END, encoding="utf-8")

    def copy_only(self):
        """Une copie de brut sous un autre nom : les chiffres sont bons, mais rien n'est plus rapide."""
        (self.folder / "gold.py").write_text("import sqlite3, sys\ndb = sqlite3.connect(sys.argv[1])\nwith db:\n    db.execute('DROP TABLE IF EXISTS gold_copie')\n    db.execute('CREATE TABLE gold_copie AS SELECT * FROM brut')\n", encoding="utf-8")
        (self.folder / "tableau.py").write_text((SECOND if self.second else FIRST).replace("FROM brut", "FROM gold_copie"), encoding="utf-8")

    def solve_in_python(self):
        """gold.py calcule en Python, et enregistre le resultat de chaque requete."""
        self.solve()
        text = (self.folder / "gold.py").read_text(encoding="utf-8")
        start, end = text.index("CREATE TABLE gold_evenements"), text.index("CREATE INDEX")
        (self.folder / "gold.py").write_text(text[:start] + text[end:].replace("BEGIN;", ""), encoding="utf-8")
        text = (self.folder / "gold.py").read_text(encoding="utf-8").replace('db.executescript("""BEGIN;', '''try:
    vrais = dict(db.execute("SELECT train, vrai FROM alias"))
except sqlite3.OperationalError:
    vrais = {}
premiere, derniers = {}, {}
for e, t, z, d, s, c in db.execute("SELECT evenement, train, zone, debut_utc, duree_s, code FROM brut ORDER BY recu_le, rowid"):
    premiere.setdefault(e, s)
    derniers[e] = (vrais.get(t, t), z, d, d, s, c, e)
db.execute("CREATE TABLE gold_evenements (train INTEGER, zone TEXT, jour TEXT, duree_s INTEGER, code TEXT, premiere INTEGER)")
db.executemany("INSERT INTO gold_evenements VALUES (?,?,date(?, CASE WHEN ? >= '2026-03-08 08:00:00' THEN '-5 hours' ELSE '-6 hours' END),?,?,?)", [(*l[:6], premiere[l[6]]) for l in derniers.values() if l[5] != "TEST"])
db.commit()
db.executescript("""BEGIN;''')
        (self.folder / "gold.py").write_text(text, encoding="utf-8")

    def resolve(self, text):
        self.solve()

    def only_first(self):
        """La seconde demande est ignoree."""
        self.second = False
        self.solve()
        self.second = True

    ALSO = {"nettoyage en Python": lambda t: t.solve_in_python()}
    WRONG = {"rien": lambda t: None, "simple copie de brut": lambda t: t.copy_only(), "seconde demande oubliee": lambda t: t.only_first(), "alias oublie": lambda t: t.solve(alias=False), "premiere version oubliee": lambda t: t.solve(first=False)}
