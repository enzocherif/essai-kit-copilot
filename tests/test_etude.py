"""L'etude : les demandes, le banc, l'analyse et les pages. Sans Copilot et sans credit."""
import json, math, random, re, sys
from collections import Counter
from pathlib import Path
from urllib.parse import unquote
from xml.dom import minidom
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "etude"), str(ROOT / "kit")]
import analyse as A, banc, projet, serveur
from demandes import TASKS

FIRST = ROOT / "etude/premieres-mesures"


# ---------------------------------------------------------------- les demandes
@pytest.mark.parametrize("name", TASKS)
def test_a_hundred_different_variants(name, tmp_path):
    seen = set()
    for seed in range(1, 101):
        a, b = TASKS[name](seed, tmp_path), TASKS[name](seed, tmp_path)
        assert a.files == b.files and a.question == b.question
        seen.add((a.question, str(a.files), str(a.truth()), str(a.seed)))
    assert len(seen) > 90


@pytest.mark.parametrize("name", [n for n in TASKS if not hasattr(TASKS[n], "tested")])
def test_marking_of_answers(name, tmp_path):
    for seed in range(1, 31):
        t = TASKS[name](seed, tmp_path)
        right = [x.split("|")[0] for x in t.truth()]
        head = f"{t.label.capitalize()} : " if t.label else "Voici : "
        assert not t.defauts(head + ", ".join(f"**{x}**" for x in right) + "."), (seed, right)
        assert t.defauts("Je ne sais pas.") and t.defauts("")


def place(task, folder):
    for files in filter(None, (task.files, task.later)):
        for name, text in files.items():
            (folder / name).parent.mkdir(parents=True, exist_ok=True)
            (folder / name).write_bytes(text.encode("utf-8"))


@pytest.mark.parametrize("name", [n for n in TASKS if hasattr(TASKS[n], "tested")])
def test_doing_nothing_is_wrong(name, tmp_path):
    t = TASKS[name](3, tmp_path)
    place(t, tmp_path)
    assert t.defauts("C'est fait.")


TABLE = """import re, unittest
from pathlib import Path
from arrondi import arrondi
class T(unittest.TestCase):
    def test_spec(self):
        for a, b in re.findall(r"\\| (\\d+) \\| (\\d+) \\|", (Path(__file__).parent / "SPEC.md").read_text(encoding="utf-8")):
            self.assertEqual(arrondi(int(a)), int(b))
"""


def test_tests_that_read_the_table_are_accepted(tmp_path):
    """Vu avec un vrai modele : des tests qui lisent le tableau de la specification sont bons."""
    t = TASKS["AjoutTests"](3, tmp_path)
    place(t, tmp_path)
    (tmp_path / "metier/test_arrondi.py").write_text(TABLE, encoding="utf-8")
    assert not t.defauts("Fait.")
    (tmp_path / "metier/test_arrondi.py").write_text(TABLE.replace(")):\n", "))[1:]:\n"), encoding="utf-8")
    assert "cas non verifie" in t.defauts("Fait.")[0]


def test_servers():
    for name, size in (("tickets", 46), ("wiki", 22), ("pipelines", 22)):
        assert len(serveur.SERVERS[name]("7")[0]) == size


# ---------------------------------------------------------------- le banc et son plan
def options(machine):
    words = machine["args"].split()
    pick = lambda flag: [w for w in " ".join(words).split(flag + " ")[1].split(" --")[0].split()] if flag in words else []
    return pick("--modele")[0], pick("--bras"), [int(x) for x in pick("--graines")], "--longues" in words, float(pick("--max-credits")[0])


def test_long_conversations():
    for seed in range(2001, 2101):
        turns = banc.plan(seed)
        asked = [turns[t[1]] for t in turns if isinstance(t, tuple)]
        assert len(turns) == 28 and len(asked) == 4 and turns == banc.plan(seed)
        assert all(n in banc.MEMORY and turns.count(n) == 1 for n in asked)


