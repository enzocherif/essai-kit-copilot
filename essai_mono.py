"""Essai du kit sur un projet .NET + Flask + JavaScript, avec les vrais outils. Fait pour la machine Windows de GitHub."""
import json, os, shutil, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
P = HERE / "travail" / "mono é"
HOME = HERE / "travail" / "maison2"
bad = []


def run(command, cwd=P, data=None, limit=600):
    env = {**os.environ, "HOME": str(HOME), "USERPROFILE": str(HOME), "NUGET_PACKAGES": str(HERE / "travail" / "nuget"), "DOTNET_CLI_HOME": str(HOME)}
    done = subprocess.run(command, cwd=cwd, input=data, capture_output=True, timeout=limit, env=env, shell=isinstance(command, str))
    return done.returncode, (done.stdout + done.stderr).decode("utf-8", "replace")


def check(name, ok, detail=""):
    print(("OK    " if ok else "ECHEC ") + name + ("" if ok else "\n" + str(detail)[-2500:]), flush=True)
    bad.extend([] if ok else [name])


def write(name, text):
    (P / name).parent.mkdir(parents=True, exist_ok=True)
    (P / name).write_text(text, encoding="utf-8")


P.mkdir(parents=True)
HOME.mkdir(parents=True, exist_ok=True)
for command in ("dotnet new classlib -n Metier -o src/Metier", "dotnet new xunit -n Metier.Tests -o tests/Metier.Tests",
                "dotnet add tests/Metier.Tests reference src/Metier"):
    code, text = run(command)
    check(command, code == 0, text)
write("src/Metier/Calcul.cs", "namespace Metier;\npublic static class Calcul { public static int Double(int x) => x * 2; }\n")
write("tests/Metier.Tests/CalculTests.cs", "using Metier;\nusing Xunit;\npublic class CalculTests { [Fact] public void Double_vaut_quatre() => Assert.Equal(4, Calcul.Double(2)); }\n")
write("portail/requirements.txt", "flask\n")
write("portail/app.py", "from flask import Flask\n\napp = Flask(__name__)\n\n\n@app.get('/')\ndef accueil():\n    return 'bonjour'\n")
write("portail/tests/test_app.py", "from app import app\n\n\ndef test_accueil():\n    assert app.test_client().get('/').data == b'bonjour'\n")
write("portail/conftest.py", "")
write("web/package.json", '{"name": "web", "version": "1.0.0", "scripts": {"test": "node --test"}}')
write("web/total.js", "exports.total = (a) => a.reduce((x, y) => x + y, 0);\n")
write("web/total.test.js", "const test = require('node:test'); const assert = require('node:assert');\ntest('total', () => assert.equal(require('./total').total([1, 2]), 3));\n")
write(".gitignore", "bin/\nobj/\n__pycache__/\n")
G = ["git", "-c", "user.name=essai", "-c", "user.email=essai@example.com"]
run(["git", "init", "-q"]); run([*G, "add", "-A"]); run([*G, "commit", "-qm", "depart"])
code, text = run([sys.executable, str(HERE / "kit/2-complet/installer.py"), str(P)])
print(text)
config = json.loads((P / ".github/eco/config.json").read_text(encoding="utf-8"))
check("trois parties trouvees", len(config["tests"]) == 3, config["tests"])
config["review_sample_percent"] = 0
write(".github/eco/config.json", json.dumps(config))
run([*G, "add", "-A"]); run([*G, "commit", "-qm", "kit"])
hooks = json.loads((P / ".github/hooks/eco.json").read_text(encoding="utf-8"))["hooks"]


def hook(event, **extra):
    shell = [shutil.which("powershell"), "-NoProfile", "-Command"] if sys.platform == "win32" else ["bash", "-c"]
    data = json.dumps({"sessionId": "mono", "cwd": str(P), **extra}).encode()
    done = subprocess.run(shell + [hooks[event][0]["powershell" if sys.platform == "win32" else "bash"]], cwd=P, input=data, capture_output=True,
                          env={**os.environ, "HOME": str(HOME), "USERPROFILE": str(HOME), "NUGET_PACKAGES": str(HERE / "travail" / "nuget"), "DOTNET_CLI_HOME": str(HOME)})
    out = done.stdout.decode("utf-8", "replace").strip()
    return json.loads(out or "{}"), out + done.stderr.decode("utf-8", "replace")


def edit(name, text):
    hook("preToolUse", toolName="edit", toolArgs={"path": name})
    write(name, text)


def stop(again):
    begin = time.time()
    answer, raw = hook("agentStop", stop_hook_active=again)
    print(f"      fin de tour : {time.time() - begin:.0f} s")
    return answer.get("reason", ""), raw


hook("sessionStart")
edit("src/Metier/Calcul.cs", "namespace Metier;\npublic static class Calcul { public static int Double(int x) => x * 3; }\n")
reason, raw = stop(False)
check("erreur C# reperee par les tests C# seuls", "dotnet test" in reason and "Double_vaut_quatre" in reason and "Expected" in reason and "npm" not in reason and "pytest" not in reason, raw)
print("\n".join("      | " + x[:200] for x in reason.splitlines()[:25]))
edit("src/Metier/Calcul.cs", "namespace Metier;\npublic static class Calcul { public static int Double(int x) => Inconnu(x); }\n")
reason, raw = stop(True)
check("erreur de compilation C# expliquee", "CS0103" in reason, raw)
edit("src/Metier/Calcul.cs", "namespace Metier;\npublic static class Calcul { public static int Double(int x) => x + x; }\n")
check("C# corrige", stop(True)[0] == "")
edit("web/total.js", "exports.total = () => 0;\n")
reason, raw = stop(False)
check("erreur JavaScript reperee par npm seul", "npm" in reason and "dotnet" not in reason, raw)
edit("web/total.js", "exports.total = (a) => a.reduce((x, y) => x + y, 0); //\n")
edit("portail/app.py", "from flask import Flask\n\napp = Flask(__name__)\n")
reason, raw = stop(True)
check("erreur Flask reperee par pytest seul", "pytest" in reason and "npm" not in reason and "dotnet" not in reason, raw)
answer, raw = hook("preToolUse", toolName="powershell", toolArgs={"command": "az group delete -n production --yes"})
check("suppression Azure refusee", answer.get("permissionDecision") == "deny", raw)
print("MONO TERMINE :", "tout est bon" if not bad else f"{len(bad)} echec(s)")
sys.exit(bool(bad))
