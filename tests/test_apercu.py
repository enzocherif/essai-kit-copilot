"""apercu.py : trouver ce qui cloche, ne pas crier pour rien, et ne jamais montrer de valeur avec --sans-valeurs."""
import datetime, gzip, json, random, subprocess, sys, zipfile
from pathlib import Path
import pytest

TOOL = Path(__file__).resolve().parents[1] / "kit/.github/eco/apercu.py"


def look(path, *args):
    done = subprocess.run([sys.executable, "-I", str(TOOL), str(path), *args], capture_output=True, text=True, encoding="utf-8", timeout=120)
    assert "Traceback" not in done.stderr and done.returncode == 0, done.stderr + done.stdout
    return done.stdout


def sales(folder, spoil, name="ventes.csv", code="utf-8", mark=";"):
    rng, t, rows = random.Random(3), datetime.datetime(2026, 3, 1, 8), [["id", "date", "magasin", "quantite", "prix", "statut"]]
    for i in range(1, 2001):
        t += datetime.timedelta(minutes=rng.randint(1, 9))
        rows.append([str(i), f"{t:%Y-%m-%d %H:%M:%S}", rng.choice(["Orléans", "Lyon", "Nice"]), str(rng.randint(1, 20)), f"{rng.uniform(5, 90):.2f}".replace(".", ","), "OK" if i % 50 else "KO"])
    spoil(rows)
    (folder / name).write_text("\n".join(mark.join(r) for r in rows) + "\n", encoding=code)
    return folder / name


def put(line, col, value):
    return lambda rows: rows[line - 1].__setitem__(col, value)


@pytest.mark.parametrize("spoil, wanted", [
    (put(501, 3, "douze"), "quantite : 1 valeur de type « texte » dans une colonne de type « nombre » : ligne 501 « douze »"),
    (put(501, 4, "98000,00"), "prix : valeur tres loin de toutes les autres"),
    (put(501, 0, "7"), "id : presque un identifiant, mais 1 doublon : ligne 501 « 7 »"),
    (put(501, 1, "2026-02-01 08:00:00"), "date : le temps recule 1 fois, la premiere ligne 501"),
    (put(501, 1, "2026-02-31 08:00:00"), "de type « date impossible »"),
    (put(501, 2, ""), "magasin : 1 vide seulement, la premiere ligne 501"),
    (put(501, 2, "lyon"), "ecritures differentes de la meme valeur"),
    (lambda r: r.insert(500, r[499]), "1 ligne en double, la premiere ligne 501"),
    (lambda r: r.insert(500, list(r[0])), "la ligne des titres revient 1 fois, la premiere ligne 501"),
    (lambda r: r[500].append("trop"), "7 colonnes ligne 501"),
    (lambda r: r.append(["2001", "2026"]), "La derniere ligne est coupee"),
    (lambda r: [x.__setitem__(3, "0") for x in r[1:]], "quantite : toujours la meme valeur « 0 »"),
    (lambda r: [x.__setitem__(3, "9999") for x in r[100:120]], "20 fois « 9999 », qui veut souvent dire"),
    (lambda r: r.__delitem__(slice(300, 1200)), "date : trou de"),
])
def test_un_defaut_par_fichier(tmp_path, spoil, wanted):
    text = look(sales(tmp_path, spoil))
    assert wanted in text, text
    assert text.count("\n- ") <= 2, text  # le defaut, et au plus une consequence


@pytest.mark.parametrize("code, mark", [("utf-8", ";"), ("cp1252", "\t"), ("utf-16", ";"), ("utf-8-sig", "|")])
def test_fichier_sain_sans_remarque(tmp_path, code, mark):
    text = look(sales(tmp_path, lambda r: None, code=code, mark=mark))
    assert "2 000 lignes de donnees, 6 colonnes" in text and "Orléans" in text and "Rien d'anormal" in text, text


def test_sans_valeurs(tmp_path):
    path = sales(tmp_path, lambda r: (put(501, 3, "SECRET")(r), put(700, 2, "lyon")(r)))
    text = look(path, "--sans-valeurs", "--tout")
    assert "ligne 501" in text and not any(x in text for x in ("SECRET", "Lyon", "lyon", "2026-", "KO"))
    log = tmp_path / "a.log"
    log.write_text("".join(f"2026-01-01 10:00:{i % 60:02d} ERROR mot de passe SECRET{i}\n" for i in range(50)))
    assert "SECRET" not in look(log, "--sans-valeurs", "--tout") and "ERROR 50" in look(log, "--sans-valeurs")


def test_colonne_et_deuxieme_ligne_de_titres(tmp_path):
    units = lambda r: r.insert(1, ["-", "UTC", "ville", "pieces", "EUR", "code"])
    text = look(sales(tmp_path, units))
    assert "« pieces »" in text
    assert "centiles" in look(tmp_path / "ventes.csv", "--colonne", "prix")


