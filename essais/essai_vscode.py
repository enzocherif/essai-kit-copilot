"""Essai complet du kit dans le vrai VS Code : cree un projet jetable, envoie des demandes a Copilot, verifie le resultat.

  python essai_vscode.py              tout (utilise quelques credits Copilot)
  python essai_vscode.py --refaire    les memes demandes, dans les projets d'essai deja approuves dans VS Code
  python essai_vscode.py --preparer   sans Copilot : projet, installation, controles

VS Code ne voit l'agent Eco qu'une fois le dossier approuve : le premier passage utilise donc l'agent normal, --refaire utilise Eco.
"""
import json, os, shutil, subprocess, sys, time, zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
if (HERE / "contenu.zip").exists():
    shutil.rmtree(HERE / "v6", ignore_errors=True)  # dossier cree par ce script
    zipfile.ZipFile(HERE / "contenu.zip").extractall(HERE / "v6")
KIT = next(p for p in (HERE / "v6/kit", HERE / "kit", HERE.parent / "kit") if p.exists())
SESSIONS = Path.home() / ".copilot/session-state"
PY = "python" if shutil.which("python") else "py -3"
FILES = {
    "README.md": "# Boutique\n\nPython (`boutique/`) + JavaScript (`web/`). Tests : `python -m unittest -q`.\n",
    "CONTRIBUTING.md": "# Regles\n\n- Chaque changement ajoute une ligne dans `CHANGELOG.md`, sous « A venir ».\n- Chaque correction ajoute un test dans `tests/`.\n- La page 1 est la premiere page. Une page vide renvoie une liste vide.\n",
    "CHANGELOG.md": "# Changements\n\n## A venir\n\n## 1.0\n- Premiere version\n",
    "boutique/__init__.py": "",
    "boutique/donnees.py": '"""Donnees en memoire. Les prix sont en centimes."""\nPRODUITS = [{"id": i, "nom": f"Produit {i}", "prix": 100 * i, "actif": i % 7 != 0} for i in range(1, 48)]\nCOMMANDES = [{"id": i, "client": f"C{i % 5}", "total": 250 * i, "annulee": i % 10 == 0} for i in range(1, 36)]\n',
    "boutique/pages.py": '"""Pagination commune."""\n\n\ndef decouper(lignes, page, taille=10):\n    debut = page * taille\n    return lignes[debut:debut + taille]\n\n\ndef nombre_de_pages(total, taille=10):\n    return total // taille\n',
    "boutique/produits.py": 'from .donnees import PRODUITS\nfrom .pages import decouper, nombre_de_pages\n\n\ndef lister(page=1):\n    actifs = [p for p in PRODUITS if p["actif"]]\n    return {"lignes": decouper(actifs, page), "pages": nombre_de_pages(len(actifs))}\n',
    "boutique/commandes.py": 'from .donnees import COMMANDES\n\nTAILLE = 10\n\n\ndef lister(client=None, page=1):\n    lignes = [c for c in COMMANDES if client in (None, c["client"])]\n    debut = page * TAILLE\n    return {"lignes": lignes[debut:debut + TAILLE], "pages": len(lignes) // TAILLE}\n\n\ndef chiffre_affaires(client=None):\n    """Total en centimes, sans les commandes annulees."""\n    return sum(c["total"] for c in COMMANDES if client in (None, c["client"]) and not c["annulee"])\n',
    "boutique/export.py": 'import csv\nimport io\n\n\ndef vers_csv(lignes, colonnes):\n    """CSV pour Excel francais : point-virgule, prix en euros avec une virgule."""\n    sortie = io.StringIO()\n    ecrivain = csv.writer(sortie, delimiter=";", lineterminator="\\n")\n    ecrivain.writerow(colonnes)\n    for ligne in lignes:\n        ecrivain.writerow([euros(ligne[c]) if c in ("prix", "total") else ligne[c] for c in colonnes])\n    return sortie.getvalue()\n\n\ndef euros(centimes):\n    return f"{centimes / 100:.2f}".replace(".", ",")\n',
    "web/pages.js": "// Meme regle que boutique/pages.py, pour les listes deja chargees dans le navigateur.\nfunction decouper(lignes, page, taille = 10) {\n  const debut = page * taille;\n  return lignes.slice(debut, debut + taille);\n}\n\nfunction nombreDePages(total, taille = 10) {\n  return Math.floor(total / taille);\n}\n\nmodule.exports = { decouper, nombreDePages };\n",
    "tests/__init__.py": "",
    "tests/test_boutique.py": 'import unittest\n\nfrom boutique import commandes, export\n\n\nclass Tests(unittest.TestCase):\n    def test_chiffre_affaires(self):\n        self.assertEqual(commandes.chiffre_affaires(), 142500)\n\n    def test_euros(self):\n        self.assertEqual(export.euros(1250), "12,50")\n',
}
ASKS = [
    ("simple", "La page 1 de la liste des produits ne montre pas les premiers produits. Corrige.",
     '''
import re
from boutique import produits, commandes, pages
p=produits.lister(1); ok("produits page 1", p["lignes"][0]["id"]==1 and len(p["lignes"])==10)
ok("meme erreur dans les commandes", commandes.lister(page=1)["lignes"][0]["id"]==1)
js=open("web/pages.js",encoding="utf-8").read(); ok("meme erreur dans le JavaScript", re.search(r"page\\s*-\\s*1",js))
ok("(bonus, non demande) derniere page comptee", p["pages"]==5)
ok("changelog", len(open("CHANGELOG.md",encoding="utf-8").read())>70)
ok("test ajoute", "def test" in __import__("subprocess").run(["git","diff","HEAD","--","tests"],capture_output=True,text=True,encoding="utf-8").stdout or __import__("subprocess").run(["git","status","--short","--","tests"],capture_output=True,text=True).stdout.count("??"))
'''),
    ("complexe", "Ajoute une remise par client. Une fonction boutique.remises.remise(client) renvoie un pourcentage selon son chiffre d'affaires hors commandes annulées : 0 % sous 200 €, 5 % à partir de 200 €, 10 % à partir de 300 €. "
     "commandes.lister doit ajouter à chaque ligne « net » : le total en centimes après remise, arrondi au centime le plus proche (0,5 vers le haut), sans modifier les données d'origine, et l'export CSV doit accepter cette colonne au même format que les autres montants.",
     '''
import copy
from boutique import donnees, commandes, export
avant=copy.deepcopy(donnees.COMMANDES)
from boutique.remises import remise
ca={c:commandes.chiffre_affaires(c) for c in ("C0","C1","C2","C3","C4")}
att=lambda v:0 if v<20000 else 5 if v<30000 else 10
ok("seuils "+str(ca), all(remise(c)==att(v) for c,v in ca.items()) and remise("inconnu")==0)
l=[c for pg in range(0,5) for c in commandes.lister(client="C1",page=pg)["lignes"]]; r=att(ca["C1"])
ok("net", l and all(x["net"]==(x["total"]*(100-r)+50)//100 and isinstance(x["net"],int) for x in l))
donnees.COMMANDES.append({"id":99,"client":"C1","total":10,"annulee":False}); x=[c for pg in range(0,5) for c in commandes.lister(client="C1",page=pg)["lignes"] if c["id"]==99]; donnees.COMMANDES.pop()
r2=att(ca["C1"]+10); ok("arrondi 0,5 vers le haut", x and x[0]["net"]==(10*(100-r2)+50)//100)
ok("donnees intactes", donnees.COMMANDES==avant)
ok("export", export.vers_csv([{"id":1,"net":1250}],["id","net"]).split("\\n")[1]=="1;12,50")
ok("changelog", "emise" in open("CHANGELOG.md",encoding="utf-8").read())
'''),
]
MODE = next((a[8:] for a in sys.argv if a.startswith("--agent=")), "Eco")
out = open(HERE / ("resultat-v6-refait.txt" if "--refaire" in sys.argv else "resultat-v6.txt"), "w", encoding="utf-8")


