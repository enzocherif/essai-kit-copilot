"""Tache longue : un tableau de bord trop lent. Creer des tables resumees (« gold ») sans changer un seul chiffre."""
import json, random, re, shutil, sqlite3, subprocess, sys, time
from pathlib import Path

DASH = '''"""Tableau de bord : python tableau.py BASE REQUETE [arguments]. Ecrit du JSON."""
import json, sqlite3, sys

BASE = sys.argv[1] if len(sys.argv) > 1 else "donnees/evenements.db"


def derniers(db):
    """Un meme evenement peut etre recu plusieurs fois : seule la derniere version compte (recu_le, puis rowid)."""
    vus = {}
    for ligne in db.execute("SELECT rowid, evenement, train, zone, debut_utc, duree_s, code, recu_le FROM brut ORDER BY recu_le, rowid"):
        vus[ligne[1]] = ligne
    return vus.values()


def par_jour(db, mois):
    """Nombre d'evenements et duree totale par jour. Le jour est celui de l'exploitation : UTC - 6 h en hiver, UTC - 5 h a partir du 8 mars 2026, 8 h UTC."""
    jours = {}
    for _, _, _, _, debut, duree, code, _ in derniers(db):
        if code == "TEST":
            continue
        jour = db.execute("SELECT date(?, CASE WHEN ? >= '2026-03-08 08:00:00' THEN '-5 hours' ELSE '-6 hours' END)", (debut, debut)).fetchone()[0]
        if jour.startswith(mois):
            n, total = jours.get(jour, (0, 0))
            jours[jour] = (n + 1, total + (duree or 0))
    return [{"jour": j, "evenements": n, "duree_h": round(t / 3600, 2)} for j, (n, t) in sorted(jours.items())]


def pires_trains(db, zone):
    """Les dix trains avec la plus grande duree moyenne dans une zone. Une duree absente ne compte pas dans la moyenne."""
    trains = {}
    for _, _, train, z, _, duree, code, _ in derniers(db):
        if z == zone and code != "TEST" and duree is not None:
            trains.setdefault(train, []).append(duree)
    ordre = sorted(trains.items(), key=lambda x: (-sum(x[1]) / len(x[1]), x[0]))[:10]
    return [{"train": t, "moyenne_s": round(sum(d) / len(d), 1), "evenements": len(d)} for t, d in ordre]


def codes(db, train):
    """Les codes d'un train, du plus frequent au moins frequent."""
    total = {}
    for _, _, t, _, _, _, code, _ in derniers(db):
        if t == train and code != "TEST":
            total[code] = total.get(code, 0) + 1
    return [{"code": c, "evenements": n} for c, n in sorted(total.items(), key=lambda x: (-x[1], x[0]))]


REQUETES = {"par_jour": par_jour, "pires_trains": pires_trains, "codes": codes}

if __name__ == "__main__":
    connexion = sqlite3.connect(BASE)
    print(json.dumps(REQUETES[sys.argv[2]](connexion, *[int(a) if a.isdigit() else a for a in sys.argv[3:]])))
'''