def test_journal(tmp_path):
    lines = [f"2026-01-01 10:{i // 60:02d}:{i % 60:02d},123 INFO lecture du bloc {i} depuis 10.0.0.{i % 9}" for i in range(1500)]
    lines[700] = "2026-01-01 10:11:40,123 ERROR connexion perdue avec 10.0.0.4\nTraceback (most recent call last):\n  File \"a.py\", line 3\nValueError: 12"
    lines[900] = "2026-01-01 08:00:00,000 WARN horloge remise a zero"
    path = tmp_path / "journal.log.gz"
    path.write_bytes(gzip.compress("\n".join(lines).encode()))
    text = look(path)
    assert "1 498 x" in text and "<ip>" in text and "ERROR 1" in text and "(premiere : ligne 701" in text
    assert "3 de suite" in text and "le temps recule 1 fois, la premiere ligne 904" in text


@pytest.mark.parametrize("first, second, shown", [
    ("[Sun Dec 04 04:47:44 2005] [notice] a", "[Sun Dec 04 05:47:44 2005] [error] b", "Du 2005-12-04 04:47:44 au 2005-12-04 05:47:44"),
    ("Dec 31 23:59:00 pc sshd[1]: a", "Jan  1 00:10:00 pc sshd[2]: b", "Du 12-31 23:59:00 au 01-01 00:10:00 (11 min), annee absente"),
    ("17/06/09 20:10:40 INFO a", "17/06/09 20:11:40 INFO b", "Du 2017-06-09 20:10:40"), ("10.1.1.1 - - [04/Mar/2026:10:00:00 +0000] \"GET /a\" 200", "10.1.1.1 - - [04/Mar/2026:10:05:00 +0000] \"GET /b\" 500", "Du 2026-03-04 10:00:00 au 2026-03-04 10:05:00")])
def test_formats_d_heure(tmp_path, first, second, shown):
    path = tmp_path / "x.log"
    path.write_text("\n".join([first] * 10 + [second] * 10))
    assert shown in look(path)


def test_json_et_xml(tmp_path):
    items = [{"id": i, "nom": f"n{i}", "ou": {"ville": "Lyon"}, "prix": i * 1.5} for i in range(300)]
    del items[40]["nom"]
    items[50]["prix"] = "cher"
    for name, text in (("a.json", json.dumps({"total": 300, "ventes": items}, indent=1)), ("a.jsonl", "\n".join(map(json.dumps, items)))):
        (tmp_path / name).write_text(text)
        text = look(tmp_path / name)
        assert "ou.ville" in text and "nom : champ absent de 1 objets sur 300" in text and "« cher »" in text, text
    (tmp_path / "a.xml").write_text("<r xmlns='u'><info>x</info>" + "".join(f"<cas nom='t{i}'><duree>{i / 10}</duree></cas>" for i in range(100)) + "</r>")
    text = look(tmp_path / "a.xml")
    assert "r/cas | 100" in text and "@nom" in text and "duree | nombre" in text
    (tmp_path / "b.json").write_text('{"a": [1, 2')
    assert "JSON casse" in look(tmp_path / "b.json")


def test_excel(tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    book = openpyxl.Workbook()
    book.active.title = "Notes"
    sheet = book.create_sheet("Mesures")
    sheet.append(["Releve du mois"])
    sheet.append(["Jour", "Valeur", "Etat"])
    for i in range(400):
        sheet.append([datetime.date(2026, 1, 1) + datetime.timedelta(days=i), i % 7 + .5 if i != 99 else "panne", "bon"])
    book.save(tmp_path / "m.xlsx")
    text = look(tmp_path / "m.xlsx")
    assert "feuille « Mesures » (autres : Notes)" in text and "400 lignes de donnees, 3 colonnes" in text and "2026-01-01 … 2027-02-04" in text
    assert "ligne 102 « panne »" in text and "Au-dessus du tableau : Releve du mois" in text


def test_autres_fichiers(tmp_path):
    (tmp_path / "vide.csv").write_text("")
    assert "fichier vide" in look(tmp_path / "vide.csv")
    (tmp_path / "x.dat").write_bytes(bytes(range(256)) * 20)
    assert "fichier binaire" in look(tmp_path / "x.dat")
    with zipfile.ZipFile(tmp_path / "z.zip", "w") as pack:
        pack.writestr("a.csv", "a,b,c\n" + "1,2,3\n" * 30)
    assert "3 colonnes" in look(tmp_path / "z.zip")
    for i in range(6):
        (tmp_path / f"jour_{i}.txt").write_text("x" * (1000 if i != 4 else 3))
    assert "6 x  jour_#.txt" in look(tmp_path) and "Tres petits : jour_4.txt" in look(tmp_path)