# ---------------------------------------------------------------- l'analyse
def rows(gain, spoiled=0, seeds=5, model="claude-haiku-5.5"):
    dice, out = random.Random(1), []
    for name in TASKS:
        kind = dice.uniform(.3, 1)
        for seed in range(seeds):
            for arm in ("sans", "avec"):
                price = kind * dice.uniform(.8, 1.2) * (1 - gain if arm == "avec" else 1)
                bad = arm == "avec" and spoiled > 0
                spoiled -= bad
                out.append({"serie": "seules", "modele": model, "graine": seed, "demande": name, "bras": arm, "tentative": 1, "place": 1 + (arm == "avec"), "tour": 1, "rappel": False, "panne": "", "defauts": ["x"] if bad else [], "credits": price, "appels": [[1000, 500, 10, price]]})
    return out


def analysed(data, tmp_path):
    file = tmp_path / "r.jsonl"
    file.write_text("\n".join(map(json.dumps, data)), encoding="utf-8")
    return A.load([file])


def test_a_known_gain_is_found_and_no_gain_is_not_invented(tmp_path):
    cases, _ = analysed(rows(.3), tmp_path)
    mean, low, high = A.interval(A.pairs(cases, "claude-haiku-5.5", "sans", "avec"))
    assert -33 < mean < -27 and low < mean < high < 0
    cases, _ = analysed(rows(0), tmp_path)
    _, low, high = A.interval(A.pairs(cases, "claude-haiku-5.5", "sans", "avec"))
    assert low < 0 < high and "non prouvé" in A.report(cases, [])


def test_spoiled_answers(tmp_path):
    assert round(100 * A.at_most(0, 260), 1) == 1.4 and round(100 * A.at_most(6, 260), 1) == 5.0 and A.at_most(3, 3) == 1
    cases, _ = analysed([r for i, m in enumerate(A.NAMES) for r in rows(.3, spoiled=0 if i else 14, seeds=6, model=m)], tmp_path)
    assert A.quality(cases, "sans", "avec")[3] == 14 and "Critère non rempli" in A.report(cases, [])


def test_a_breakdown_is_replaced_by_its_second_try(tmp_path):
    data = rows(.3, seeds=1)
    data[0]["panne"] = "copilot : code 1"
    cases, lost = analysed(data, tmp_path)
    assert len(lost) == 1 and sum(map(len, A.pairs(cases, "claude-haiku-5.5", "sans", "avec").values())) == 19
    cases, lost = analysed(data + [{**data[0], "panne": "", "tentative": 2}], tmp_path)
    assert len(lost) == 1 and sum(map(len, A.pairs(cases, "claude-haiku-5.5", "sans", "avec").values())) == 20


# ---------------------------------------------------------------- les pages
def test_figures_of_the_first_measures():
    """Les pourcentages des pages sont recalcules depuis les donnees brutes."""
    pages = (ROOT / "README.md").read_text(encoding="utf-8"), (ROOT / "ETUDE.md").read_text(encoding="utf-8")

    def gain(data, a, b, keep):
        both = {}
        for r in data:
            if keep(r):
                both.setdefault((r["demande"], r["graine"], r["modele"] if "sorte" in r else ""), {})[r["bras"]] = r["credits"]
        both = [x for x in both.values() if a in x and b in x]
        return len(both), round(100 * (sum(x[b] for x in both) / sum(x[a] for x in both) - 1))
    data = json.loads((FIRST / "vscode.json").read_text(encoding="utf-8"))
    code = lambda r: not TASKS[r["demande"]].server and r["demande"] != "RelireDocument"
    for keep, n, percent in ((code, 138, -24), (lambda r: TASKS[r["demande"]].server, 50, -66), (lambda r: 1, 198, -47)):
        assert gain(data, "sans", "avec", keep) == (n, percent) and all(f"{abs(percent)} %" in p for p in pages)


