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


def test_waiting_for_gitlab():
    run("essai_attendre.py")
