"""Installe, met a jour, controle ou retire la boite a outils dans un projet git.

  python installer.py CHEMIN_DU_PROJET                  installe ou met a jour
  python installer.py CHEMIN_DU_PROJET --dry-run        montre ce qui serait fait, sans rien ecrire
  python installer.py CHEMIN_DU_PROJET --check          tout marche-t-il sur ce PC ?
  python installer.py CHEMIN_DU_PROJET --desinstaller   retire la boite a outils
  python installer.py CHEMIN_DU_PROJET --remettre       installe aussi les fichiers que vous aviez supprimes
  python installer.py CHEMIN_DU_PROJET --perso          pour vous seul : rien ne part dans les commits de l'equipe
  python installer.py CHEMIN_DU_PROJET --sans-tests     n'essaie pas vos tests pendant l'installation
  python installer.py --version

Aucun fichier modifie par vous n'est ecrase : la nouvelle version est posee a cote, en *.eco-new.
Vos consignes (.github/copilot-instructions.md) sont gardees : la boite a outils n'y touche que son propre bloc.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE), str(HERE / ".github" / "eco")]
from eco import SIGNAL, WEAK, execute  # noqa: E402
from attendre_ci import is_error  # noqa: E402
from guide import computer  # noqa: E402
from detecter import all_groups, python_command, tracked  # noqa: E402
VERSION = "15.0"
MANIFEST = Path(".github/eco/manifest.json")
RULES = Path(".github/copilot-instructions.md")
BLOCK = re.compile(r"<!-- eco -->\n.*?<!-- fin eco -->\n", re.S)
CONFIG = Path(".github/eco/config.json")
WINDOW = Path.home() / ".copilot" / "settings.json"  # contextTier : la fenetre au tarif normal. Haiku coute 5 fois plus au-dela de 100 000 tokens


def content(path):
    return path.read_bytes().replace(b"\r\n", b"\n")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_json(path, default):
    if not path.exists():
        return default
    try:
        value = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        sys.exit(f"{path} n'est pas un JSON valide ({exc}). Rien n'a ete installe.")
    if not isinstance(value, dict):
        sys.exit(f"{path} n'a pas le format attendu. Rien n'a ete installe.")
    return value


def rules(mine, kit):
    """The user's instructions with the kit's block, up to date. Everything else is kept."""
    block = BLOCK.search(kit)[0]
    if BLOCK.search(mine):
        mine = BLOCK.sub(lambda m: block, mine, count=1)
        return mine if re.search(r"(?m)^# Decisions\s*$", mine) else mine.replace(block, block + "\n# Decisions\n\nNone yet.\n", 1)
    old = re.search(r"^# Working rules\n.*?(?=^# |\Z)", mine, re.M | re.S)  # before version 10, the block had no marks
    if old and ("Load a skill only when" in old[0] or "Keep command output short" in old[0]):
        return mine[:old.start()] + block + "\n" + mine[old.end():]
    return mine.rstrip("\n") + "\n\n" + block + ("" if "# Project map" in mine else kit[BLOCK.search(kit).end():])


def reason(text):
    """La ligne qui dit pourquoi la commande a echoue : la cause de Gradle, la premiere erreur, sinon la derniere ligne."""
    said = [x.strip() for x in text.splitlines() if x.strip()]
    for i, x in enumerate(said[:-1]):
        if x.endswith("went wrong:"):
            return " ".join(said[i + 1:i + 3])
    return next((x for x in said if SIGNAL.search(x) and not WEAK.search(x) and is_error(x)), said[-1] if said else "")


def find_tests(project):
    """Return (general command, working groups, groups to fix by hand, note). A command is kept only if it passes right now."""
    groups = all_groups(project)
    kept, refused, end = [], [], time.time() + 1200
    for group in groups:
        tool, second, tries = group.pop("tool", ""), group.pop("else", ""), 0
        if tool and not shutil.which(tool):
            print(f"Pas essaye : {group['command']}\n    « {tool} » n'est pas installe sur ce PC, ou pas dans le PATH")
            refused.append({**group, "why": f"{tool} absent de ce PC"})
            continue
        if time.time() > end:
            refused.append({**group, "why": "pas essaye, faute de temps"})
            continue
        while True:
            print(f"Essai de : {group['command']}", flush=True)
            begin = time.time()
            code, text = execute(group["command"], project, 270)
            if code is None and tool in ("cmake", "cargo", "swift", "make") and tries < 3 and time.time() < end:
                tries += 1  # la premiere compilation est longue ; la suivante reprend ou celle-ci s'est arretee
                print("    premiere compilation longue : elle continue", flush=True)
                continue
            if code and second and "No module named pytest" in text:
                print("    pytest n'est pas installe : essai avec unittest")
                group["command"], second = second, ""
                continue
            break
        said = reason(text)
        print(f"    {'reussi' if code == 0 else 'trop long' if code is None else 'ECHOUE, non retenu'} en {time.time() - begin:.0f} s" + (f"\n    {said[:300]}" if code and said else ""))
        kept.append(group) if code == 0 else refused.append({**group, "why": "trop long" if code is None else "echoue"})
    note = f"{len(kept)} retenue(s)" + (f", {len(refused)} a regler a la main" if refused else "") if groups else "aucun test trouve"
    if len(kept) == 1 and kept[0]["paths"] == [""] and not refused:
        return kept[0]["command"], [], [], "les tests passent"
    return "", kept, refused, note


def check(project):
    """Run the real hook commands, in the shell Copilot uses, on a throwaway project with a test that fails, then passes."""
    try:
        hooks = json.loads((project / ".github/hooks/eco.json").read_text(encoding="utf-8-sig"))["hooks"]
    except (OSError, ValueError, KeyError):
        print("ECHEC : .github/hooks/eco.json est absent ou illisible.")
        return False
    if sys.platform == "win32":
        shells = [(n, [p, "-NoProfile", "-Command"], "powershell") for n in ("powershell", "pwsh") if (p := shutil.which(n))]
    else:
        shells = [("bash", [shutil.which("bash") or "/bin/sh", "-c"], "bash")]
    good = True
    for name, prefix, key in shells:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) if sys.version_info >= (3, 10) else tempfile.TemporaryDirectory() as folder:
            trial = Path(folder) / "essai \u00e9"
            shutil.copytree(project / ".github/eco", trial / ".github/eco", ignore=shutil.ignore_patterns("__pycache__"))
            (trial / ".github/eco/config.json").write_text('{"test_command": "git grep -q bon -- a.py"}', encoding="utf-8")
            (trial / "a.py").write_text("bon = 1\n", encoding="utf-8")
            for args in (["init", "-q"], ["add", "-A"], ["-c", "user.name=eco", "-c", "user.email=eco@example.com", "commit", "-qm", "eco"]):
                subprocess.run(["git", "-C", str(trial), *args], capture_output=True)
            for label, text, moment, blocked in (("demarrage", None, "sessionStart", False), ("rien de change : l'agent finit", None, "agentStop", False),
                                                 ("test casse : l'agent est renvoye corriger", "mauvais = 1\n", "agentStop", True),
                                                 ("test repare : l'agent finit", "bon = 2\n", "agentStop", False)):
                if text:
                    (trial / "a.py").write_text(text, encoding="utf-8")
                event = json.dumps({"sessionId": f"eco-check-{name}-{time.time_ns()}", "cwd": str(trial)}, ensure_ascii=False)
                if moment == "sessionStart":
                    first = event
                begin = time.time()
                try:
                    done = subprocess.run(prefix + [hooks[moment][0][key]], input=first.encode("utf-8"), cwd=trial, capture_output=True, timeout=60)
                    answer = json.loads(done.stdout.decode("utf-8-sig", "replace").strip() or "null")
                    ok = done.returncode == 0 and isinstance(answer, dict) and (answer.get("decision") == "block") == blocked
                    detail = "" if ok else f"\n    sortie : {done.stdout[:300]!r}\n    erreur : {done.stderr[:500]!r}"
                except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
                    ok, detail = False, f"\n    {type(exc).__name__}: {exc}"
                good &= ok
                print(f"{'OK   ' if ok else 'ECHEC'} [{name}] {label} ({time.time() - begin:.1f} s){detail}")
    print("Le controle final repond sur ce PC (essai sur un petit projet jetable)." if good else "Le controle ne marche PAS sur ce PC. Copiez ce texte pour obtenir de l'aide.")
    return good


def full_check(project):
    """Everything that can be checked without VS Code, with one thing to do for each problem."""
    good = True

    def say(ok, text, advice=""):
        nonlocal good
        good &= ok is not False
        print(f"{'OK   ' if ok else 'ECHEC' if ok is False else 'A VOIR'} {text}" + (f"\n      -> {advice}" if advice and not ok else ""))

    known = read_json(project / MANIFEST, {})
    say(bool(known), f"version installee : {known.get('version', 'inconnue') if known else 'aucune'} (celle-ci : {VERSION})", "python installer.py CHEMIN_DU_PROJET")
    if not known:
        return False
    say(True if known.get("version") == VERSION else None, "a jour" if known.get("version") == VERSION else "une autre version est installee", "relancer l'installation")
    say(sys.version_info >= (3, 9), f"Python {sys.version.split()[0]}, lance par « {python_command()} »", "installer Python 3.9 ou plus")
    agents = sorted(p.name[:-9] for p in (project / ".github/agents").glob("*.agent.md"))
    say("eco" in agents, f"agents : {', '.join(agents) or 'aucun'}", "relancer l'installation avec --remettre")
    text = (project / RULES).read_text(encoding="utf-8-sig") if (project / RULES).exists() else ""
    say(bool(BLOCK.search(text.replace("\r\n", "\n"))), "consignes", "relancer l'installation")
    say(None if "Not written yet" in text else True, "carte du projet", "taper /carte-projet une fois dans le chat")
    waiting = [str(p.relative_to(project)) for p in (project / ".github").rglob("*.eco-new")]
    say(None if waiting else True, f"fichiers a fusionner : {', '.join(waiting) or 'aucun'}", "comparer avec votre fichier, puis supprimer le .eco-new")
    good &= check(project)
    config = read_json(project / CONFIG, {})
    commands = [config["test_command"]] if config.get("test_command") else []
    commands += [g["command"] for g in config.get("tests") or [] if isinstance(g, dict) and g.get("command")]
    say(True if commands else None, f"tests lances en fin de tache : {len(commands)}", f"remplir test_command dans {CONFIG.as_posix()}")
    for command in commands:
        print(f"      {command}", flush=True)
        begin = time.time()
        code = execute(command, project, 270)[0]
        say(code == 0, f"{'reussi' if code == 0 else 'trop long' if code is None else 'echoue'} en {time.time() - begin:.0f} s", "lancer cette commande a la main, reparer, ou la changer dans config.json")
    for group in config.get("tests_to_fix") or []:
        say(None, f"tests non retenus : {group.get('command')}", "les reparer, puis relancer l'installation")
    for ok, what, advice in computer(project):
        say(ok, what, advice)
    names = re.findall(r"^## (.+)$", (re.search(r"<!-- serveurs -->(.*?)<!-- fin serveurs -->", text, re.S) or [0, ""])[1], re.M)
    for name in names:
        done = subprocess.run([sys.executable, str(project / ".github/eco/mcp_econome.py"), "appel", name], cwd=project, capture_output=True, text=True, encoding="utf-8", errors="replace")
        say(done.returncode == 0, f"serveur MCP {name}", (done.stdout or done.stderr).strip()[-300:])
    if not names:
        print("      Aucun serveur MCP branche (MCP.md si vous en utilisez).")
    print("\nA verifier a l'oeil dans VS Code : dossier approuve, cible Copilot (pas Local), agent Eco dans la liste.")
    print("Tout est bon." if good else "Il reste quelque chose a regler ci-dessus.")
    return good


def user_settings():
    """Vos reglages Copilot, ou None s'ils ne se lisent pas (commentaires)."""
    try:
        value = json.loads(WINDOW.read_text(encoding="utf-8-sig")) if WINDOW.exists() else {}
        return value if isinstance(value, dict) else None
    except (OSError, ValueError):
        return None


