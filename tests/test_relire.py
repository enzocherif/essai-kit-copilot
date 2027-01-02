"""Relecture sans IA : elle trouve ce qu'on y a mis, et ne crie pas au loup sur un document propre."""
import re, subprocess, sys
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT / "kit/.github/eco/relire.py"
sys.path.insert(0, str(ROOT / "etude"))


def run(*files):
    return subprocess.run([sys.executable, "-X", "utf8", str(TOOL), *map(str, files)], capture_output=True, text=True, encoding="utf-8").stdout


CLEAN = "# Guide\n\nCe document explique le demarrage. Nous nous arretons avant la mise en service.\n\n- un point\n- `tableau[]` et `f()`\n\n## Suite\n\nVoir la [section](#suite), ou [ce fichier](autre.md).\n\n```\nTODO le le code n'est pas relu\n```\n"


def test_a_clean_document_has_no_remark(tmp_path):
    (tmp_path / "autre.md").write_text("ok", encoding="utf-8")
    (tmp_path / "a.md").write_text(CLEAN, encoding="utf-8")
    assert "0 remarques" in run(tmp_path / "a.md")


@pytest.mark.parametrize("line,kind", [
    ("Le delai est est de trente secondes.", "Mot en double"), ("Le delai par defaut est decrit dans la section .", "Renvoi vide"), ("Pour la suite, voir .", "Renvoi vide"),
    ("Le module envoie ensuite le message vers le", "Phrase coupee"), ("Seuil : A COMPLETER avant la livraison.", "Reste de brouillon"), ("Lire [le guide](absent.md) avant.", "Lien casse"),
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


CLEAN_LINES = ["- [ ] tache a faire", "Le <b>node</b>() et la fonction () sans argument.", "Il y a encore beaucoup a voir.", "See the table.", "Voir figure : le schema est clair.", "<a id='ici'></a>Voir [ici](#ici).", "<a name=la></a>Voir [la](#la).",
               "Sous titre\n----------\n\nVoir [plus haut](#sous-titre).", "## _Gras_\n\n[x](#gras)", "## <span>X</span> y\n\n[x](#x-y)", "## [Ref][1]\n\n[x](#ref)", "Lire [doc](b_(1).md) ou [cela](autre.md?plain=1).", "Ecrire ``[a](`b`)`` ou \\[x](absent.md).",
               "Bora Bora, eye eye-slash, myLink myLink-x.", "Il s'agit du point qu'on cherche à préciser.", "Il ne reste rien à compléter ici.", "Le ticket XXX-123 parle de l'application TODO List.", "Voici des outils que l'on a.", "Le paragraphe finit par https://exemple.fr/le/chemin",
               "<!-- TODO le le\nvoir . -->", "<pre>\nTODO le le\n</pre>", "[r]: https://exemple.fr", "## Notes\n\n## Notes de version\n\n### Notes\n\n[x](#notes-1)", "~~~\n```\n~~~", "````\n```\nTODO\n```\n````", "> ```\n> TODO le le\n> ```", "#123 est corrige.", "[x](autre.md#la-suite)"]


@pytest.mark.parametrize("line", CLEAN_LINES)
def test_no_false_alarm(tmp_path, line):
    (tmp_path / "autre.md").write_text("## La suite\n", encoding="utf-8")
    (tmp_path / "b_(1).md").write_text("ok", encoding="utf-8")
    (tmp_path / "a.md").write_text("# Guide\n\n" + line + "\n", encoding="utf-8")
    assert "0 remarques" in (text := run(tmp_path / "a.md")), text


@pytest.mark.parametrize("line,kind", [
    ("~~~\n```\n~~~\n\nVoir [le guide](absent.md).", "Lien casse"), ("[x](" + "a" * 300 + ".md)", "Lien casse"), ("[r]: absent.md", "Lien casse"), ("[x](autre.md#absente)", "Ancre introuvable"), ("## Notes\n\n## Notes de version\n\n[x](#notes-1)", "Ancre introuvable"),
    ("```\ncode", "Bloc de code jamais ferme"), ("Delai : à compléter", "Reste de brouillon"), ("Le delai est de [TODO] secondes.", "Reste de brouillon"), ("Voir section ?? pour la suite.", "Renvoi vide")])
def test_defects_an_outside_reader_found(tmp_path, line, kind):
    (tmp_path / "autre.md").write_text("## La suite\n", encoding="utf-8")
    (tmp_path / "a.md").write_text("# Guide\n\n" + line + "\n", encoding="utf-8")
    assert f"{kind} (1)" in (text := run(tmp_path / "a.md")) and "1 remarques" in text, text


@pytest.mark.parametrize("code", ["utf-16", "utf-8-sig"])
def test_windows_encodings_front_matter_and_star(tmp_path, code):
    (tmp_path / "a.md").write_text("---\ntitre: TODO le le\n---\n# Titre\r\n\r\nUn texte correct.\r\n\r\n[x](absent.md)\r\n", encoding=code)
    text = run(str(tmp_path / "*.md"))
    assert "Lien casse (1)" in text and "1 remarques" in text, text


def test_a_word_file_is_refused_not_approved(tmp_path):
    import subprocess, sys
    path = tmp_path / "a.docx"
    path.write_bytes(b"PK\x03\x04" + b"\0" * 50)
    script = Path(__file__).resolve().parents[1] / "kit/.github/eco/relire.py"
    out = subprocess.run([sys.executable, str(script), str(path)], capture_output=True, text=True, encoding="utf-8").stdout
    assert "rien n'a ete relu" in out and "0 remarques" not in out