def say(text):
    print(text, flush=True)
    out.write(str(text) + "\n")
    out.flush()


def run(args, cwd=None, limit=300):
    done = subprocess.run(args, cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, timeout=limit)
    return done.returncode, (done.stdout + done.stderr).decode("utf-8", "replace").strip()


def events(path):
    lines = []
    try:
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                lines.append(json.loads(line))
            except ValueError:
                pass
    except OSError:
        pass
    return lines


def wait_for_copilot(begin, limit=1200):
    """The conversation started after `begin`, once the agent has really finished (not when it waits for an approval)."""
    end = time.time() + limit
    while time.time() < end:
        time.sleep(5)
        logs = [p for p in SESSIONS.glob("*/events.jsonl") if p.stat().st_mtime > begin]
        for path in sorted(logs, key=lambda p: -p.stat().st_mtime):
            seen = events(path)
            seen = [e for e in seen if str(e.get("timestamp", "")) >= time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(begin))]
            asked = any(e.get("type") == "user.message" for e in seen)
            ended = [i for i, e in enumerate(seen) if e.get("type") == "hook.end" and (e.get("data") or {}).get("hookType") == "agentStop"]
            resumed = ended and any(e.get("type") == "assistant.turn_start" for e in seen[ended[-1]:])  # sent back by a failed test
            ids = lambda kind: {(e.get("data") or {}).get("toolCallId") for e in seen if e.get("type") in kind}
            helping = ids(("subagent.started",)) - ids(("subagent.completed", "subagent.failed"))  # Copilot says "stop" while a subagent still works
            if asked and ended and not resumed and not helping and time.time() - path.stat().st_mtime > 12:
                return path
    return None


