"""Cree un projet jetable avec le kit installe, puis l'ouvre dans VS Code."""
import json, shutil, subprocess, sys, zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE / "projet-vscode"
if (HERE / "contenu.zip").exists():
    zipfile.ZipFile(HERE / "contenu.zip").extractall(HERE)
number = 2
while PROJECT.exists():  # un essai precedent n'est jamais touche
    PROJECT, number = HERE / f"projet-vscode-{number}", number + 1
PROJECT.mkdir()
files = {
    "calc.py": "def f():\n    return 1\n",
    "verif.py": "from calc import f\n\nassert f() == 1, 'f doit valoir 1'\nprint('ok')\n",
    "login.py": "def connexion(nom, mot_de_passe):\n    return bool(nom and mot_de_passe)\n",
    "LISEZMOI.md": "# Projet d'essai\n\nVerification : `python verif.py`\n",
}
for name, text in files.items():
    (PROJECT / name).write_text(text, encoding="utf-8")


def git(*args):
    subprocess.run(["git", "-C", str(PROJECT), "-c", "user.name=essai", "-c", "user.email=essai@example.com", *args], check=True)


git("init", "-q")
done = subprocess.run([sys.executable, str(HERE / "kit/2-complet/installer.py"), str(PROJECT)])
if done.returncode:
    sys.exit("L'installation a echoue. Garde ce texte.")
config = PROJECT / ".github/eco/config.json"
data = json.loads(config.read_text(encoding="utf-8"))
data["test_command"] = "python verif.py" if shutil.which("python") else "py -3 verif.py"
config.write_text(json.dumps(data, indent=2), encoding="utf-8")
git("add", "-A")
git("commit", "-qm", "depart")
print(f"\nPRET : {PROJECT}")
code = shutil.which("code")
if code and "--sans-ouvrir" not in sys.argv:
    subprocess.run([code, str(PROJECT), str(HERE / "CE-SOIR.md")])
elif not code:
    print("Ouvre VS Code, puis Fichier > Ouvrir le dossier, et choisis ce dossier.")
