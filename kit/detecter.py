"""Trouve comment lancer les tests d'un projet, d'apres ses fichiers. Ne lance rien : c'est installer.py qui essaie.

Python, JavaScript, .NET, Java et Kotlin (Maven, Gradle), Go, Rust, C et C++ (CMake), PHP, Ruby, Swift, Dart, et « make test » pour le reste.
Pour ajouter un langage : une fonction qui donne des groupes {"paths": [dossiers], "command": commande}, puis son nom dans KINDS.
"""
import itertools
import json
import posixpath
import re
import shutil
import subprocess
import sys

WINDOWS = sys.platform == "win32"
FOREIGN = {"deps", "external", "externals", "extern", "3rdparty", "third-party", "thirdparty", "Pods", "Carthage"}  # le code des autres : leurs tests ne sont pas les votres


def python_command():
    """What starts Python on this PC. On Windows, `python` can be a shortcut to the Store that starts nothing."""
    if sys.platform != "win32":
        return "python3"
    for name, command in (("python", "python"), ("py", "py -3"), ("python3", "python3")):
        path = shutil.which(name)
        if path and "WindowsApps" not in path:
            return command
    return "python"


def tracked(project):
    """Project files as posix paths, without build output or installed packages."""
    done = subprocess.run(["git", "-C", str(project), "-c", "core.quotepath=off", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                          capture_output=True)
    skip = {"node_modules", "target", "vendor", "third_party", "bin", "obj", ".venv", "venv", "site-packages", "dist", ".git", ".github"}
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
        if "BenchmarkDotNet" in text:  # des mesures de vitesse, pas des tests
            continue
        if re.search(r"Microsoft\.NET\.Test\.Sdk|MSTest\.Sdk|<IsTestProject>\s*true|\"(?:xunit|nunit)[\w.]*\"", text, re.I):
            yield {"paths": sorted({folder_of(n) for n in used(name, {name})}), "command": f'dotnet test "{name}" --nologo -v m'}


def python_groups(project, files):
    """One group per Python project that has tests."""
    marks = {"pytest.ini", "pyproject.toml", "setup.cfg", "setup.py", "tox.ini", "conftest.py", "manage.py"}
    roots = {folder_of(n) for n in files if n.rpartition("/")[2] in marks or re.match(r"requirements.*\.txt$", n.rpartition("/")[2])}
    roots = {re.sub(r"(^|/)tests?$", "", x) for x in roots}  # a conftest.py inside tests/ belongs to the folder above
    found = {}
    django = {folder_of(n) for n in named(files, "manage.py") if "DJANGO_SETTINGS_MODULE" in text_of(project, n)}
    settings = lambda root: any("DJANGO_SETTINGS_MODULE" in text_of(project, posixpath.join(root, n)) for n in ("pytest.ini", "pyproject.toml", "setup.cfg", "tox.ini", "conftest.py"))
    django = {x for x in django if not settings(x)}  # avec ce reglage, pytest sait deja lancer Django
    for name in files:
        if re.match(r"(?:test_.*|.*_test)\.py$", name.rpartition("/")[2]) or name.rpartition("/")[2] == "tests.py" and any(under(x, [name]) for x in django):
            above = [x for x in roots if not x or name.startswith(x + "/")]
            top = max(above, key=len) if above else re.sub(r"(^|/)tests?(?:/.*)?$", "", folder_of(name))
            found.setdefault(top, name)
    for root in found:
        base, up = project / root, "../" * len([x for x in root.split("/") if x])
        python = python_command()
        for where, prefix in ((base, ""), (project, up)):
            for folder in (".venv", "venv"):
                for exe in ("Scripts/python.exe", "bin/python"):
                    if not python.startswith('"') and (where / folder / exe).exists():
                        python = '"' + (prefix + folder + "/" + exe).replace("/", "\\" if sys.platform == "win32" else "/") + '"'
        if root in django:
            yield {"paths": [root], "command": go_to(root, f"{python} manage.py test --noinput")}
            continue
        group = {"paths": [root], "command": go_to(root, f"{python} -m pytest -q --tb=short --maxfail=3")}
        if any("unittest" in text_of(project, n) for n in under(root, files) if re.match(r"(?:test_.*|.*_test)\.py$", n.rpartition("/")[2])):
            folder = next((f for f in ("tests", "test") if (base / f).is_dir()), "")
            group["else"] = go_to(root, f"{python} -m unittest discover -q" + (f" -s {folder}" + (" -t ." if (base / folder / "__init__.py").exists() else "") if folder else ""))
        yield group


def node_groups(project, files):
    for name in files:
        if name.rpartition("/")[2] == "package.json":
            try:
                scripts = json.loads((project / name).read_text(encoding="utf-8-sig"))["scripts"]
            except (OSError, ValueError, KeyError, TypeError):
                continue
            if isinstance(scripts, dict) and isinstance(scripts.get("test"), str) and scripts["test"] and "no test specified" not in scripts["test"]:
                root = folder_of(name)
                yield {"paths": [root], "command": f'npm --prefix "{root}" test --silent' if root else "npm test --silent"}


def text_of(project, name):
    try:
        return (project / name).read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return ""


def named(files, *names):
    return [n for n in files if n.rpartition("/")[2] in names]


def under(root, files):
    return [n for n in files if not root or n.startswith(root + "/")]


def tops(folders):
    """Les dossiers qui ne sont dans aucun autre de la liste : un projet a plusieurs modules se lance d'en haut."""
    folders = set(folders)
    return sorted(f for f in folders if not any(o != f and (not o or f.startswith(o + "/")) for o in folders))


def go_to(root, command):
    return f'cd "{root}" && {command}' if root else command


def java_groups(project, files):
    tested = [n for n in files if re.search(r"(^|/)src/\w*[tT]est\w*/.+\.(java|kt|kts|groovy|scala)$", n)]
    maven = tops(folder_of(n) for n in named(files, "pom.xml"))
    gradle = tops(folder_of(n) for n in named(files, "build.gradle", "build.gradle.kts", "settings.gradle", "settings.gradle.kts"))
    for roots, wrapper, tool, options in ((maven, "mvnw", "mvn", "-B -q test"), (gradle, "gradlew", "gradle", "test --console=plain")):
        for root in roots:
            if under(root, tested) and not (tool == "gradle" and root in maven):
                own = (project / root / wrapper).is_file()
                start = (wrapper + (".cmd" if tool == "mvn" else ".bat") if WINDOWS else "sh " + wrapper) if own else tool
                yield {"paths": [root], "command": go_to(root, f"{start} {options}"), "tool": "java" if own else tool}


def go_groups(project, files):
    for name in named(files, "go.mod"):
        root = folder_of(name)
        if any(n.endswith("_test.go") for n in under(root, files)):
            yield {"paths": [root], "command": go_to(root, "go test ./..."), "tool": "go"}


def rust_groups(project, files):
    crates = {folder_of(n): text_of(project, n) for n in named(files, "Cargo.toml")}
    shared = tops(f for f, text in crates.items() if re.search(r"^\s*\[workspace\]", text, re.M))
    alone = [f for f in crates if not any(not w or f == w or f.startswith(w + "/") for w in shared)]
    for root in shared + alone:
        if any(re.search(r"#\[(?:\w+::)*test\b", text_of(project, n)) for n in under(root, files) if n.endswith(".rs")):
            yield {"paths": [root], "command": go_to(root, "cargo test -q" + (" --workspace" if root in shared else "")), "tool": "cargo"}


def cmake_groups(project, files):
    """Le dossier de construction deja prepare s'il y en a un, sinon un dossier dans .git : rien n'apparait dans le projet."""
    done = subprocess.run(["git", "-C", str(project), "rev-parse", "--git-dir"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    hidden = done.stdout.strip().replace("\\", "/") or ".git"  # dans un worktree ou un sous-module, .git n'est pas un dossier
    for root in tops(folder_of(n) for n in named(files, "CMakeLists.txt")):
        if not any(re.search(r"\b(?:add_test|gtest_discover_tests|catch_discover_tests|gtest_add_tests|doctest_discover_tests)\s*\(", text_of(project, n), re.I)
                   for n in under(root, named(files, "CMakeLists.txt")) + [n for n in under(root, files) if n.endswith(".cmake")]):
            continue
        base = project / root
        ready = sorted((c.parent for g in ("*/CMakeCache.txt", "out/build/*/CMakeCache.txt", "build/*/CMakeCache.txt") for c in base.glob(g)), key=lambda p: -p.stat().st_mtime)
        where = ready[0].relative_to(project).as_posix() if ready else hidden + "/eco-build" + ("-" + re.sub(r"\W+", "-", root) if root else "")
        steps = [] if ready else [f'cmake -S "{root or "."}" -B "{where}"']
        steps += [f'cmake --build "{where}" --config Debug --parallel 4', f'ctest --test-dir "{where}" -C Debug --no-tests=error --output-on-failure']
        yield {"paths": [root], "command": " && ".join(steps), "tool": "cmake"}


def php_groups(project, files):
    for root in tops(folder_of(n) for n in named(files, "composer.json")):
        try:
            scripts = json.loads(text_of(project, posixpath.join(root, "composer.json"))).get("scripts") or {}
        except (ValueError, AttributeError):
            scripts = {}
        if isinstance(scripts, dict) and scripts.get("test"):
            yield {"paths": [root], "command": go_to(root, "composer test"), "tool": "composer"}
        elif any(folder_of(n) == root for n in named(files, "phpunit.xml", "phpunit.xml.dist", "phpunit.dist.xml")):
            yield {"paths": [root], "command": go_to(root, "php vendor/bin/phpunit"), "tool": "php"}


def ruby_groups(project, files):
    for root in tops(folder_of(n) for n in named(files, "Gemfile")):
        mine = [n[len(root) + 1 if root else 0:] for n in under(root, files)]
        if any(re.match(r"spec/.*_spec\.rb$", n) for n in mine):
            yield {"paths": [root], "command": go_to(root, "bundle exec rspec --no-color"), "tool": "bundle"}
        elif "Rakefile" in mine and any(re.match(r"test/(?:.*/)?(?:\w+_test|test_\w+)\.rb$", n) for n in mine):
            yield {"paths": [root], "command": go_to(root, "bundle exec rake test"), "tool": "bundle"}


def other_groups(project, files):
    for root in tops(folder_of(n) for n in named(files, "Package.swift")):
        if any("/Tests/" in "/" + n for n in under(root, files)):
            yield {"paths": [root], "command": go_to(root, "swift test"), "tool": "swift"}
    for name in named(files, "pubspec.yaml"):
        root = folder_of(name)
        if any(n.endswith("_test.dart") for n in under(root, files)):
            tool = "flutter" if re.search(r"^\s+sdk:\s*flutter", text_of(project, name), re.M) else "dart"
            yield {"paths": [root], "command": go_to(root, f"{tool} test"), "tool": tool}


def make_groups(project, files, known):
    """En dernier : un Makefile appelle souvent un des outils ci-dessus."""
    found = {}
    for name in named(files, "Makefile", "makefile", "GNUmakefile"):
        target = re.search(r"^(?:[\w.-]+[ \t]+)*(test|tests|check)(?:[ \t]+[\w.-]+)*[ \t]*:(?!=)", text_of(project, name), re.M)
        if target:
            found[folder_of(name)] = target[1]
    for root in tops(found):
        if not any(root == p or not p or p.startswith(root + "/") or not root for g in known for p in g["paths"]):
            yield {"paths": [root], "command": go_to(root, f"make {found[root]}"), "tool": "make"}


KINDS = (python_groups, node_groups, dotnet_groups, java_groups, go_groups, rust_groups, cmake_groups, php_groups, ruby_groups, other_groups)


def all_groups(project):
    """Un groupe de chaque langage a tour de role, pour que le temps d'essai serve a tous."""
    files = [n for n in tracked(project) if not FOREIGN & set(n.split("/")[:-1])]
    kinds = [list(k(project, files)) for k in KINDS]
    groups = [g for row in itertools.zip_longest(*kinds) for g in row if g]
    return groups + list(make_groups(project, files, groups))
