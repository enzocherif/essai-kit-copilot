import json, os, shutil, subprocess, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import faux_modele as F
ROOT = Path(__file__).resolve().parent.parent
copilot = shutil.which("copilot")
run = lambda *a, **k: subprocess.run([copilot, *a], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180, **k)
print(run("--version").stdout)
if "aide" in sys.argv:
    for t in ("providers-env",): print(run("help", t).stdout[:9000])
    print(run("--help").stdout[:9000])
project = Path(tempfile.mkdtemp()) / "p"; project.mkdir()
(project / "calc.py").write_text("def f():\n    return 1\n")
g = lambda *a: subprocess.run(["git", "-C", str(project), "-c", "user.name=e", "-c", "user.email=e@e", *a], capture_output=True)
g("init", "-q"); g("add", "."); g("commit", "-qm", "x")
def trial(name, *args, answers=()):
    def answer(request, n): return answers[n] if n < len(answers) else {"text": "Fini."}
    s = F.Server(answer)
    env = {**os.environ, "COPILOT_PROVIDER_BASE_URL": s.url, "COPILOT_MODEL": "gpt-5", "COPILOT_OFFLINE": "true", "HOME": str(project.parent), "USERPROFILE": str(project.parent)}
    r = run(*args, "-p", "Dans calc.py, fais que f renvoie 2.", "--allow-all-tools", cwd=project, env=env)
    print(f"\n=== {name} code={r.returncode} appels={len(s.calls)}\n{r.stdout[-900:]}\n{r.stderr[-900:]}")
    for c in s.calls:
        q = c["request"]; tools = q.get("tools") or []
        print(c["path"], sorted(q), "outils", len(tools), "car.outils", len(json.dumps(tools)), "messages", [(m["role"], len(json.dumps(m))) for m in q.get("messages", q.get("input", []))])
        print("   ", [(t.get("function") or t).get("name") for t in tools])
    if s.calls:
        for t in s.calls[0]["request"].get("tools") or []:
            f = t.get("function") or t
            if f.get("name") in ("view", "edit", "bash", "powershell", "task", "apply_patch", "create", "grep", "rg", "glob"): print("   ", f["name"], json.dumps(f.get("parameters", {}).get("properties", {}))[:700])
    s.shutdown()
trial("normal")
print(subprocess.run([sys.executable, str(ROOT / "kit/installer.py"), str(project)], capture_output=True, text=True, errors="replace", timeout=200).stdout[-600:]); g("add", "."); g("commit", "-qm", "kit")
trial("eco", "--agent", "eco")
for p in (project.parent / ".copilot").rglob("*"):
    if p.is_file(): print(p.relative_to(project.parent), p.stat().st_size)