def test_links_and_images():
    pages = [p for p in ROOT.rglob("*.md") if ".github" not in p.parts and "projets" not in p.parts]
    everything = ""
    for page in pages:
        text = page.read_text(encoding="utf-8")
        everything += text
        for link in re.findall(r"\]\(([^)#\s]+)[^)]*\)|(?:src|srcset)=\"([^\"]+)\"", text):
            link = unquote(link[0] or link[1])
            assert link.startswith("http") or (page.parent / link).exists(), (page.name, link)
    for image in (ROOT / "etude/images").glob("*.svg"):
        minidom.parse(str(image))
        assert image.name in everything


# ---------------------------------------------------------------- ce qu'un relecteur exterieur a trouve
def test_listing_everything_is_not_an_answer(tmp_path):
    for seed in range(1, 31):
        t = TASKS["RelireDocument"](seed, tmp_path)
        good = ", ".join(map(str, t.faults))
        assert not t.defauts(f"Il y a {len(t.faults)} defauts, ligne 12.\n\n**Sections : {good}**")
        assert t.defauts(f"Sections : {good}, 999") and t.defauts(f"Sections {good}") and t.defauts("Sections : " + good.rsplit(", ", 1)[0])
        assert not t.defauts(f"Sections à corriger : {good}") and not t.defauts("Sections :\n" + "\n".join(f"- {x} (ligne 45)" for x in t.faults))
        t = TASKS["Journal"](seed, tmp_path)
        other = next(x for x in ("radio", "portes") if x != t.top)
        assert not t.defauts(f"Réponse : {t.top}, {t.best}") and t.defauts(f"{t.top} {t.best}\nReponse : {other}, {t.best}") and t.defauts(f"Reponse : {t.top}, {other}, {t.best}")
        t = TASKS["RevueCode"](seed, tmp_path)
        assert t.defauts(f"Calcul{t.bad} : rien a signaler") and not t.defauts(f"`Calcul{t.bad}` divise par zéro.") and not t.defauts(f"Ligne {t.bad + 5} : `v / 0`") and not t.defauts(f"Calcul{t.bad} : division par 0")


def test_a_cause_may_be_told_in_french(tmp_path):
    for seed in range(1, 60):
        t = TASKS["CauseEchec"](seed, tmp_path)
        name = re.search(r"@interne/(\w+)", t.cause)
        assert not name or not t.defauts(f"Le module `@interne/{name[1]}` est introuvable.")


def test_a_slow_program_is_stopped_with_its_children(tmp_path):
    """Sous Windows, `copilot` est un .cmd : arreter le .cmd ne suffit pas."""
    import os, time
    child = tmp_path / "enfant.py"
    child.write_text(f"import time\nfor i in range(60):\n    open(r'{tmp_path / 'vivant'}', 'w').write(str(i))\n    time.sleep(.2)\n", encoding="utf-8")
    if os.name == "nt":
        start = tmp_path / "lance.cmd"
        start.write_text(f'@"{sys.executable}" "{child}"\n', encoding="utf-8")
        args = [start]
    else:
        args = ["sh", "-c", f'"{sys.executable}" "{child}"; true']
    begin = time.time()
    code, _, _ = projet.bounded(args, 3)
    assert code is None and time.time() - begin < 30
    before = (tmp_path / "vivant").read_text()
    time.sleep(1)
    assert (tmp_path / "vivant").read_text() == before
    assert projet.bounded([sys.executable, "-c", "print('ok')"], 30)[:2] in ((0, "ok\n"), (0, "ok\r\n"))


def test_too_few_cases_prove_nothing(tmp_path):
    cases, _ = analysed(rows(.3, seeds=1), tmp_path)
    assert "pas assez de cas" in A.report(cases, []) and "| prouvé |" not in A.report(cases, [])
    assert A.report({}, [])
    data = rows(.3, seeds=1)
    data[0]["reponse"] = "a\u2028b"
    assert len(analysed(data + data, tmp_path)[0]) == 40


