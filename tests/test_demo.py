"""La demonstration de la page d'accueil : elle doit marcher sur n'importe quel PC, sans Copilot."""
import subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_demo(tmp_path):
    done = subprocess.run([sys.executable, str(ROOT / "demo.py")], capture_output=True, text=True, encoding="utf-8", timeout=60, cwd=tmp_path)
    assert done.returncode == 0, done.stderr
    assert not done.stderr and "tokens" in done.stdout


def test_readme_shows_the_real_output():
    """Ce que la page montre est ce que le programme affiche."""
    done = subprocess.run([sys.executable, str(ROOT / "demo.py")], capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert done.stdout.strip() in (ROOT / "README.md").read_text(encoding="utf-8")
