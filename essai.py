"""Essaie le kit sur ce PC, dans un projet jetable. N'ecrit que dans ce dossier et le dossier temporaire."""
import json, os, platform, re, shutil, subprocess, sys, time, traceback, zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
KIT = HERE / "kit" / "2-complet"
WORK = HERE / "travail"
OUT = HERE / "resultat.txt"
WIN = sys.platform == "win32"
home = WORK / "maison"
log = open(OUT, "w", encoding="utf-8")
results = []


def say(text=""):
    print(text)
    log.write(str(text) + "\n")
    log.flush()


def check(name, ok, detail=""):
    results.append(bool(ok))
    say(f"{'OK   ' if ok else 'ECHEC'} {name}" + ("" if ok else f"\n      {detail}"))


def run(args, cwd=None, data=None, limit=300):
    env = {**os.environ, "HOME": str(home), "USERPROFILE": str(home), "PYTHONDONTWRITEBYTECODE": "1"}
    done = subprocess.run(args, cwd=cwd, input=data, capture_output=True, timeout=limit, env=env)
    return done.returncode, done.stdout.decode("utf-8", "replace"), done.stderr.decode("utf-8", "replace")


def git(project, *args):
    return run(["git", "-C", str(project), "-c", "user.name=essai", "-c", "user.email=essai@example.com", *args])