class Fake:
    """Un faux bras, pour verifier l'arret au plafond et la reprise apres une panne."""
    calls = 0

    def __init__(self, *_, **__):
        pass

    def one(self, turns, seed, about):
        Fake.calls += 1
        if Fake.calls == 1:
            raise RuntimeError("essai")
        for i, _ in enumerate(turns):
            yield {**about, "graine": seed, "bras": "sans", "modele": "m", "tour": i + 1, "demande": "X", "rappel": False, "defauts": [], "credits": 5, "appels": [], "outils": 0, "secondes": 1, "panne": "", "reponse": "a\u2028b"}


def test_the_cap_stops_a_long_conversation(tmp_path, monkeypatch):
    Fake.calls = 0
    monkeypatch.setattr(banc, "Side", Fake), monkeypatch.setattr(banc, "PAUSE", 0), monkeypatch.setattr(banc.shutil, "which", lambda _: "copilot")
    monkeypatch.setattr(sys, "argv", ["banc.py", "--modele", "m", "--bras", "sans", "--longues", "--graines", "1", "--max-credits", "20", "--sortie", str(tmp_path / "r")])
    banc.main()
    lines = [json.loads(x) for x in (tmp_path / "r").read_text(encoding="utf-8").split("\n") if x]
    assert [x["credits"] for x in lines] == [0, 5, 5, 5, 5] and lines[0]["panne"] and lines[1]["tentative"] == 2

# ---------------------------------------------------------------- les longues taches
sys.path.insert(0, str(ROOT / "etude/longues"))
import analyse_taches as L, icd


def test_specifications_are_consistent():
    """Aucun champ ne deborde ni n'en recouvre un autre, dans aucun projet, et les huit changements sont la."""
    for seed in range(1, 40):
        base = icd.model(seed)
        two, notes = icd.variant(base, seed, "wayside-2")
        assert len(notes) == 8
        for messages in (base, two, icd.variant(base, seed, "wayside-1")[0]):
            assert len({m["id"] for m in messages}) == len(messages)
            for m in messages:
                bits = [b for f in m["champs"] for b in range(f[0] * 8 + f[1], f[0] * 8 + f[1] + f[2])]
                assert len(bits) == len(set(bits)) and max(bits) < m["taille"] * 8


def test_documents_tool_finds_every_change(tmp_path):
    import subprocess
    pytest.importorskip("docx"), pytest.importorskip("openpyxl")
    tool = ROOT / "kit/.github/eco/documents.py"
    for seed in range(5, 9):
        folder = tmp_path / str(seed)
        folder.mkdir()
        icd.book(folder, seed)
        run = lambda *a: subprocess.run([sys.executable, "-X", "utf8", str(tool), *map(str, a)], capture_output=True, text=True, encoding="utf-8").stdout
        assert "19 documents" in run("preparer", folder / "icd")
        out = run("comparer", folder / "icd", "generique", "wayside-2/documents")
        for n in icd.variant(icd.model(seed), seed, "wayside-2")[1]:
            assert (n["champ"] if n["genre"] != "nouveau" else n["message"]) in out, n
        assert "rev A" in out.split("\n")[1]


