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


def see(folder, name, data, *args):
    (folder / name).write_bytes(data if isinstance(data, bytes) else data.encode())
    return look(folder / name, *args)


def test_mesures_a_virgule_decimale(tmp_path):
    text = see(tmp_path, "m.csv", "temps;pression;debit\n" + "".join(f"0,{n % 90 + 10};1,{n % 80 + 10};5,33\n" for n in range(300)))
    assert "separateur « ; », " in text and "3 colonnes" in text and "temps | nombre" in text and "sans noms" not in text
    text = see(tmp_path, "s.csv", "".join(f"0,{n % 90 + 10};1,{n % 80 + 10};5,33\n" for n in range(300)))
    assert "separateur « ; »" in text and "3 colonnes" in text


@pytest.mark.parametrize("cells, low, high, said", [
    (['"12,345"', '"13,500"', '"1,234,567"'], "12345", "1234567", ""), (['950', '"1,100"', '"2,250"'], "950", "2250", ""),
    (['"0,512"', '"1,100"', '"2,250"'], "0.512", "2.25", ""), (['"1,100"', '"2,250"', '"3,500"'], "1100", "3500", "un millier"),
    (['"1.100,50"', '"2.200,75"', '"900,10"'], "900.1", "2200.75", ""), (["1\u00a0100,50".join('""'), "2\u202f200,75".join('""'), '"900,10"'], "900.1", "2200.75", ""),
    (["1.100", "2.250", "3.500"], "1.1", "3.5", "")])
def test_milliers(tmp_path, cells, low, high, said):
    text = see(tmp_path, "n.csv", "nom,prix\n" + "".join(f"objet{n},{cells[n % 3]}\n" for n in range(90)))
    row = next(x for x in text.split("\n") if x.startswith("prix |"))
    assert "| nombre |" in row and f"| {low} … " in row and f"… {high} |" in row, row
    assert (said in text) if said else "virgule ambigue" not in text and "peut avoir une virgule" not in text
    assert "types melanges" not in text


@pytest.mark.parametrize("titles", ["pays,2020,2021,2022", "id,a,a,b"])
def test_titres_avec_annees_ou_doublons(tmp_path, titles):
    text = see(tmp_path, "t.csv", titles + "\n" + "".join(f"p{n},{n * 3},{n * 5 + 1},{n * 7 + 2}\n" for n in range(300)))
    assert "300 lignes de donnees" in text and "sans noms" not in text
    assert "« a » : 2 colonnes portent ce nom" in text or "2020" in titles


def test_colonne_d_annees_sans_titre(tmp_path):
    assert "sans noms de colonnes" in see(tmp_path, "t.csv", "".join(f"ville{n},{2000 + n % 20},{n}\n" for n in range(100)))


def test_erreur_sans_heure_visible(tmp_path):
    text = see(tmp_path, "a.log", "".join(f"2024-03-01 00:{n // 60:02}:{n % 60:02} INFO hello {n}\n" for n in range(300)) + "FATAL: out of memory\n")
    assert "FATAL: out of memory" in text and "FATAL 1" in text and "ecrites sans heure" in text and "suite" not in text


def test_deux_formats_d_heure(tmp_path):
    text = see(tmp_path, "a.log", "".join(f"2024-03-01 00:{n % 60:02}:00 INFO hello\n10.0.0.1 - [01/Mar/2024:00:{n % 60:02}:00] GET /a\n" for n in range(50)))
    assert "suite" not in text and "heure ecrite autrement" in text


def test_pas_d_erreur_inventee(tmp_path):
    text = see(tmp_path, "a.log", "".join(f"build {n}: no error\n" for n in range(300)))
    assert "Erreurs" not in text and "ERROR" not in text
    text = see(tmp_path, "b.log", "".join(f"2024-03-01 00:{n // 60:02}:{n % 60:02} [trace=ab{n}] ERROR payment refused\n" for n in range(100)) + "2024-03-01 01:00:00 compilation finished with 12 errors\n")
    assert "ERROR 100" in text and "TRACE" not in text and "12 errors" in text.split("Erreurs :")[1] and "Rien d'anormal" not in text


def test_minuit(tmp_path):
    text = see(tmp_path, "a.log", "".join(f"{(22 + n // 60) % 24:02}:{n % 60:02}:00 INFO x\n" for n in range(200)))
    assert "3.3 h" in text and "recule" not in text


def test_sans_valeurs_ne_montre_rien(tmp_path):
    for name, data in {"a.bin": b"\0\1password=Tr0ub4dor;\0\0\1" * 20, "a.json": '{"clients": {"paul0@acme.fr": {"solde": 5}, "33612345678": 4}}', "a.csv": "".join(f"Paul{n};Martin\n" for n in "abcdefghijklmnop")}.items():
        text = see(tmp_path, name, data, "--sans-valeurs")
        assert not any(x in text for x in ("password", "7061", "paul", "336", "Paul", "Martin")), text


def test_fichiers_abimes_en_une_phrase(tmp_path):
    whole = gzip.compress("".join(f"2024-03-01 00:00:{n % 60:02} INFO x{random.random()}\n" for n in range(20000)).encode())
    assert "coupee" in see(tmp_path, "a.log.gz", whole[:-2000]) and "coupee" in see(tmp_path, "c.log.gz", whole[:3000])
    for name, data in {"b.gz": b"pas une archive", "p.json": "[" * 100000 + "]" * 100000}.items():
        (tmp_path / name).write_bytes(data.encode() if isinstance(data, str) else data)
        done = subprocess.run([sys.executable, str(TOOL), str(tmp_path / name)], capture_output=True, text=True, encoding="utf-8", errors="replace")
        assert "Traceback" not in done.stderr and len(done.stdout + done.stderr) < 1500, done.stderr[-500:]


QUOTE = '"'


def test_guillemet_jamais_ferme(tmp_path):
    text = see(tmp_path, "q.csv", "a,b,c\n" + "".join(f"{n},{QUOTE if n == 100 else ''}x{n},{n}\n" for n in range(300)))
    assert "guillemet ouvert ligne 102 n'est jamais ferme : les 200 dernieres lignes" in text and "coupee" not in text


def test_barre_de_progression_et_numero_de_ligne(tmp_path):
    text = see(tmp_path, "a.log", "".join(f"{n}%\r{n + 1}%\rfait {n}\n" for n in range(100)) + "etape\nERROR boom\n")
    assert "ERROR boom" in text and "ligne 102" in text


def test_encodage_tardif(tmp_path):
    text = see(tmp_path, "v.csv", ("nom;n\n" + "Paris;1\n" * 60000 + "Orl\u00e9ans;2\n" * 30).encode("cp1252"), "--colonne", "nom")
    assert "Orl\u00e9ans x30" in text and "lus comme du Windows-1252" in text


def test_grande_liste_json_et_balise_repetee(tmp_path):
    assert "| int | 5000" in see(tmp_path, "l.json", json.dumps({"a": {"b": {"c": list(range(5000))}}}))
    text = see(tmp_path, "x.xml", "<r>" + "".join(f"<o id='{n}'><tag>a</tag><tag>b</tag></o>" for n in range(20)) + "</r>")
    assert "« tag » est repete" in text


def test_virgule_ambigue_dans_un_fichier_a_points_virgules(tmp_path):
    text = see(tmp_path, "n.csv", "nom;prix\n" + "".join(f"objet{n};{n % 8 + 1},{n % 7 + 1}00\n" for n in range(90)))
    assert "peut avoir une virgule decimale" in text and "une decimale" in text and "| 1.1 … " in text
