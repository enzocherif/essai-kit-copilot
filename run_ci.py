"""Runs on GitHub. For each patches/<name>.patch (name = <task>-<label>): base + patch, build, visible tests, then hidden tests of check/<task>/."""
import pathlib, shutil, subprocess, sys, xml.etree.ElementTree as ET
H = pathlib.Path(__file__).resolve().parent
def sh(cmd, cwd):
    try: d = subprocess.run(cmd, cwd=cwd, shell=True, capture_output=True, text=True, timeout=400)
    except subprocess.TimeoutExpired: return 1, "TIMEOUT"
    return d.returncode, d.stdout + d.stderr
def tests(w, label):
    for old in w.rglob("*.trx"): old.unlink()
    code, out = sh('dotnet test --nologo -v q --logger "trx"', w)
    rows = []
    for t in w.rglob("*.trx"):
        for r in ET.parse(t).getroot().iter("{http://microsoft.com/schemas/VisualStudio/TeamTest/2010}UnitTestResult"):
            m = r.find(".//{*}Message"); rows.append((r.get("testName"), r.get("outcome"), (m.text or "").replace("\n", " | ")[:300] if m is not None else ""))
    if not rows: print(f"  {label}: NO TEST RAN\n" + "\n".join(sorted({l.strip()[:300] for l in out.splitlines() if "error" in l.lower() or "TIMEOUT" in l})[:15])); return
    ok = sum(r[1] == "Passed" for r in rows); print(f"  {label}: {ok}/{len(rows)}" + ("" if code == 0 else " (exit %s)" % code))
    for n, o, m in sorted(rows):
        if o != "Passed": print(f"    KO {n}: {m}")
for p in sorted((H / "patches").glob("*.patch")):
    print(f"=== {p.stem}", flush=True); task = p.stem.split("-")[0]
    w = H / "work" / p.stem; shutil.copytree(H / "base", w); sh("git init -q && git add -A && git -c user.name=a -c user.email=a@b.c commit -qm x", w)
    if p.stat().st_size:
        c, o = sh(f'git apply --whitespace=nowarn "{p}"', w)
        if c: print("  PATCH FAILS", o[:500]); continue
    c, o = sh("dotnet build --nologo -v q", w)
    if c: print("  BUILD FAILS\n    " + "\n    ".join(sorted({l.strip()[:300] for l in o.splitlines() if "error" in l})[:20])); continue
    tests(w, "visible"); d = H / "check" / task
    if d.is_dir():
        shutil.copytree(d, w, dirs_exist_ok=True); tests(w, "HIDDEN")
    shutil.rmtree(w, ignore_errors=True); sys.stdout.flush()
