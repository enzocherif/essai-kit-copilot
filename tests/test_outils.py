"""Les commandes pour les longues taches : documents.py et attendre_ci.py, sur de vrais fichiers et un faux GitLab."""
import subprocess, sys
from pathlib import Path
import pytest

HERE = Path(__file__).resolve().parent
TOOL = str(HERE.parent / "kit" / ".github" / "eco" / "documents.py")
sys.path.insert(0, str(Path(TOOL).parent))


def run(name, *more):
    done = subprocess.run([sys.executable, "-X", "utf8", str(HERE / name), *more], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    assert done.returncode == 0, done.stdout[-3000:] + done.stderr[-3000:]


def test_documents():
    pytest.importorskip("docx"), pytest.importorskip("openpyxl")
    run("essai_documents.py")


@pytest.mark.parametrize("way", ["meme", "melange"])
def test_irregular_documents(way):
    """Colonnes renommees, en-tetes sur deux lignes, tableaux coupes, hexadecimal, intertitres, deux langues : aucun changement perdu."""
    pytest.importorskip("docx")
    run("essai_irreguliers.py", "4", way)


def test_real_document_habits(tmp_path):
    """Ce que de vrais ICD publics ont montre : annexe renumerotee, lignes sans numero, texte recoupe autrement."""
    table = "| Line | Name | Range |\n|---|---|---|\n|  | Title | any |\n|  | Epoch | 0 to 602112 |\n| 2 | Week | {} |\n"
    (tmp_path / "a.md").write_text("# 30 APPENDIX 3: DATA FILES\n\n## 30.4 Format\n\nThe file is sent once per day\n\nby e- mail to the center.\n\n" + table.format("0 to 1024"), encoding="utf-8")
    (tmp_path / "b.md").write_text("# 40 APPENDIX 4: DATA FILES\n\n## 40.4 Format\n\nThe file is sent once\n\nper day by e-mail to the center.\n\n" + table.format("0 to 1023"), encoding="utf-8")
    call = lambda *a: subprocess.run([sys.executable, "-X", "utf8", TOOL, *a], capture_output=True, text=True, encoding="utf-8").stdout
    call("preparer", str(tmp_path))
    out = call("comparer", str(tmp_path), "a.md", "b.md")
    assert "0 to 1024 -> 0 to 1023" in out
    assert not any(x in out for x in ("RETIRE", "AJOUTE", "absentes", "nouvelles", "Phrases")), out
    for name, week in (("c", "7"), ("d", "8")):  # fins de ligne de Windows, puis lignes en | sans tableau
        (tmp_path / f"{name}.md").write_bytes(f"# 1 X\r\n\r\n| Name | Value |\r\n|---|---|\r\n| Week | {week} |\r\n\r\n| seul | {week} |\r\n".encode())
    call("preparer", str(tmp_path))
    out = call("comparer", str(tmp_path), "c.md", "d.md")
    assert "Value : 7 -> 8" in out and "| seul | 7 |" in out, out


def test_requirement_tables(tmp_path):
    """La mise en page des specifications ferroviaires publiques : des titres dans le tableau, et une exigence par ligne."""
    sys.path.insert(0, str(Path(TOOL).parent))
    import documents
    text = documents.grid([["ID", "Type", "Requirement"], ["X.1", "Head", "3.4 Telegrams"], ["X.2", "Req", "a"], ["X.3", "Head", '3.4.1 Command "Go"'], ["X.4", "Req", "b"]])
    assert "## 3.4 Telegrams" in text and '### 3.4.1 Command "Go"' in text and all(f"| X.{n} |" in text for n in (1, 2, 3, 4)), text
    last = [["ID", "Type", "Requirement", "", "", ""], ["X.4", "Req", "b", "", "", ""]]
    documents.joined(last, [["X.5", "Req", "c", "", "", ""]])
    assert last[-1][0] == "X.5" and len(last) == 3
    documents.joined(last, [["", "", "suite", "", "", ""]])
    assert last[-1][2] == "c suite" and len(last) == 3


def test_requirements_by_identifier():
    """Une exigence deplacee dans une section renommee reste la meme ; ajouts, retraits et majuscules sont vus."""
    import documents
    row = lambda *r: "| " + " | ".join(r) + " |"
    head = [row("ID", "Type", "Requirement"), "|---|---|---|"]
    many = [row(f"X.{n}", "Req", f"texte {n}") for n in range(10, 20)]
    a = "\n".join(["# 1 Ancien titre", "", *head, *many, row("X.1", "Req", "le champ cpuLoad vaut 0x01"), row("X.2", "Req", "retiree")])
    b = "\n".join(["# 4 Nouveau titre", "", *head, *many, row("X.1", "Req", "le champ CpuLoad vaut 0x02"), row("X.3", "Req", "nouvelle")])
    out = documents.compare(a, b)
    lines = [x for x in out.split("\n") if x.startswith("  - ")]
    assert len([x for x in lines if "X.1 |" in x and "0x01" in x and "0x02" in x and "cpuLoad -> CpuLoad" in x]) == 1, out
    assert any("AJOUTE   X.3" in x for x in lines) and any("ABSENT DE B   X.2" in x for x in lines) and "X.12" not in out, out


def test_text_named_xlsx(tmp_path):
    """Un export en texte nomme .xlsx, avec un titre au-dessus des colonnes : lu quand meme."""
    for name, unit in (("a", "VA"), ("b", "W")):
        (tmp_path / f"{name}.xlsx").write_text(f"NOTE: liste\t\t\tTitre\nservice\tnom\tadresse\tunite\nx\tTension\t800\tV\nx\tPuissance\t801\t{unit}\n", encoding="utf-8")
    call = lambda *a: subprocess.run([sys.executable, "-X", "utf8", TOOL, *a], capture_output=True, text=True, encoding="utf-8").stdout
    assert "lu comme un CSV" in call("preparer", str(tmp_path))
    out = call("comparer", str(tmp_path), "a.xlsx", "b.xlsx")
    assert "Puissance | unite : VA -> W" in out, out


def test_cases_of_the_outside_reviewer():
    pytest.importorskip("docx"), pytest.importorskip("openpyxl")
    run("essai_relecture.py")


def test_waiting_for_gitlab():
    run("essai_attendre.py")


def test_two_revisions_of_one_message(tmp_path):
    """Un message decrit dans deux documents de B : chacun est compare, et nomme. Une tres longue comparaison est coupee."""
    sys.path.insert(0, str(HERE.parent / "kit/.github/eco"))
    import documents
    table = lambda scale: f"## 1 Vitesse\n\n| Octet | Bit | Longueur | Champ | Echelle |\n|---|---|---|---|---|\n| 0 | 0 | 16 | vitesse | {scale} |\n| 2 | 0 | 8 | mode | 1 |\n"
    parts = [("b/rev B.docx", "# Messages rev B\n\n" + table("0.5")), ("b/rev C.docx", "# Messages rev C\n\n" + table("0.25"))]
    out = documents.compare("# Messages\n\n" + table("1"), "\n\n".join(t for _, t in parts), False, parts)
    assert "DECRITS PAR PLUSIEURS" in out and "DANS b/rev B.docx" in out and "DANS b/rev C.docx" in out and "1 -> 0.5" in out and "1 -> 0.25" in out and "RENOMME" not in out and "SANS EQUIVALENT dans" not in out, out
    for name, scale in (("a", 1), ("b", 2)):
        (tmp_path / f"{name}.md").write_text("# T\n\n" + "".join(f"## {i} Message {i}\n\n| Octet | Champ | Echelle |\n|---|---|---|\n| {i} | champ_{i} | {scale} |\n| 1 | autre | 3 |\n\n" for i in range(600)), encoding="utf-8")
    done = subprocess.run([sys.executable, "-X", "utf8", str(HERE.parent / "kit/.github/eco/documents.py"), "comparer", str(tmp_path), "a.md", "b.md"], capture_output=True, text=True, encoding="utf-8")
    if "COUPE ICI" in done.stdout:
        assert len(done.stdout) < 34000 and "champ_599" in (tmp_path / ".documents/comparaison.txt").read_text(encoding="utf-8")
    else:
        assert len(done.stdout) < 34000, done.stdout[:500] + done.stderr


def test_witnesses(tmp_path):
    """temoin.py : rejouer, puis ne montrer que ce qui change."""
    project = tmp_path / "projet"
    (project / ".github/eco").mkdir(parents=True)
    (project / "journaux").mkdir()
    tool = project / ".github/eco/temoin.py"
    tool.write_bytes((HERE.parent / "kit/.github/eco/temoin.py").read_bytes())
    program = "import sys\nrows = ['heure;champ;valeur']\nfor i, x in enumerate(open(sys.argv[1]).read().split()):\n    rows += [f'{i};vitesse;{int(x) * FACTOR}', f'{i};mode;{x}']\nopen(sys.argv[2], 'w').write('\\n'.join(rows))\n"
    (project / "lire.py").write_text(program.replace("FACTOR", "2"), encoding="utf-8")
    for day in (1, 2):
        (project / f"journaux/jour {day}.txt").write_text(" ".join(str(n * day) for n in range(1, 50)), encoding="utf-8")
    subprocess.run(["git", "init", "-q", str(project)], check=True)
    call = lambda *a: subprocess.run([sys.executable, "-X", "utf8", str(tool), *a], cwd=project, capture_output=True, text=True, encoding="utf-8")
    assert call("comparer").returncode == 2 and "temoins.json" in call("comparer").stdout
    import json
    (project / ".github/eco/temoins.json").write_text(json.dumps([{"nom": "projet-1", "commande": f'"{sys.executable}" lire.py {{entree}} {{sortie}}', "entrees": "journaux/*.txt"}]), encoding="utf-8")
    assert "A NOTER" in call("comparer").stdout
    assert call("noter").returncode == 0 and call("comparer").returncode == 0
    (project / "lire.py").write_text(program.replace("FACTOR", "3"), encoding="utf-8")
    done = call("comparer")
    assert done.returncode == 1 and "49 lignes changees, 0 retirees, 0 ajoutees" in done.stdout and "valeur (49)" in done.stdout and "- 0;vitesse;2" in done.stdout and "+ 0;vitesse;3" in done.stdout and "mode" not in done.stdout, done.stdout
    assert call("noter").returncode == 0 and call("comparer").returncode == 1, "noter ne doit pas effacer la reference"
    assert call("accepter").returncode == 0 and call("comparer").returncode == 0
    (project / "lire.py").write_text("raise SystemExit('casse')", encoding="utf-8")
    assert call("comparer").returncode == 1 and "ECHEC" in call("comparer").stdout


def test_witness_in_one_command(tmp_path):
    import json
    (tmp_path / ".github/eco").mkdir(parents=True)
    tool = tmp_path / ".github/eco/temoin.py"
    tool.write_bytes((HERE.parent / "kit/.github/eco/temoin.py").read_bytes())
    (tmp_path / "copie.py").write_text("import sys\nopen(sys.argv[2], 'w').write(open(sys.argv[1]).read())\n", encoding="utf-8")
    for name in "ab":
        (tmp_path / f"{name}.txt").write_text("1;2\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    call = lambda *a: subprocess.run([sys.executable, "-X", "utf8", str(tool), *a], cwd=tmp_path, capture_output=True, text=True, encoding="utf-8")
    line = f'"{sys.executable}" copie.py {{entree}} {{sortie}}'
    for name in "ab":
        done = call("noter", "--nom", name, "--commande", line, "--entrees", f"{name}.txt")
        assert done.returncode == 0 and f"note     {name}" in done.stdout, done.stdout + done.stderr
    call("noter", "--nom", "b", "--commande", line, "--entrees", "b.txt")
    assert [x["nom"] for x in json.loads((tmp_path / ".github/eco/temoins.json").read_text(encoding="utf-8"))] == ["a", "b"]
    assert call("comparer").returncode == 0 and "2 identiques" in call("comparer").stdout
    assert call("noter", "--nom", "c").returncode == 2 and "{entree}" in call("noter", "--nom", "c", "--commande", "x", "--entrees", "*").stdout


def test_private_installation(tmp_path):
    import os
    project, home = tmp_path / "projet", tmp_path / "maison"
    project.mkdir(), home.mkdir()
    git = lambda *a: subprocess.run(["git", "-C", str(project), *a], capture_output=True, text=True, encoding="utf-8").stdout
    git("init", "-q")
    (project / "a.py").write_text("x = 1\n", encoding="utf-8")
    env = {**os.environ, "HOME": str(home), "USERPROFILE": str(home), "PYTHONUTF8": "1"}
    call = lambda *a: subprocess.run([sys.executable, str(HERE.parent / "kit/installer.py"), str(project), *a], capture_output=True, text=True, encoding="utf-8", env=env)
    exclude = project / ".git/info/exclude"
    exclude.parent.mkdir(exist_ok=True)
    exclude.write_bytes(b"# a moi\r\nnotes.txt\r\n")
    done = call("--perso", "--sans-tests")
    assert done.returncode == 0 and "CONTROLE FINAL : INACTIF" in done.stdout, done.stdout + done.stderr
    assert git("status", "--short", "--untracked-files=all").split() == ["??", "a.py"]
    call("--perso", "--sans-tests")
    assert exclude.read_text(encoding="utf-8").count("debut") == 1
    call("--desinstaller")
    assert exclude.read_bytes() == b"# a moi\r\nnotes.txt\r\n"


def test_rules_between_documents_come_first():
    """Une phrase qui dit quel document l'emporte est montree avant les differences ; un silence n'est pas annonce comme une suppression."""
    import documents as d
    yes = ["In case of conflict, this document takes precedence over the generic specification.", "Messages not described in this document are unchanged and remain as defined in the generic ICD.",
           "Les messages non cités restent ceux de la spécification générique.", "Un message absent de l'ICD du projet suit l'ICD générique.", "Le présent document annule et remplace la version B.",
           "For everything else, see the generic ICD.", "Ce document complète l'ICD générique.", "Messages not listed here are not used in this project.", "This document only lists differences.", "Pour le reste, se reporter au document générique."]
    no = ["The priority of the message is 3.", "Ce document décrit les messages.", "Le train suit la voie.", "Each revision of the software follows the same process.", "The sensor sends one message every second."]
    found = {p for _, p in d.precedence([("x", "\n".join(yes + no))], 50)}
    assert found == set(yes), (found - set(yes), set(yes) - found)
    noise = [f"The ERROR version field {n} overrides the previous standard value." for n in range(9)]
    assert yes[1] in [p for _, p in d.precedence([("x", "\n".join(noise + yes[1:2]))])] and d.precedence([("x", "| Regle |\n| --- |\n| " + yes[3] + " |")])
    out = d.compare("# A\n\n## 1 Un\n\ntexte un\n\n## 2 Deux\n\ntexte deux\n", "# A\n\n## 1 Un\n\ntexte un\n")
    assert "ABSENTES DE B : 1" in out


def table(rows):
    return "| ID | Message |\n| --- | --- |\n" + "\n".join(f"| {n} | message {n} |" for n in rows) + "\n"


def run_documents(*args):
    return subprocess.run([sys.executable, TOOL, *map(str, args)], capture_output=True, text=True, encoding="utf-8").stdout


def test_what_a_project_does_not_mention_is_not_called_removed(tmp_path):
    (tmp_path / "generic.md").write_text("# Generic\n\n## Messages\n\n" + table(range(1, 31)), encoding="utf-8")
    (tmp_path / "project.md").write_text("# Project\n\nThis document only lists differences; everything else follows the generic ICD.\n\n## Messages\n\n" + table((3, 5)), encoding="utf-8")
    out = run_documents("comparer", tmp_path, "generic", "project")
    assert "RETIRE" not in out and out.index("ne veut pas dire retire") < out.index("everything else follows") < out.index("ABSENT DE B   ID") and len(out) < 2500, out
    assert "message 30" in run_documents("comparer", tmp_path, "generic", "project", "--tout")


def test_search_finds_titles_and_reading_is_limited(tmp_path):
    (tmp_path / "a.md").write_text("# A\n\n## 2.3 Message Heartbeat\n\nEvery second.\n\n## 9 Long\n\n" + "une ligne assez longue pour remplir\n\n" * 3000, encoding="utf-8")
    assert "Message Heartbeat" in run_documents("chercher", tmp_path, "Heartbeat")
    short = run_documents("lire", tmp_path, "a", "9")
    (tmp_path / "b.md").write_text("# B\n\n## 1 Bloc\n\n" + "x" * 30000, encoding="utf-8")
    assert len(run_documents("lire", tmp_path, "b", "1")) > 15000
    assert len(short) < 17000 and "COUPE ICI" in short and len(run_documents("lire", tmp_path, "a", "9", "--tout")) > 90000


@pytest.mark.skipif(sys.platform == "win32", reason="ces noms n'existent pas sous Windows")
def test_a_file_name_is_never_a_command(tmp_path):
    import temoin
    bad = tmp_path / "$(touch PIRATE).txt"
    bad.write_text("bonjour", encoding="utf-8")
    assert temoin.run({"commande": "cat {entree}"}, bad, tmp_path) == (b"bonjour", "")
    for command in ('cat "{entree}"', "cat '{entree}'"):
        assert temoin.run({"commande": command}, bad, tmp_path) == (b"bonjour", "")
    assert "sans guillemets" in temoin.run({"commande": 'cat "x/{entree}"'}, bad, tmp_path)[1] and not (tmp_path / "PIRATE").exists()
