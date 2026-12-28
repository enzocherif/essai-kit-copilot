"""Relecture sans IA : elle trouve ce qu'on y a mis, et ne crie pas au loup sur un document propre."""
import re, subprocess, sys
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT / "kit/.github/eco/relire.py"
sys.path.insert(0, str(ROOT / "simulation"))


def run(*files):
    return subprocess.run([sys.executable, "-X", "utf8", str(TOOL), *map(str, files)], capture_output=True, text=True, encoding="utf-8").stdout


CLEAN = "# Guide\n\nCe document explique le demarrage. Nous nous arretons avant la mise en service.\n\n- un point\n- `tableau[]` et `f()`\n\n## Suite\n\nVoir la [section](#suite), ou [ce fichier](autre.md).\n\n```\nTODO le le code n'est pas relu\n```\n"


def test_a_clean_document_has_no_remark(tmp_path):
    (tmp_path / "autre.md").write_text("ok", encoding="utf-8")
    (tmp_path / "a.md").write_text(CLEAN, encoding="utf-8")
    assert "0 remarques" in run(tmp_path / "a.md")


@pytest.mark.parametrize("line,kind", [
    ("Le delai est est de trente secondes.", "Mot en double"), ("Le delai par defaut est decrit dans la section .", "Renvoi vide"), ("Pour la suite, voir .", "Renvoi vide"),
    ("Le module envoie ensuite le message vers le", "Phrase peut-etre inachevee"), ("Seuil : A COMPLETER avant la livraison.", "Reste de brouillon"), ("Lire [le guide](absent.md) avant.", "Lien casse"),
    ("Lire [la suite](#nulle-part) avant.", "Ancre introuvable"), ("Lire [la suite]() avant.", "Renvoi vide"), ("## ", "Titre vide")])
def test_each_defect_is_found_with_its_section(tmp_path, line, kind):
    (tmp_path / "autre.md").write_text("ok", encoding="utf-8")
    (tmp_path / "a.md").write_text(CLEAN + "\n## Defaut\n\n" + line + "\n", encoding="utf-8")
    text = run(tmp_path / "a.md")
    assert f"{kind} (1)" in text and "1 remarques" in text, text
    assert "[Defaut]" in text or kind == "Titre vide"


def test_our_own_documents():
    for page in (ROOT / "README.md", *(ROOT / "kit").glob("*.md")):
        assert "Mot en double" not in run(page) and "Lien casse" not in run(page), page


def test_other_encoding_and_missing_file(tmp_path):
    (tmp_path / "a.txt").write_bytes("Le délai est est court.\r\n".encode("cp1252"))
    assert "Mot en double" in run(tmp_path / "a.txt") and "introuvable" in run(tmp_path / "b.md")