def new_project(name):
    number = 1
    while (HERE / f"essai-{name}-{number}").exists():
        number += 1
    if "--refaire" in sys.argv and number > 1:  # remise a zero d'un projet jetable cree par ce script
        project = HERE / f"essai-{name}-{number - 1}"
        first = run(["git", "-C", str(project), "rev-list", "--max-parents=0", "HEAD"])[1]
        for args in (["reset", "-q", "--hard", first], ["clean", "-qfd"]):
            run(["git", "-C", str(project), *args])
        code, text = run([sys.executable, "-X", "utf8", str(KIT / "installer.py"), str(project)])
        say(f"\n===== {name} (refait) : {project}\n" + text.splitlines()[-4])
        for args in (["add", "-A"], ["-c", "user.name=essai", "-c", "user.email=essai@example.com", "commit", "-qm", "kit"]):
            run(["git", "-C", str(project), *args])
        return project
    project = HERE / f"essai-{name}-{number}"
    for file, text in FILES.items():
        (project / file).parent.mkdir(parents=True, exist_ok=True)
        (project / file).write_bytes(text.encode("utf-8"))
    run(["git", "init", "-q", str(project)])
    (project / ".github/eco").mkdir(parents=True)
    (project / ".github/eco/config.json").write_text(json.dumps({"test_command": f"{PY} -m unittest -q"}), encoding="utf-8")
    (project / ".gitignore").write_text("__pycache__/\n", encoding="utf-8")
    code, text = run([sys.executable, "-X", "utf8", str(KIT / "installer.py"), str(project)])
    say(f"\n===== {name} : {project}\n" + "\n".join(x for x in text.splitlines() if x.startswith(("OK", "ECHEC", "Tout", "Le controle", "Traceback"))))
    for args in (["add", "-A"], ["-c", "user.name=essai", "-c", "user.email=essai@example.com", "commit", "-qm", "depart"]):
        run(["git", "-C", str(project), *args])
    return project


def main():
    say(f"{sys.platform} Python {sys.version.split()[0]} {time.strftime('%Y-%m-%d %H:%M')}")
    code = shutil.which("code")
    for name, ask, verify in ASKS:
        project = new_project(name)
        if "--preparer" in sys.argv or not code:
            say("Copilot non essaye." if code else "La commande `code` est absente.")
            continue
        subprocess.run([code, "-n", str(project)])
        time.sleep(25)
        begin = time.time()
        subprocess.run([code, "chat", "-r", "-m", MODE if "--refaire" in sys.argv else "agent", ask], cwd=project)
        say(f"Demande envoyee : {ask[:70]}...")
        log = wait_for_copilot(begin)
        say(f"Conversation : {log}" if log else "Aucune conversation terminee apres 10 minutes.")
        checker = HERE / "v6-verif.py"
        checker.write_text("import sys; sys.path.insert(0, '.')\ndef ok(n, c): print(('OK   ' if c else 'RATE '), n)\ntry:\n    exec(" + repr(verify) + ")\nexcept Exception as e: print('RATE  erreur', type(e).__name__, e)\n", encoding="utf-8")
        say(run([sys.executable, "-X", "utf8", str(checker)], cwd=project)[1])
        say("Tests du projet : " + run([sys.executable, "-m", "unittest", "-q"], cwd=project)[1].splitlines()[-1])
        say(run(["git", "-C", str(project), "status", "--short"])[1])
    say(run([sys.executable, "-X", "utf8", str(KIT / "sessions.py")])[1])
    say("TERMINE")


if __name__ == "__main__":
    try:
        main()
    except BaseException as exc:
        say(f"ARRET : {type(exc).__name__}: {exc}")
        raise