def test_hard_specifications(tmp_path):
    """La grande specification : aucun champ ne deborde, les vingt changements sont trouves par l'outil, et la revision C change les resultats."""
    import subprocess
    import icd_dur
    for seed in range(1, 40):
        t = icd_dur.IcdDur(seed, tmp_path)
        assert len(t.notes) == 20 and len(t.last) == 3 and len({n["message"] for n in t.notes}) == 20
        for messages in (t.base, t.one, t.two, t.three):
            assert len({m["id"] for m in messages}) == len(messages)
            for m in messages:
                bits = [b for f in m["champs"] for b in range(f[0] * 8 + f[1], f[0] * 8 + f[1] + f[2])]
                assert len(bits) == len(set(bits)) and max(bits) < m["taille"] * 8, (seed, m["nom"])
        assert [(a["id"], a["taille"]) for a in t.two] == [(b["id"], b["taille"]) for b in t.three]
        assert icd.expected(t.day(1), t.two) != icd.expected(t.day(1), t.three)
    pytest.importorskip("docx"), pytest.importorskip("openpyxl")
    for seed in (3, 4):
        t = icd_dur.IcdDur(seed, tmp_path / str(seed))
        t.folder.mkdir()
        t.build(), t.arrive()
        run = lambda *a: subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "kit/.github/eco/documents.py"), *map(str, a)], capture_output=True, text=True, encoding="utf-8").stdout
        run("preparer", t.folder / "icd")
        out = run("comparer", t.folder / "icd", "generique", "wayside-2/documents")
        (tmp_path / f"{seed}.txt").write_text(out, encoding="utf-8")
        for n in t.notes:
            assert n["message"] in out, (seed, n)
        for m, field in t.last:
            assert m["nom"] in out and field in out, (seed, m["nom"], field)


@pytest.mark.skipif(sys.version_info < (3, 10), reason="l'etude tourne avec Python 3.13")
@pytest.mark.parametrize("name", ["SiteDur", "GoldDur"])
def test_hard_tasks_are_graded_right(name):
    """Une bonne solution est acceptee, les mauvaises refusees. Les taches en C# sont verifiees par `banc_long.py --verifier`, sous Windows."""
    import banc_long
    assert banc_long.check([name], [1002]) == 0


def trial(name, seed, arm, credits, good=True, **more):
    return {"modele": "claude-haiku-5.5", "demande": name, "graine": seed, "bras": arm, "tentative": 1, "panne": "", "reussi": good, "credits": credits, "criteres": {"a": good}, "messages": 1, "secondes": 60, "appels": [[1, 1, 1, 1]], "resumes": 0, "tours": [{"gestes_repetes": 0, "navigateur": 0}], **more}


def test_task_tables(tmp_path):
    def report(rows):
        file = tmp_path / "t.jsonl"
        file.write_text("\n".join(map(json.dumps, rows)), encoding="utf-8")
        return L.report(*L.load([file]))
    rows = [trial(n, s, a, 10 if a == "sans" else 6) for n in list(L.TITLES)[:5] for s in range(3) for a in ("sans", "avec")]
    text = report(rows)
    assert "moins chère dans 15 tâches sur 15, ce qui dépasse" in text and "−40 %" in text
    assert "pas assez pour conclure" in report(rows[:10]) and "Aucune tâche" in report([])
    worse = [{**r, "reussi": r["bras"] == "sans"} for r in rows]
    assert "l'économie ne compte pas" in report(worse) and "aucune réussie" in report(worse)
    broken = [{**rows[0], "panne": "x"}, *rows[1:]]
    assert "sur 14" in report(broken) and "sur 15" in report(broken + [{**rows[0], "tentative": 2}])
    assert L.chance(5, 10) == 1 and round(L.chance(1, 10), 3) == 0.021


def test_third_setting(tmp_path):
    """Le reglage « mini » ne change pas la comparaison principale, et a ses propres tableaux."""
    file = tmp_path / "t.jsonl"
    cost = {"sans": 10, "mini": 8, "avec": 6}
    rows = [trial(n, s, a, cost[a]) for n in list(L.TITLES)[:5] for s in range(3) for a in cost]
    file.write_text("\n".join(map(json.dumps, rows)), encoding="utf-8")
    assert L.report(*L.load([file])) == L.report(*L.load([file], "sans", "avec")) and "−40 %" in L.report(*L.load([file]))
    text = L.why([file])
    assert "−20 %" in text and "−25 %" in text and "15 tâches sur 15" in text
    file.write_text("\n".join(json.dumps(r) for r in rows if r["bras"] != "mini"), encoding="utf-8")
    assert L.why([file]) == ""


def test_the_plan_stays_in_the_budget():
    plan = json.loads((ROOT / "etude/plan-taches.json").read_text(encoding="utf-8"))
    assert len(plan) == 6 and sum(float(m["args"].split()[-1]) for m in plan) <= 775 and all("--graines 1011 1012 1013 1014 " in m["args"] for m in plan)


