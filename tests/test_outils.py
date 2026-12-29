"""Les commandes pour les longues taches : documents.py et attendre_ci.py, sur de vrais fichiers et un faux GitLab."""
import subprocess, sys
from pathlib import Path
import pytest

HERE = Path(__file__).resolve().parent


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


def test_waiting_for_gitlab():
    run("essai_attendre.py")
