"""Installe ou met a jour le kit dans un projet git.

  python installer.py CHEMIN_DU_PROJET             installe
  python installer.py CHEMIN_DU_PROJET --dry-run   montre ce qui serait fait
  python installer.py CHEMIN_DU_PROJET --check     verifie que les controles repondent sur ce PC

Aucun fichier modifie par vous n'est ecrase : la version du kit est posee a cote, en *.eco-new.
"""
import hashlib
import itertools
import json
import posixpath
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE / ".github" / "eco"))
from eco import execute  # noqa: E402
MANIFEST = Path(".github/eco/manifest.json")
CONFIG = Path(".github/eco/config.json")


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


def tracked(project):
    """Project files as posix paths, without build output or installed packages."""
    done = subprocess.run(["git", "-C", str(project), "-c", "core.quotepath=off", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                          capture_output=True)
    skip = {"node_modules", "bin", "obj", ".venv", "venv", "site-packages", "dist", ".git", ".github"}
    names = done.stdout.decode("utf-8", "replace").split("\0")
    return [n for n in names if n and not skip & set(n.split("/")[:-1]) and (project / n).is_file()]


def folder_of(name):
    return name.rpartition("/")[0]


def dotnet_groups(project, files):
    """One group per .NET test project: its folder and those of the projects it uses, directly or not."""
    projects = {n: (project / n).read_text(encoding="utf-8-sig", errors="replace") for n in files if n.endswith(("csproj", "fsproj", "vbproj"))}

    def used(name, seen):
        for ref in re.findall(r"<ProjectReference\b[^>]*?Include\s*=\s*\"([^\"]+)\"", projects.get(name, "")):
            path = posixpath.normpath(posixpath.join(folder_of(name), ref.replace("\\", "/")))
            if path not in seen:
                seen.add(path)
                used(path, seen)
        return seen

    for name, text in projects.items():
        if re.search(r"Microsoft\.NET\.Test\.Sdk|MSTest\.Sdk|<IsTestProject>\s*true|\"(?:xunit|nunit)[\w.]*\"", text, re.I):
            yield {"paths": sorted({folder_of(n) for n in used(name, {name})}), "command": f'dotnet test "{name}" --nologo -v m'}


def python_groups(project, files):
    """One group per Python project that has tests."""
    marks = {"pytest.ini", "pyproject.toml", "setup.cfg", "setup.py", "tox.ini", "conftest.py", "manage.py"}
    roots = {folder_of(n) for n in files if n.rpartition("/")[2] in marks or re.match(r"requirements.*\.txt$", n.rpartition("/")[2])}
    roots = {re.sub(r"(^|/)tests?$", "", x) for x in roots}  # a conftest.py inside tests/ belongs to the folder above
    found = {}
    for name in files:
        if re.match(r"(?:test_.*|.*_test)\.py$", name.rpartition("/")[2]):
            above = [x for x in roots if not x or name.startswith(x + "/")]
            top = max(above, key=len) if above else re.sub(r"(^|/)tests?(?:/.*)?$", "", folder_of(name))
            found.setdefault(top, name)
    for root in found:
        base, up = project / root, "../" * len([x for x in root.split("/") if x])
        python = "python" if sys.platform == "win32" else "python3"
        for where, prefix in ((base, ""), (project, up)):
            for folder in (".venv", "venv"):
                for exe in ("Scripts/python.exe", "bin/python"):
                    if python in ("python", "python3") and (where / folder / exe).exists():
                        python = '"' + (prefix + folder + "/" + exe).replace("/", "\\" if sys.platform == "win32" else "/") + '"'
        yield {"paths": [root], "command": (f'cd "{root}" && ' if root else "") + f"{python} -m pytest -q --tb=short --maxfail=3"}


def node_groups(project, files):
    for name in files:
        if name.rpartition("/")[2] == "package.json":
            try:
                scripts = json.loads((project / name).read_text(encoding="utf-8-sig"))["scripts"]
            except (OSError, ValueError, KeyError, TypeError):
                continue
            if isinstance(scripts, dict) and scripts.get("test") and "no test specified" not in scripts["test"]:
                root = folder_of(name)
                yield {"paths": [root], "command": f'npm --prefix "{root}" test --silent' if root else "npm test --silent"}


def find_tests(project):
    """Return (general command, working groups, groups to fix by hand, note). A command is kept only if it passes right now."""
    files = tracked(project)
    kinds = [list(k(project, files)) for k in (python_groups, node_groups, dotnet_groups)]
    groups = [g for row in itertools.zip_longest(*kinds) for g in row if g]  # one of each language in turn
    kept, refused, end = [], [], time.time() + 1200
    for group in groups:
        command = group["command"]
        if time.time() > end:
            refused.append(group)
            continue
        print(f"Essai de : {command}", flush=True)
        begin = time.time()
        code = execute(command, project, 270)[0]
        print(f"    {'reussi' if code == 0 else 'trop long' if code is None else 'ECHOUE, non retenu'} en {time.time() - begin:.0f} s")
        (kept if code == 0 else refused).append(group)
    note = f"{len(kept)} retenue(s)" + (f", {len(refused)} a regler a la main" if refused else "") if groups else "aucun test trouve"
    if len(kept) == 1 and kept[0]["paths"] == [""] and not refused:
        return kept[0]["command"], [], [], "les tests passent"
    return "", kept, refused, note


def check(project):
    """Run the real hook commands, in the shell Copilot uses, with harmless simulated events."""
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
        for label, tool, args, denied in (
            ("commande dangereuse refusee", "powershell", {"command": "git reset --hard"}, True),
            ("accents compris", "powershell", {"command": "echo '\u00e9\u201d'; git reset --hard"}, True),
            ("commande normale acceptee", "powershell", {"command": "git status"}, False),
            ("fichier .env protege", "edit", {"path": ".env"}, True),
        ):
            event = json.dumps({"sessionId": "eco-check", "cwd": tempfile.gettempdir(), "toolName": tool, "toolArgs": args}, ensure_ascii=False)
            try:
                done = subprocess.run(prefix + [hooks["preToolUse"][0][key]], input=event.encode("utf-8"), cwd=project,
                                      capture_output=True, timeout=60)
                answer = json.loads(done.stdout.decode("utf-8-sig", "replace").strip() or "null")
                ok = done.returncode == 0 and isinstance(answer, dict) and (answer.get("permissionDecision") == "deny") == denied
                detail = "" if ok else f"\n    sortie : {done.stdout[:300]!r}\n    erreur : {done.stderr[:500]!r}"
            except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
                ok, detail = False, f"\n    {type(exc).__name__}: {exc}"
            good &= ok
            print(f"{'OK   ' if ok else 'ECHEC'} [{name}] {label}{detail}")
    print("Les controles repondent sur ce PC. Reste a verifier que Copilot les appelle : voir LISEZMOI.md."
          if good else "Les controles ne marchent PAS sur ce PC. Copiez ce texte pour obtenir de l'aide.")
    return good


def main():
    args = [a for a in sys.argv[1:] if a not in ("--dry-run", "--check")]
    dry = "--dry-run" in sys.argv
    if len(args) != 1 or not Path(args[0]).is_dir():
        sys.exit(__doc__)
    project = Path(args[0]).resolve()
    if "--check" in sys.argv:
        sys.exit(0 if check(project) else 1)
    if not (project / ".git").exists():
        sys.exit("Ce dossier n'est pas la racine d'un projet git. Rien n'a ete installe.")
    if not shutil.which("git"):
        sys.exit("Il manque `git` dans le PATH. Rien n'a ete installe.")

    # 1. Decide everything before writing anything.
    known = read_json(project / MANIFEST, {})
    config = read_json(project / CONFIG, {})
    pairs = [(s, project / s.relative_to(HERE), s.relative_to(HERE).as_posix())
             for s in sorted((HERE / ".github").rglob("*")) if s.is_file() and "__pycache__" not in s.parts]
    router = HERE / "router" / "eco.model-router.yaml"
    pairs.append((router, Path.home() / ".agents" / "model-routers" / router.name, "router"))
    writes, manifest, compare, seen, latest = [], {}, [], known.get("vu", {}), {}
    for source, target, key in pairs:
        parent = next(p for p in target.parents if p.exists())
        if not parent.is_dir():
            sys.exit(f"{parent} est un fichier, pas un dossier. Rien n'a ete installe.")
        data = content(source)
        if key == CONFIG.as_posix():
            continue
        manifest[key] = latest[key] = sha(data)
        if not target.exists():
            writes.append((target, data, "ajoute"))
        elif content(target) == data:
            print(f"deja a jour  {target}")
        elif known.get(key) == sha(content(target)):
            writes.append((target, data, "mis a jour"))
        elif seen.get(key) == sha(data):
            manifest[key] = known.get(key, "")
            print(f"garde le votre  {target}")
        else:
            aside = target.with_name(target.name + ".eco-new")
            if aside.exists() and content(aside) != data:
                sys.exit(f"{aside} existe deja. Comparez-le et supprimez-le, puis relancez. Rien n'a ete installe.")
            manifest[key] = known.get(key, "")
            compare.append(aside)
            writes.append((aside, data, "A COMPARER"))
    merged = {**read_json(HERE / CONFIG, {}), **config}
    note = "deja configuree"
    if config and "tests" not in config:  # settings from a version before 4: add the new protections, keep the rest
        fresh = read_json(HERE / CONFIG, {})
        for key in ("protected_paths", "review_words"):
            if isinstance(config.get(key), list):
                merged[key] = config[key] + [x for x in fresh[key] if x not in config[key]]
        if config.get("test_command"):
            note += " ; pour des tests par partie, vider test_command dans config.json et relancer"
    if not merged.get("test_command") and not merged.get("tests"):
        if dry:
            note = "sera cherchee a l'installation"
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
    (project / MANIFEST).write_text(json.dumps({**manifest, "vu": latest}, indent=2) + "\n", encoding="utf-8")

    print(f"\nTests automatiques : {merged['test_command'] or ('par dossier' if merged['tests'] else 'DESACTIVES')} ({note})")
    for group in merged["tests"]:
        print(f"  {', '.join(group['paths']) or '(racine)'} -> {group['command']}")
    for group in merged.get("tests_to_fix") or []:
        print(f"  A REGLER {', '.join(group['paths']) or '(racine)'} : {group['command']} ne passe pas. L'agent le signalera.")
    if not merged["test_command"] and not merged["tests"]:
        print(f"  A remplir a la main dans {CONFIG.as_posix()} (test_command ou tests).")
    if compare:
        print("Fichiers a fusionner a la main : " + ", ".join(p.name for p in compare))
    old = [n for n in ("agents/explorer.agent.md", "agents/implementer.agent.md", "eco/guard.py", "eco/gate.py") if (project / ".github" / n).exists()]
    if old:
        print("Restes d'une ancienne version, a supprimer : " + ", ".join(old))
    print("\nVerification des controles :")
    check(project)
    print("\nDans VS Code : activer le reglage chat.copilot.modelRouter.enabled, puis choisir le routeur Eco.")
    print("Lancer /carte-projet une fois dans le chat pour ecrire la carte du projet. La suite est dans LISEZMOI.md.")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    main()