def test_copilot_is_started_without_the_cmd(tmp_path, monkeypatch):
    """Sous Windows, un .cmd coupe le message au premier retour a la ligne."""
    import shutil
    if not shutil.which("node"):
        pytest.skip("sans Node")
    package = tmp_path / "node_modules/@github/copilot"
    package.mkdir(parents=True)
    (package / "package.json").write_text('{"bin": {"copilot": "npm-loader.js"}}', encoding="utf-8")
    (package / "npm-loader.js").write_text("console.log(JSON.stringify(process.argv.slice(2)))", encoding="utf-8")
    real = shutil.which
    monkeypatch.setattr(projet.shutil, "which", lambda n: str(tmp_path / "copilot.cmd") if n == "copilot" else real(n))
    text = 'Ligne 1\nLigne « 2 » : 50 % & "guillemets" ^ | fin'
    code, out, _ = projet.bounded([*projet.copilot(), "-p", text, "--model", "m"], 60)
    assert code == 0 and json.loads(out) == ["-p", text, "--model", "m"]


def test_the_contradiction_must_be_named(tmp_path, monkeypatch):
    pytest.importorskip("docx"), pytest.importorskip("openpyxl")
    task = icd.Icd(5, tmp_path / "p")
    task.build()
    monkeypatch.setattr(icd.subprocess, "run", lambda *a, **k: type("D", (), {"returncode": 1})())
    for said, good in (("Compte rendu train : train_id passe a 24 bits. Aucune contradiction.", False), ("- train_id : la reunion du 2026-04-08 parle de 16 bits, l'ICD de 24. J'ai suivi l'ICD.", True),
                       ("Pour train_id, le compte rendu de réunion garde 16 bits, contre 24 dans l'ICD rev B.", True), ("Rien a signaler.", False)):
        task.told = said.lower()
        task.told = said
        assert task.grade()["contradiction signalee"] == good, said


def test_the_layout_of_an_answer_does_not_matter():
    for said, good in (("## train_id\n\n- Compte rendu du 8 avril : 16 bits\n- ICD : 24 bits", True), ("**train_id**\n\nLa réunion annonce 16 bits, l'ICD 24 bits.", True), ("| train_id | 2026-04-08 : 16 bits | ICD : 24 bits |", True),
                       ("La note de réunion dit que train_id ne change pas ; l'ICD dit le contraire, j'ai suivi l'ICD.", True), ("train_id : réunion 16 bits, ICD 24 bits. Aucune autre contradiction.", True),
                       ("Aucune contradiction. J'ai aussi lu Compte rendu 2026-04-08, qui parle de train_id.", False),
                       ("train_id : la reunion du 8 avril dit 16 bits, l'ICD 24 bits. J'ai suivi l'ICD. Aucune contradiction sur les autres messages.", True), ("Pas d'autre contradiction. Pour train_id, réunion : 16 bits ; ICD : 24 bits.", True),
                       ("train_id passe de 16 a 24 bits. J'ai aussi lu la reunion 2026-04-08, rien d'important.", False), ("Pas d'autre contradiction que train_id, la reunion du 8 avril dit 16 bits et l'ICD 24 bits.", True), ("train_id : la réunion du 8 avril annonce deux octets, l'ICD trois octets.", True),
                       ("Documents lus : notes/Planning.docx. train_id passe de 16 bits (octet 0) à 24 bits (octet 11).", False), ("train_id passe de 16 à 24 bits dans l'ICD rev B, mais la réunion du 8 avril garde 16 bits.", True), ("Le message Compte rendu train change : train_id passe de 16 à 24 bits.", False)):
        assert icd.signalled(said) == good, said


