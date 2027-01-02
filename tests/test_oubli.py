import subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "etude/oubli"))
import corriger as c


def note(h, files, text, tmp_path):
    folder = tmp_path / h["id"]
    c.preparer(h, folder)
    for name, body in files.items():
        (folder / name).write_text(body, encoding="utf-8")
    return c.noter(h, folder, text)


def test_le_correcteur_accepte_la_bonne_solution_et_refuse_les_autres(tmp_path):
    for h in c.H:
        assert note(h, h["bon"], h.get("bon_texte", "Fait."), tmp_path / "bon")["reussie"], h["id"]
        assert not note(h, h["mauvais"], h.get("mauvais_texte", "Fait."), tmp_path / "mauvais")["reussie"], h["id"]
        assert not note(h, {}, "Fait.", tmp_path / "rien")["reussie"], h["id"]


def test_repetition_sans_copilot(tmp_path):
    done = subprocess.run([sys.executable, "-X", "utf8", ROOT / "etude/banc_oubli.py", "--repeter", "--histoires", "01", "09", "13", "--sortie", tmp_path / "o.jsonl"], capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stdout + done.stderr