def window_setting(before, again):
    """(ce que l'on note, le fichier a ecrire ou None). Une valeur que vous avez choisie, ou retiree, reste comme elle est."""
    settings = user_settings()
    if settings is None:
        print(f"a completer a la main  {WINDOW} : ajouter \"contextTier\": \"default\"")
        return before or "", None
    if "contextTier" in settings or (before == "ajoute" and not again):
        return before or "", None
    return "ajoute", (json.dumps({**settings, "contextTier": "default"}, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def private_file(project):
    done = subprocess.run(["git", "-C", str(project), "rev-parse", "--git-path", "info/exclude"], capture_output=True, text=True, encoding="utf-8")
    return (project / done.stdout.strip()).resolve()


PRIVATE_BYTES = re.compile(rb"# boite a outils Copilot, debut\r?\n.*?# boite a outils Copilot, fin\r?\n", re.S)


def private(project, names):
    """Les fichiers restent sur ce PC : Git ne les propose plus dans les commits. Ceux que Git suit deja ne peuvent pas etre caches."""
    followed = set(tracked(project))
    path = private_file(project)
    path.parent.mkdir(parents=True, exist_ok=True)
    old = PRIVATE_BYTES.sub(b"", path.read_bytes()) if path.exists() else b""
    block = "# boite a outils Copilot, debut\n" + "\n".join("/" + n for n in sorted(names)) + "\n/.github/eco/__pycache__/\n# boite a outils Copilot, fin\n"
    path.write_bytes(old + (b"" if not old or old.endswith(b"\n") else b"\n") + block.encode("utf-8"))
    print("\nPour vous seul : ces fichiers n'iront pas dans vos commits (.git/info/exclude).")
    for name in sorted(set(names) & followed):
        print(f"  ATTENTION : Git suit deja {name}. Ne pas l'ajouter a vos commits, ou il partira chez vos collegues.")


def remove(project, dry):
    """Take the kit away. What the user changed is kept, and named."""
    known, kept, gone = read_json(project / MANIFEST, {}), [], []
    if not known:
        sys.exit("La boite a outils n'est pas installee ici.")
    home = Path.home() / ".agents" / "model-routers" / "eco.model-router.yaml"
    for key, value in known.items():
        path = home if key == "router" else project / key
        if not isinstance(value, str) or key in ("version", "fenetre", RULES.as_posix()) or not path.is_file():
            continue
        (gone if sha(content(path)) == value else kept).append(path)
    gone += [p for p in (project / MANIFEST, project / CONFIG, *(project / ".github").rglob("*.eco-new")) if p.is_file()]
    for path in gone:
        print(f"retire       {path}")
        if not dry:
            path.unlink()
    path = private_file(project)
    if not dry and path.is_file():
        old = path.read_bytes()
        new = PRIVATE_BYTES.sub(b"", old)
        if new != old:  # sinon, ne pas toucher a ce fichier de Git
            path.write_bytes(new)
    if known.get("fenetre") == "ajoute" and (settings := user_settings()) and settings.get("contextTier") == "default":
        print(f"allege        {WINDOW}")
        settings.pop("contextTier")
        if not dry:
            WINDOW.write_text(json.dumps(settings, indent=2, ensure_ascii=False) + "\n", encoding="utf-8") if settings else WINDOW.unlink()
    file = project / RULES
    if file.is_file():
        raw = file.read_bytes().decode("utf-8-sig")
        end = "\r\n" if "\r\n" in raw else "\n"
        text = re.sub(r"\n*<!-- serveurs -->\n.*?<!-- fin serveurs -->\n?", "\n", BLOCK.sub("", raw.replace("\r\n", "\n")), flags=re.S)
        text = re.sub(r"# Decisions\n\nNone yet\.\n*", "", text)
        text = re.sub(r"# Project map\n\nNot written yet\..*\n?", "", text).strip("\n")
        print(f"{'allege       ' if text else 'retire       '}{file}")
        if not dry:
            file.write_bytes((text + "\n").replace("\n", end).encode("utf-8")) if text else file.unlink()
    if not dry:
        shutil.rmtree(project / ".github/eco/__pycache__", ignore_errors=True)
        for build in [*(project / ".git").glob("eco-build*"), *(project / ".git").glob("eco-journaux")]:  # la construction C++ faite pour les tests
            shutil.rmtree(build, ignore_errors=True)
        for folder in sorted({p for g in gone for p in g.parents if project / ".github" in (p, *p.parents)}, key=lambda p: -len(p.parts)):
            if folder.is_dir() and not any(folder.iterdir()):
                folder.rmdir()
    for path in kept:
        print(f"GARDE        {path} : vous l'aviez modifie. A supprimer a la main si vous n'en voulez plus.")
    print("\nSimulation : rien n'a ete retire." if dry else "\nBoite a outils retiree. La carte du projet et les decisions notees, si elles existent, sont restees dans vos consignes.")


def valid(config):
    """config.json as a person may have typed it: say what is wrong before writing anything."""
    for name in ("tests", "tests_to_fix"):
        value = config.get(name)
        if value and not (isinstance(value, list) and all(isinstance(g, dict) and isinstance(g.get("paths"), list) and isinstance(g.get("command"), str) for g in value)):
            sys.exit(f'{CONFIG.as_posix()} : {name} doit ressembler a [{{"paths": ["src/Api"], "command": "dotnet test"}}]. Rien n\'a ete installe.')


def main():
    options = {a for a in sys.argv[1:] if a.startswith("--")}
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    dry = "--dry-run" in options
    if options == {"--version"} and not args:
        print(f"Boite a outils Copilot econome {VERSION}")
        return
    if len(args) != 1 or not Path(args[0]).is_dir() or options - {"--dry-run", "--check", "--desinstaller", "--remettre", "--perso", "--sans-tests"}:
        sys.exit(__doc__)
    project = Path(args[0]).resolve()
    if "--check" in options:
        sys.exit(0 if full_check(project) else 1)
    if "--desinstaller" in options:
        remove(project, dry)
        return
    if not (project / ".git").exists():
        sys.exit("Ce dossier n'est pas la racine d'un projet git. Rien n'a ete installe.")
    if not shutil.which("git"):
        sys.exit("Il manque `git` dans le PATH. Rien n'a ete installe.")

    # 1. Decide everything before writing anything.
    known = read_json(project / MANIFEST, {})
    config = read_json(project / CONFIG, {})
    valid(config)
    pairs = [(s, project / s.relative_to(HERE), s.relative_to(HERE).as_posix())
             for s in sorted((HERE / ".github").rglob("*")) if s.is_file() and "__pycache__" not in s.parts]
    writes, manifest, compare, seen, latest, refused = [], {}, [], known.get("vu", {}), {}, []
    for source, target, key in pairs:
        parent = next(p for p in target.parents if p.exists())
        if not parent.is_dir():
            sys.exit(f"{parent} est un fichier, pas un dossier. Rien n'a ete installe.")
        data = content(source)
        if key == CONFIG.as_posix():
            continue
        manifest[key] = latest[key] = sha(data)
        if key == RULES.as_posix() and target.exists():
            raw = target.read_bytes().decode("utf-8-sig")
            mine, end = raw.replace("\r\n", "\n"), "\r\n" if "\r\n" in raw else "\n"
            new = rules(mine, data.decode("utf-8"))
            if new == mine:
                print(f"deja a jour  {target}")
            else:
                writes.append((target, new.replace("\n", end).encode("utf-8"), "complete"))
        elif not target.exists() and key in known and "--remettre" not in options:
            refused.append(key)
        elif not target.exists():
            writes.append((target, data, "ajoute"))
        elif content(target) == data:
            print(f"deja a jour  {target}")
        elif known.get(key) == sha(content(target)):
            writes.append((target, data, "mis a jour"))
        elif seen.get(key) == sha(data):
            manifest[key] = known.get(key, "")
            print(f"garde le votre  {target}")
            if target.with_name(target.name + ".eco-new").exists():
                compare.append(target.with_name(target.name + ".eco-new"))
        else:
            aside = target.with_name(target.name + ".eco-new")
            if aside.exists() and content(aside) != data and sha(content(aside)) != seen.get(key):
                sys.exit(f"{aside} existe deja. Comparez-le et supprimez-le, puis relancez. Rien n'a ete installe.")
            manifest[key] = known.get(key, "")
            compare.append(aside)
            writes.append((aside, data, "A COMPARER"))
    window, text = window_setting(known.get("fenetre"), "--remettre" in options)
    manifest["fenetre"] = window
    if text:
        writes.append((WINDOW, text, "complete" if WINDOW.exists() else "ajoute"))
    merged = {**read_json(HERE / CONFIG, {}), **config}
    note = "deja configuree"
    again = merged.get("tests_to_fix") or []
    if again and not dry:  # repaired since the last time?
        for group in again:
            print(f"Nouvel essai de : {group['command']}", flush=True)
        good = [g for g in again if execute(g["command"], project, 270)[0] == 0]
        for group in good:
            group.pop("why", None)
        merged["tests"] = (merged.get("tests") or []) + good
        merged["tests_to_fix"] = [g for g in again if g not in good]
    if not merged.get("test_command") and not merged.get("tests"):
        if dry:
            note = "sera cherchee a l'installation"
        elif "--sans-tests" in options:
            merged["test_command"], merged["tests"], merged["tests_to_fix"], note = "", [], [], "non cherches, a votre demande"
        else:
            merged["test_command"], merged["tests"], merged["tests_to_fix"], note = find_tests(project)
    if merged != config:
        writes.append((project / CONFIG, (json.dumps(merged, indent=2, ensure_ascii=False) + "\n").encode(), "configure"))

    # 2. Write.
    for target, data, label in writes:
        print(f"{label:<12} {target}")
        if not dry:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
    if dry:
        print("\nSimulation : rien n'a ete ecrit.")
        return
    (project / MANIFEST).write_text(json.dumps({**manifest, "version": VERSION, "vu": latest}, indent=2) + "\n", encoding="utf-8")

    print(f"\nTests automatiques : {merged['test_command'] or ('par dossier' if merged['tests'] else 'DESACTIVES')} ({note})")
    for group in merged["tests"]:
        print(f"  {', '.join(group['paths']) or '(racine)'} -> {group['command']}")
    for group in merged.get("tests_to_fix") or []:
        print(f"  A REGLER {', '.join(group['paths']) or '(racine)'} : {group['command']} : {group.get('why') or 'ne passe pas'}. L'agent le signalera.")
    if not merged["test_command"] and not merged["tests"]:
        print(f"  A remplir a la main dans {CONFIG.as_posix()} (test_command ou tests).")
    if compare:
        print("Fichiers a fusionner a la main : " + ", ".join(p.name for p in compare))
    if refused:
        print("Laisses de cote, car vous les aviez supprimes : " + ", ".join(refused) + ". Pour les remettre : --remettre.")
    for key in sorted(set(known) - set(manifest) - {"vu", "version", "fenetre"}):  # files of an older version of the kit
        left = Path.home() / ".agents/model-routers/eco.model-router.yaml" if key == "router" else project / key
        if left.is_file() and known[key] == sha(content(left)):
            left.unlink()
            print(f"retire       {left} (ancienne version)")
        elif left.is_file() and known[key]:
            print(f"GARDE        {left} : vous l'aviez modifie, et il ne sert plus. A supprimer a la main si vous n'en voulez plus.")
    for old in sorted((project / ".github/agents").glob("mcp-*.agent.md")):
        name = old.name[4:-9]
        if "Your caller pays" not in old.read_text(encoding="utf-8-sig", errors="replace"):
            continue  # an agent of this version, for a server with a login page
        print(f"A remplacer  {old.name} : ce sous-agent coute plus que le terminal. python .github/eco/mcp_econome.py brancher {name} --outils ..., puis le supprimer (MCP.md).")
    if "--perso" in options:
        private(project, [k for k in manifest if k not in ("router", "fenetre")] + [CONFIG.as_posix(), MANIFEST.as_posix(), ".github/eco/temoins.json"])
    print("\nEssai du controle final sur un petit projet jetable :")
    works = check(project)
    active = merged["test_command"] or merged["tests"]
    print("\nCe que Copilot pourra faire sur ce PC, en plus :")
    for ok, what, advice in computer(project):
        print(f"  {'oui' if ok else 'pas encore'} : {what}" + ("" if ok else f"\n      -> {advice}"))
    print("\nCONTROLE FINAL : " + ("ACTIF, vos tests seront lances a la fin de chaque tache." if works and active else "INACTIF. " + ("Voir l'echec ci-dessus." if not works else f"Ecrire la commande de vos tests dans test_command, dans {CONFIG.as_posix()}.")))
    print(f"""
Installe : version {VERSION}. Ensuite, dans VS Code :
  1. Ouvrir la racine de ce projet et l'approuver.
  2. Nouveau chat : cible Copilot (pas Local), agent Eco, modele rapide (Haiku).
  3. Taper /carte-projet une fois.
Un doute ? python installer.py CHEMIN_DU_PROJET --check""")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    main()
