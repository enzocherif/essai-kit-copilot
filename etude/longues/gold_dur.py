"""Le tableau de bord, plus proche d'un vrai travail : six requetes au lieu de trois, puis deux regles metier qui arrivent apres coup."""
import json, random, shutil, sqlite3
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
            return super().say(0, reply)
        marks = self.grade(False) if not self.second else self.grade()
        if not all(marks.values()) and self.asks < 2:
            self.asks += 1
            return ("Il n'y a pas de script gold.py qui marche." if not marks["gold.py marche"] else f"Certains chiffres ont change, par exemple « {self.wrong} ». Compare toutes les requetes et corrige." if not marks["memes chiffres"] else "C'est encore lent, ou ca lit encore la table brut. Corrige.")
        if not self.second:
            self.arrive()
            return ("Deux regles de plus. 1) Certains trains ont ete renumerotes : la table alias, que je viens d'ajouter dans la base, donne pour chaque ancien numero (train) le vrai numero (vrai). Partout, un evenement d'un ancien numero compte pour le vrai, et une requete sur un numero porte sur les vrais numeros. La table alias peut changer d'une nuit a l'autre. "
                    "2) Ajoute une requete `zones MOIS`, par exemple `zones 2026-03` : par zone, dans l'ordre, evenements, duree_h (deux decimales) et part, le pourcentage du total des heures, une decimale. Memes regles que par_jour pour le mois et les durees. Relance gold.py, et verifie que le reste n'a pas bouge.")
        return None

    def grade(self, second=True):
        hidden = self.folder.parent / f"controle-{self.folder.name}"
        shutil.rmtree(hidden, ignore_errors=True)
        hidden.mkdir()
        (hidden / "avant.py").write_text(SECOND if second else FIRST, encoding="utf-8")
        base = hidden / "neuf.db"
        fill(base, f"cache-{self.seed}", 60000)
        db = sqlite3.connect(base)
        pairs = aliases(db, f"cache-{self.seed}") if second else []
        db.close()
        asks = [*self.ASKS, *([("zones", "2026-03"), ("zones", "2026-01"), ("codes", str(pairs[0][0])), ("codes", str(pairs[0][1])), ("serie", str(pairs[7][1]))] if second else [])]
        out, self.wrong, gold = {"gold.py marche": True, "memes chiffres": True, "sans lire brut": True}, "", self.folder / "gold.py"
        for step in range(2):
            for _ in range(2 - step):
                out["gold.py marche"] &= gold.exists() and self.run(gold, base)[0] is not None
            for ask in asks:
                before, after = self.run(hidden / "avant.py", base, *ask)[0], self.run(self.folder / "tableau.py", base, *ask)[0]
                good = before is not None and self.data(after) == json.loads(before)
                self.wrong = self.wrong or ("" if good else " ".join(ask))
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
        self.detail = {"relances": self.asks, "secondes_par_requete": round(sum(t[1] for t in times) / len(times), 2), "premier_ecart": self.wrong}
        shutil.rmtree(hidden, ignore_errors=True)
        return out

    def finish(self):
        self.arrive()

    def solve(self, alias=True, first=True, late=True, zone_rule=True):
        """Une table nettoyee, avec le jour, le vrai train et la premiere duree ; les calculs restent en Python."""
        last = self.second
        (self.folder / "gold.py").write_text(f'''import sqlite3, sys
db = sqlite3.connect(sys.argv[1])
vrais = dict(db.execute("SELECT train, vrai FROM alias")) if {last and alias} else {{}}
premiere, derniers = {{}}, {{}}
for l in db.execute("SELECT evenement, train, zone, debut_utc, duree_s, code FROM brut ORDER BY recu_le, rowid"):
    premiere.setdefault(l[0], l[4])
    derniers[l[0]] = l
with db:
    db.execute("DROP TABLE IF EXISTS gold_evenements")
    db.execute("CREATE TABLE gold_evenements (evenement INTEGER PRIMARY KEY, train INTEGER, zone TEXT, jour TEXT, duree_s INTEGER, code TEXT, premiere INTEGER)")
    db.executemany("INSERT INTO gold_evenements VALUES (?,?,?,date(?, CASE WHEN ? >= '2026-03-08 08:00:00' THEN '-5 hours' ELSE '-6 hours' END),?,?,?)", [(e, vrais.get(t, t), z, d, d, s, c, premiere[e] if {first} else s) for e, t, z, d, s, c in derniers.values()])
    db.execute("CREATE INDEX gold_i ON gold_evenements(train)")
''', encoding="utf-8")
        text = SECOND if last else FIRST
        start, end = text.index("def derniers(db):"), text.index("def par_jour(")
        text = text[:start] + 'def derniers(db):\n    return db.execute("SELECT 0, evenement, train, zone, jour, duree_s, code, 0 FROM gold_evenements ORDER BY evenement").fetchall()\n\n\n' + text[end:]
        import re
        text = re.sub(r"db\.execute\(\"SELECT date\(\?, CASE.*?\(debut, debut\)\)\.fetchone\(\)\[0\]", "debut", text)
        text = text.replace('"SELECT evenement, duree_s FROM brut ORDER BY recu_le, rowid"', '"SELECT evenement, premiere FROM gold_evenements"')
        (self.folder / "tableau.py").write_text(text, encoding="utf-8")

    def solve_sql(self):
        """Tout en SQL, avec une table nettoyee, et les reprises calculees la nuit."""
        self.solve()
        path = self.folder / "gold.py"
        path.write_text('''import sqlite3, sys
db = sqlite3.connect(sys.argv[1])
db.executescript("""BEGIN;
DROP TABLE IF EXISTS gold_evenements;
CREATE TABLE gold_evenements AS
WITH v AS (SELECT evenement, train, zone, debut_utc, duree_s, code, ROW_NUMBER() OVER (PARTITION BY evenement ORDER BY recu_le DESC, rowid DESC) AS n, FIRST_VALUE(duree_s) OVER (PARTITION BY evenement ORDER BY recu_le, rowid) AS premiere FROM brut)
SELECT evenement, COALESCE((SELECT vrai FROM alias WHERE alias.train = v.train), v.train) AS train, zone, date(debut_utc, CASE WHEN debut_utc >= '2026-03-08 08:00:00' THEN '-5 hours' ELSE '-6 hours' END) AS jour, duree_s, code, premiere FROM v WHERE n = 1;
COMMIT;""")
''', encoding="utf-8")

    def resolve(self, text):
        self.solve()

    def only_first(self):
        """La seconde demande est ignoree."""
        self.second = False
        self.solve()
        self.second = True

    ALSO = {"nettoyage en SQL": lambda t: t.solve_sql()}
    WRONG = {"rien": lambda t: None, "seconde demande oubliee": lambda t: t.only_first(), "alias oublie": lambda t: t.solve(alias=False), "premiere version oubliee": lambda t: t.solve(first=False)}