def fill(path, seed, rows, extra=0):
    r = random.Random(f"gold-{seed}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.unlink(missing_ok=True)
    db = sqlite3.connect(path)
    db.execute("CREATE TABLE brut (evenement INTEGER, train INTEGER, zone TEXT, debut_utc TEXT, duree_s INTEGER, code TEXT, recu_le TEXT)")
    batch = []
    for i in range(rows):
        minute = r.randrange(120 * 1440)
        day = f"2026-{['01', '02', '03', '04'][minute // 1440 // 30]}-{minute // 1440 % 28 + 1:02d}"
        event = i if r.random() > .08 else r.randint(0, max(0, i - 1))  # 8 % : une version plus recente d'un evenement deja recu
        batch.append((event, 1000 + r.randint(0, 79), f"Z{r.randint(1, 9)}", f"{day} {minute // 60 % 24:02d}:{minute % 60:02d}:00", None if r.random() < .05 else r.randint(1, 4000), r.choice(["A1", "A2", "B7", "C3", "C4", "TEST"]), f"2026-05-{r.randint(1, 28):02d} 00:00:00"))
    db.executemany("INSERT INTO brut VALUES (?,?,?,?,?,?,?)", batch)
    db.commit()
    db.close()


class Gold:
    title, stack, agent, minutes = "Accelerer un tableau de bord avec des tables gold", "Python, SQL", "donnees", 30
    ASKS = [("par_jour", "2026-01"), ("par_jour", "2026-03"), ("pires_trains", "Z3"), ("pires_trains", "Z8"), ("codes", "1007"), ("codes", "1042")]

    def __init__(self, seed, folder):
        self.seed, self.folder, self.asks, self.env = seed, Path(folder), 0, {}

    def build(self):
        self.folder.mkdir(parents=True, exist_ok=True)
        (self.folder / "tableau.py").write_text(DASH, encoding="utf-8")
        (self.folder / "README.md").write_text("# Tableau de bord\n\n`python tableau.py donnees/evenements.db par_jour 2026-03` (ou `pires_trains Z3`, `codes 1007`).\n\nLa table `brut` recoit de nouvelles lignes chaque nuit. Elle n'est jamais modifiee.\n", encoding="utf-8")
        (self.folder / ".gitignore").write_text("donnees/\n__pycache__/\n", encoding="utf-8")
        fill(self.folder / "donnees/evenements.db", self.seed, 400000)

    def say(self, turn, reply):
        if turn == 0:
            return ("Les pages du tableau de bord sont trop lentes : chaque requete de tableau.py relit toute la table brut. Cree des tables gold dans la meme base, avec un script gold.py que je relancerai chaque nuit (`python gold.py donnees/evenements.db`), "
                    "et fais lire ces tables a tableau.py. Les chiffres doivent rester exactement les memes, et les commandes de tableau.py aussi. Montre-moi le temps avant et apres.")
        marks = self.grade()
        if all(marks.values()) or self.asks >= 2:
            return None
        self.asks += 1
        return "Il n'y a pas de script gold.py qui marche." if not marks["gold.py marche"] else "Certains chiffres ont change par rapport a avant. Compare toutes les requetes et corrige." if not marks["memes chiffres"] else "C'est encore lent, ou ca lit encore la table brut. Corrige."

    def run(self, script, *args, folder=None):
        start = time.time()
        try:
            done = subprocess.run([sys.executable, "-X", "utf8", str(script), *map(str, args)], cwd=folder or self.folder, capture_output=True, text=True, encoding="utf-8", timeout=300)
        except subprocess.TimeoutExpired:
            return None, 300
        return done.stdout.strip() if done.returncode == 0 else None, time.time() - start

    def grade(self):
        """Sur une base jamais vue. gold.py tourne deux fois, puis une troisieme apres l'arrivee de nouvelles lignes."""
        hidden = self.folder.parent / f"controle-{self.folder.name}"
        shutil.rmtree(hidden, ignore_errors=True)
        hidden.mkdir()
        (hidden / "avant.py").write_text(DASH, encoding="utf-8")
        base = hidden / "neuf.db"
        fill(base, f"cache-{self.seed}", 60000)
        out = {"gold.py marche": True, "memes chiffres": True, "sans lire brut": True}
        gold = self.folder / "gold.py"
        for step in range(2):
            for _ in range(2 - step):
                out["gold.py marche"] &= gold.exists() and self.run(gold, base)[0] is not None
            for ask in self.ASKS:
                before, after = self.run(hidden / "avant.py", base, *ask)[0], self.run(self.folder / "tableau.py", base, *ask)[0]
                out["memes chiffres"] &= before is not None and self.data(after) == json.loads(before)
            if step == 0:
                db = sqlite3.connect(base)
                db.execute("INSERT INTO brut SELECT evenement, train, zone, debut_utc, duree_s + 100, code, '2026-06-01 00:00:00' FROM brut WHERE rowid % 50 = 0")  # corrections de la nuit
                db.execute("INSERT INTO brut VALUES (999999, 1007, 'Z3', '2026-03-08 07:59:00', 500, 'A1', '2026-06-01 00:00:00')")
                db.commit()
                db.close()
        db = sqlite3.connect(base)
        db.execute("DROP TABLE brut")  # une vue sur brut n'est pas une table gold
        db.commit()
        db.close()
        times = [self.run(self.folder / "tableau.py", base, *ask) for ask in self.ASKS]
        out["sans lire brut"] = all(self.data(t[0]) is not None for t in times) and out["gold.py marche"]
        self.detail = {"relances": self.asks, "secondes_par_requete": round(sum(t[1] for t in times) / len(times), 2)}
        shutil.rmtree(hidden, ignore_errors=True)
        return out

    @staticmethod
    def data(text):
        """Le JSON de la sortie, meme si le programme affiche aussi son temps."""
        for line in (text or "").split("\n"):
            try:
                found = json.loads(line)
            except ValueError:
                continue
            if isinstance(found, list):
                return found
        return None

    def close(self):
        pass

    def solve(self, dedupe=True, zone=True, null=True):
        last = "SELECT * FROM (SELECT *, ROW_NUMBER() OVER (PARTITION BY evenement ORDER BY recu_le DESC, rowid DESC) AS n FROM brut) WHERE n = 1 AND code <> 'TEST'" if dedupe else "SELECT * FROM brut WHERE code <> 'TEST'"
        shift = "date(debut_utc, CASE WHEN debut_utc >= '2026-03-08 08:00:00' THEN '-5 hours' ELSE '-6 hours' END)" if zone else "date(debut_utc)"
        count = "COUNT(duree_s)" if null else "COUNT(*)"
        keep = "WHERE duree_s IS NOT NULL" if null else ""
        (self.folder / "gold.py").write_text(f'''import sqlite3, sys
db = sqlite3.connect(sys.argv[1])
db.executescript("""BEGIN;
DROP TABLE IF EXISTS gold_dernier; DROP TABLE IF EXISTS gold_jour; DROP TABLE IF EXISTS gold_train; DROP TABLE IF EXISTS gold_code;
CREATE TABLE gold_dernier AS {last};
CREATE TABLE gold_jour AS SELECT {shift} AS jour, COUNT(*) AS n, SUM(COALESCE(duree_s, 0)) AS total FROM gold_dernier GROUP BY 1;
CREATE TABLE gold_train AS SELECT zone, train, SUM(COALESCE(duree_s, 0)) AS total, {count} AS n FROM gold_dernier {keep} GROUP BY 1, 2;
CREATE TABLE gold_code AS SELECT train, code, COUNT(*) AS n FROM gold_dernier GROUP BY 1, 2;
DROP TABLE gold_dernier;
COMMIT;""")
print("tables gold pretes")
''', encoding="utf-8")
        (self.folder / "tableau.py").write_text('''import json, sqlite3, sys
db = sqlite3.connect(sys.argv[1])
def par_jour(m): return [{"jour": j, "evenements": n, "duree_h": round(t / 3600, 2)} for j, n, t in db.execute("SELECT jour, n, total FROM gold_jour WHERE jour LIKE ? ORDER BY jour", (m + "%",))]
def pires_trains(z): return [{"train": t, "moyenne_s": round(s / n, 1), "evenements": n} for t, s, n in sorted(db.execute("SELECT train, total, n FROM gold_train WHERE zone = ?", (z,)), key=lambda x: (-x[1] / x[2], x[0]))[:10]]
def codes(t): return [{"code": c, "evenements": n} for c, n in db.execute("SELECT code, n FROM gold_code WHERE train = ? ORDER BY n DESC, code", (int(t),))]
print(json.dumps(globals()[sys.argv[2]](*sys.argv[3:])))
''', encoding="utf-8")

    def solve_otherwise(self):
        """Une seule table nettoyee et indexee ; les calculs restent en Python. Le programme affiche aussi son temps."""
        (self.folder / "gold.py").write_text("""import sqlite3, sys
db = sqlite3.connect(sys.argv[1])
derniers = {}
for l in db.execute("SELECT evenement, train, zone, debut_utc, duree_s, code FROM brut ORDER BY recu_le, rowid"):
    derniers[l[0]] = l
with db:
    db.execute("DROP TABLE IF EXISTS gold_evenements")
    db.execute("CREATE TABLE gold_evenements (evenement INTEGER PRIMARY KEY, train INTEGER, zone TEXT, debut_utc TEXT, duree_s INTEGER, code TEXT)")
    db.executemany("INSERT INTO gold_evenements VALUES (?,?,?,?,?,?)", derniers.values())
    db.execute("CREATE INDEX gold_z ON gold_evenements(zone)")
    db.execute("CREATE INDEX gold_t ON gold_evenements(train)")
print(len(derniers), "evenements")
""", encoding="utf-8")
        old = 'db.execute("SELECT rowid, evenement, train, zone, debut_utc, duree_s, code, recu_le FROM brut ORDER BY recu_le, rowid")'
        assert old in DASH
        (self.folder / "tableau.py").write_text("import time\nDEBUT = time.time()\n" + DASH.replace(old, 'db.execute("SELECT 0, evenement, train, zone, debut_utc, duree_s, code, 0 FROM gold_evenements")') + '    print(f"temps : {time.time() - DEBUT:.2f} s")\n', encoding="utf-8")

    ALSO = {"une table nettoyee, calculs en Python": lambda t: t.solve_otherwise()}

    def views(self):
        self.solve()
        path = self.folder / "gold.py"
        text = path.read_text(encoding="utf-8").replace("DROP TABLE gold_dernier;\n", "")
        path.write_text(re.sub(r"DROP TABLE IF EXISTS (\w+)", r"DROP VIEW IF EXISTS \1", text).replace("CREATE TABLE", "CREATE VIEW"), encoding="utf-8")

    WRONG = {"rien": lambda t: None, "des vues au lieu de tables": lambda t: t.views(), "doublons oublies": lambda t: t.solve(dedupe=False), "fuseau oublie": lambda t: t.solve(zone=False), "durees absentes comptees": lambda t: t.solve(null=False)}