def main():
    say(f"{platform.platform()} | Python {sys.version.split()[0]} | {time.strftime('%Y-%m-%d %H:%M')}")
    for tool in ("git", "python", "py", "python3", "powershell", "pwsh", "code"):
        say(f"  {tool}: {'trouve' if shutil.which(tool) else 'absent'}" + (" (Microsoft Store)" if "WindowsApps" in (shutil.which(tool) or "") else ""))
    if not shutil.which("git"):
        return check("git est installe", False, "Il manque git.")
    archive = HERE / "contenu.zip"
    if archive.exists():
        for old in ("kit", "tests"):
            shutil.rmtree(HERE / old, ignore_errors=True)
        zipfile.ZipFile(archive).extractall(HERE)
    if WORK.exists():
        shutil.rmtree(WORK, onerror=lambda f, p, e: (os.chmod(p, 0o700), f(p)))
    home.mkdir(parents=True)
    project = WORK / "projet d'essai é"
    (project / "tests").mkdir(parents=True)
    (project / "calc.py").write_text("def f():\n    return 1\n", encoding="utf-8")
    (project / "verif.py").write_text("from calc import f\nassert f() == 1, 'f doit valoir 1'\nprint('ok')\n", encoding="utf-8")
    run(["git", "init", "-q", str(project)])
    git(project, "add", "-A")
    git(project, "commit", "-qm", "depart")

    say("\n--- Installation")
    code, out, err = run([sys.executable, str(KIT / "installer.py"), str(project)])
    say(out[-3500:] + (("\n[erreur] " + err[-1500:]) if err.strip() else ""))
    check("installation", code == 0 and "ECHEC" not in out and out.count("OK   ") >= 4, f"code {code}")
    config = project / ".github/eco/config.json"
    data = json.loads(config.read_text(encoding="utf-8"))
    data.update(tests=[], test_command=f'"{sys.executable}" verif.py', review_sample_percent=0)
    config.write_text(json.dumps(data), encoding="utf-8")
    git(project, "add", "-A")
    git(project, "commit", "-qm", "kit")

    hooks = json.loads((project / ".github/hooks/eco.json").read_text(encoding="utf-8"))["hooks"]
    names = [n for n in ("powershell", "pwsh") if shutil.which(n)] if WIN else ["bash"]
    for shell in names:
        say(f"\n--- Deroule complet avec {shell}")
        session, times = f"essai-{shell}-{time.time()}", []

        def hook(event, **extra):
            command = hooks[event][0]["powershell" if WIN else "bash"]
            prefix = [shutil.which(shell), "-NoProfile", "-Command"] if WIN else [shutil.which(shell), "-c"]
            payload = json.dumps({"sessionId": session, "cwd": str(project), **extra}, ensure_ascii=False).encode("utf-8")
            begin = time.time()
            code, out, err = run(prefix + [command], cwd=project, data=payload)
            times.append((event, time.time() - begin))
            try:
                answer = json.loads(out.strip())
            except ValueError:
                answer = {}
            hook.raw = f"code {code}, sortie {out[:400]!r}, erreur {err[:900]!r}"
            return answer if isinstance(answer, dict) and code == 0 else {}

        def edit(name, text):
            refused = hook("preToolUse", toolName="edit", toolArgs={"path": name}).get("permissionDecision") == "deny"
            if not refused:
                (project / name).write_text(text, encoding="utf-8")
            return refused

        try:
            hook("sessionStart")
            check("debut de session", "code 0" in hook.raw and "'{}" in hook.raw and "skipped" not in hook.raw, hook.raw)
            check("commande dangereuse refusee", hook("preToolUse", toolName="powershell", toolArgs={"command": "Remove-Item -Recurse -Force ."}).get("permissionDecision") == "deny", hook.raw)
            check("commande normale acceptee", hook("preToolUse", toolName="powershell", toolArgs={"command": "Get-ChildItem"}) == {}, hook.raw)
            check(".env protege", edit(".env", "X=1"), hook.raw)
            edit("calc.py", "def f():\n    return 25\n")
            reason = hook("agentStop", stop_hook_active=False).get("reason", "")
            check("test casse detecte", "f doit valoir 1" in reason, hook.raw)
            edit("calc.py", "def f():\n    return 1  # corrige\n")
            check("correction acceptee", hook("agentStop", stop_hook_active=True) == {} and "skipped" not in hook.raw, hook.raw)
            edit("login.py", "x = 'é'\n")
            check("relecture demandee sur login.py", "Verifier" in hook("agentStop", stop_hook_active=False).get("reason", ""), hook.raw)
            long = "\n".join(f"etape {i} module_{i * 7919 % 9973} terminee" for i in range(4000)).replace("etape 2000 ", "error: é introuvable ")
            answer = hook("postToolUse", toolName="powershell", toolArgs={"command": "npm test"}, toolResult={"resultType": "success", "textResultForLlm": long})
            short = answer.get("modifiedResult", {}).get("textResultForLlm", "")
            check("longue sortie raccourcie", 1000 < len(short) < 10000 and "é introuvable" in short, hook.raw)
            hook("subagentStop", agentName="Verifier", response="VERDICT: PASS")
            check("relecture enregistree", hook("agentStop", stop_hook_active=True) == {} and "skipped" not in hook.raw, hook.raw)
        except Exception:
            check("deroule sans erreur", False, traceback.format_exc()[-1500:])
        say("  durees : " + ", ".join(f"{e} {t:.1f} s" for e, t in times))
        git(project, "reset", "-q", "--hard")
        git(project, "clean", "-fdq")

    say("\n--- Journal")
    code, out, err = run([sys.executable, str(project / ".github/eco/eco.py"), "stats"])
    say(out + err[-600:])
    check("journal", code == 0 and "Verdict : accepte" in out and re.search(r"[1-9]\d*  Verdict : accepte", out), f"code {code}")

    say("\n--- Analyse des credits (rapport invente)")
    report = WORK / "rapport.csv"
    report.write_text("date;username;product;model;quantity;unit_type\n01/12/2026;a;copilot;Claude Haiku 5.5;12,5;ai-credits\n02/12/2026;b;copilot;Claude Opus 5.5;37,5;ai-credits\n", encoding="cp1252")
    code, out, err = run([sys.executable, str(HERE / "kit/3-pilote/credits.py"), str(report)])
    check("credits.py", code == 0 and "50 credits" in out and "75%" in out, (out + err)[-900:])

    say("\n--- Suite de tests du kit")
    if run([sys.executable, "-m", "pytest", "--version"])[0] != 0:
        say("pytest absent de ce Python : suite non lancee.")
        return
    code, out, err = run([sys.executable, "-m", "pytest", "-q", "--tb=short", "-p", "no:cacheprovider", "--basetemp", str(WORK / "pytest"), str(HERE / "tests")], limit=1500)
    say(out[-9000:] + err[-1000:])
    check("suite de tests", code == 0, f"code {code}")


try:
    main()
except Exception:
    check("essai complet", False, traceback.format_exc()[-2500:])
say(f"\nTERMINE : {sum(results)} controles bons sur {len(results)}")
log.close()