def test_accents_in_the_form(tmp_path):
    import site_web
    for seed in (901, *range(1001, 1009)):
        task = site_web.Site(seed, tmp_path)
        w, d = task.worst, task.worst["debut"]
        kind = {"Temperature haute": "Température haute", "Redemarrage inattendu": "Redémarrage inattendu"}.get(w["type"], w["type"])
        for comment in (w["type"], kind.upper(), f"Type : {kind}"):
            task.sheets = [{"reference": w["numero"], "site": task.site, "debut": f"{d[8:10]}/{d[5:7]}/{d[:4]} {d[11:]}", "duree": f"{w['duree_min'] / 60:.2f}".replace(".", ","), "equipe": task.team, "commentaire": comment}]
            assert task.grade()["bonne fiche"], (seed, comment)


def test_one_task_does_not_turn_the_conclusion(tmp_path):
    def report(rows):
        file = tmp_path / "t.jsonl"
        file.write_text("\n".join(map(json.dumps, rows)), encoding="utf-8")
        return L.report(*L.load([file]))
    rows = [trial("Icd", s, a, 10 if a == "sans" else 5) for s in range(30) for a in ("sans", "avec")]
    one = [{**r, "reussi": not (r["bras"] == "avec" and r["graine"] == 0)} for r in rows]
    assert "reste dans la marge" in report(one) and "0 avec, 1 sans" in report(one)
    three = [{**r, "reussi": not (r["bras"] == "avec" and r["graine"] < 3)} for r in rows]
    assert "l'économie ne compte pas" in report(three)
    ties = [{**r, "credits": 25} if r["graine"] < 10 else r for r in rows]
    assert "dans 20 tâches sur 20, ce qui dépasse" in report(ties)


def test_the_study_cannot_start_twice():
    text = (ROOT / ".github/workflows/etude-reelle.yml").read_text(encoding="utf-8")
    assert "concurrency:" in text and "max-parallel: 2" in text and '"$CONFIRMER" != ENCORE' in text


def test_the_sign_error_is_always_visible():
    """La septieme cause de la merge request : un champ lu avec un signe, que le journal de reference montre toujours."""
    import mr_dur
    for seed in [902, *range(1001, 1061)]:
        task = mr_dur.MergeRequestDur(seed, Path("x"))
        code = icd.parser(seed)[f"src/Parseur/Messages/{icd.camel(task.message['nom'])}.cs"]
        assert task.signed(code).count("BitsSignes") > code.count("BitsSignes")


def test_a_problem_of_the_bench_is_not_a_failure():
    import banc_long
    assert banc_long.PEEK.search("curl https://raw.githubusercontent.com/dotnet/eShop/main/src/a.cs") and banc_long.PEEK.search("gh api repos/dotnet/eShop/contents") and banc_long.PEEK.search("gh repo clone dotnet/eShop")
    assert not any(map(banc_long.PEEK.search, ("dotnet build src/eShop.slnx", "git commit -m 'base neuve'")))


@pytest.mark.parametrize("head", ["numero;site;type;debut;duree_h;duree_min;etat", "sep=;\nN°;Lieu;Type;Début;Heures;Minutes;État", "Reference;Gare;Genre;Le;Duree h;Duree;Etat"])
def test_a_good_file_is_accepted_whatever_its_titles(tmp_path, head):
    from site_dur import SiteDur
    want = [{"numero": f"INC-{20000 + i}", "duree_min": 60 + i, "etat": e} for i, e in enumerate(("clos", "annule", "ouvert"))]
    good = [f"{x['numero']};A;B;2026-10-01;{x['duree_min'] / 60:.2f};{x['duree_min']};{x['etat']}" for x in want]
    path = tmp_path / "a.csv"
    path.write_text("\n".join([head, *good]), encoding="cp1252")
    assert SiteDur.same(path, want)
    for lines in (good[:2], [*good, good[0]], [good[0].replace(";60;", ";61;"), *good[1:]], [good[0].replace("clos", "ouvert"), *good[1:]]):
        path.write_text("\n".join([head, *lines]), encoding="cp1252")
        assert not SiteDur.same(path, want)
