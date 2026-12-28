"""La boite a outils en action, en 20 secondes : sans Copilot, sans credit, sans rien installer.

  python demo.py

Un petit projet jetable, un faux serveur de tickets, et les vrais programmes de la boite a outils.
"""
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(ROOT / "simulation"), str(ROOT / "kit/.github/eco")]
import donnees  # noqa: E402
import mcp_econome  # noqa: E402

SEED = "7"
STEPS = 5  # allers-retours d'une petite demande


def run(folder, *args, text=None):
    return subprocess.run([sys.executable, "-X", "utf8", *args], cwd=folder, input=text, capture_output=True, text=True, encoding="utf-8")


def say(title):
    print(f"\n{title}\n{'-' * len(title)}")


def bar(label, tokens, most):
    print(f"  {label:<34}{'#' * max(1, round(28 * tokens / most)):<29}{tokens:>7,} tokens".replace(",", " "))


def servers(folder):
    names = ("tickets", "wiki", "pipelines")
    file = folder / ".vscode/mcp.json"
    file.parent.mkdir(parents=True)
    file.write_text(json.dumps({"servers": {n: {"command": sys.executable, "args": [str(ROOT / "simulation/serveur.py"), n, SEED]} for n in names}}), encoding="utf-8")
    shutil.copytree(ROOT / "kit/.github", folder / ".github", ignore=shutil.ignore_patterns("__pycache__"))


def main():
    base = Path(tempfile.mkdtemp())
    folder = base / "projet"
    folder.mkdir()
    tool = ".github/eco/mcp_econome.py"
    servers(folder)
    print("Un projet branche a trois serveurs : tickets, wiki, pipelines.")

    say("1. Ce que Copilot envoie a chaque etape, meme pour changer une ligne")
    before = sum(int(x) for x in re.findall(r"outils\s+(\d+) tokens", run(folder, tool, "mesurer").stdout))
    for name, tools in (("tickets", "lister_tickets,lire_ticket"), ("wiki", "chercher_pages,lire_page"), ("pipelines", "lister_executions,lire_journal")):
        run(folder, tool, "brancher", name, "--outils", tools)
    text = (folder / ".github/copilot-instructions.md").read_text(encoding="utf-8")
    after = mcp_econome.tokens(text[text.index("<!-- serveurs -->"):])
    bar("Sans : le mode d'emploi complet", before, before)
    bar("Avec : une commande a taper", after, before)

    data = donnees.tickets(SEED)
    say(f"2. « Quel ticket parle du module {data['code']} ? »")
    raw = mcp_econome.tokens(json.dumps(data["items"], ensure_ascii=False))
    answer = run(folder, tool, "appel", "tickets", "lister_tickets", f"find={data['code']}").stdout.strip()
    bar(f"Sans : {len(data['items'])} tickets a lire", raw, raw)
    bar("Avec : le ticket cherche", mcp_econome.tokens(answer), raw)
    print("\n  La reponse recue par le modele :\n")
    found = data["phrase"] in answer and str(data["ticket"]) in answer
    print(f"    {answer.splitlines()[0]}")
    print(f"    ticket {data['ticket']} : « {data['phrase'][:90]} »" if found else f"    {answer[:300]}")

    say("3. L'agent dit « j'ai fini », mais il a casse un test")
    (folder / "prix.py").write_text("def remise(x):\n    return x * 0.9\n", encoding="utf-8")
    (folder / "test_prix.py").write_text("from prix import remise\nassert remise(100) == 90, 'la remise doit etre de 10 %'\n", encoding="utf-8")
    (folder / ".github/eco/config.json").write_text(json.dumps({"test_command": f'"{sys.executable}" test_prix.py'}), encoding="utf-8")
    for args in (["init", "-q"], ["add", "-A"], ["-c", "user.name=demo", "-c", "user.email=demo@example.com", "commit", "-qm", "depart"]):
        subprocess.run(["git", *args], cwd=folder, capture_output=True)
    event = json.dumps({"sessionId": base.name, "cwd": str(folder)})
    run(folder, "-I", ".github/eco/eco.py", "start", text=event)
    stopped = []
    for value, label in (("0.8", "Remise passee a 20 % par erreur"), ("0.90", "Remise corrigee")):
        (folder / "prix.py").write_text(f"def remise(x):\n    return x * {value}\n", encoding="utf-8")
        done = json.loads(run(folder, "-I", ".github/eco/eco.py", "stop", text=event).stdout or "{}")
        stopped.append(done.get("decision") == "block")
        print(f"  {label:<34}-> {'RENVOYE AU TRAVAIL, avec le message du test' if stopped[-1] else 'accepte, sans depenser un token'}")

    shutil.rmtree(base, ignore_errors=True)
    good = found and stopped == [True, False] and after < before / 10
    print("\nEt dans votre projet ?   python kit/diagnostic.py --jours 30" if good else "\nQuelque chose n'a pas marche comme prevu : copiez ce texte dans un ticket.")
    return 0 if good else 1


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    sys.exit(main())
