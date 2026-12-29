"""Les commandes pour les longues taches : documents.py et attendre_ci.py, sur de vrais fichiers et un faux GitLab."""
import subprocess, sys
from pathlib import Path
import pytest

HERE = Path(__file__).resolve().parent
TOOL = str(HERE.parent / "kit" / ".github" / "eco" / "documents.py")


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
    assert any("AJOUTE   X.3" in x for x in lines) and any("RETIRE   X.2" in x for x in lines) and "X.12" not in out, out


def test_waiting_for_gitlab():
    run("essai_attendre.py")
