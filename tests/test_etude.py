"""L'etude : les demandes, le banc, l'analyse et les pages. Sans Copilot et sans credit."""
import json, math, random, re, sys
from collections import Counter
from pathlib import Path
from urllib.parse import unquote
from xml.dom import minidom
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "etude"), str(ROOT / "kit")]
import analyse as A, banc, projet, serveur, verifier
from demandes import TASKS

PLAN = json.loads((ROOT / "etude/plan.json").read_text(encoding="utf-8"))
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


def test_the_plan_is_the_protocol():
    single, long = Counter(), Counter()
    for m in PLAN:
        model, arms, seeds, talks, _ = options(m)
        assert set(arms) <= set(banc.ARMS) and (m["serie"] == "longues") == talks
        for arm in arms:
            if talks:
                long[model, arm] += len(seeds)
            else:
                single[model, arm] += sum(banc.useful(arm, n) for n in TASKS) * len(seeds)
    assert (single["claude-haiku-5.5", "avec"], single["gpt-6-luna", "avec"], single["claude-sonnet-5.5", "avec"]) == (120, 80, 60)
    assert (single["claude-haiku-5.5", "moins-liste"], single["claude-haiku-5.5", "moins-controle"], single["claude-haiku-5.5", "moins-filtre"]) == (120, 60, 30)
    assert long["claude-haiku-5.5", "avec"] == 5 and long["claude-sonnet-5.5", "avec"] == 1
    seeds = [(options(m)[0], s) for m in PLAN for s in options(m)[2]]
    assert len(seeds) == len(set(seeds)) and min(s for _, s in seeds) > 1000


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


def test_caps_fit_in_a_month():
    assert sum(options(m)[4] for m in PLAN) <= 1550  # le compte s'arrete de lui-meme a 1 500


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


def first(**change):
    kinds = [(a, n) for a in options(PLAN[0])[1] for n in TASKS if banc.useful(a, n)]
    return [{"graine": 1, "demande": n, "bras": a, "tour": 1, "panne": "", "defauts": [], "modele": "m", "vrai_modele": "m", "credits": .4, "outils": 29 if a.startswith("sans") or a in ("moins-liste", "moins-filtre") else 11,
             "fenetre": 872000 if a.startswith("sans") else 100000, **change} for a, n in kinds]


def test_the_rest_starts_only_after_a_normal_first_machine():
    assert len(first()) == 135 and not verifier.problems(first())
    for change in ({"panne": "x"}, {"credits": 0}, {"vrai_modele": "autre"}, {"outils": 3}, {"outils": 40}, {"fenetre": 200000}, {"defauts": ["faux"]}, {"defauts": ["controle impossible : x"]}, {"credits": 1}):
        assert verifier.problems(first(**change)), change
    assert verifier.problems([]) and verifier.problems(first()[:100])


def test_every_table_with_the_whole_plan():
    """Le plan complet, avec des prix inventes : aucun tableau ne plante, et l'ecart invente est retrouve. Meme chose avec des prix nuls."""
    for zero in (True, False):
        dice, cases = random.Random(5), {}
        for m in PLAN:
            model, arms, seeds, talks, _ = options(m)
            for seed in seeds:
                for turns in [banc.plan(seed)] if talks else [[n] for n in TASKS]:
                    for place, arm in enumerate(a for a in arms if talks or banc.useful(a, turns[0])):
                        price = lambda: 0 if zero else dice.uniform(.9, 1.1) * (.7 if arm.startswith("avec") else 1)
                        cases[model, "longue" if talks else "seule", seed, "" if talks else turns[0], arm] = [{"modele": model, "credits": price(), "appels": [[1000, 500, 10, 1]], "defauts": [], "place": place + 1, "rappel": isinstance(t, tuple)} for t in turns]
        text = A.report(cases, [])
        assert text.count("| prouvé |") == (0 if zero else 3) and "nan" not in text and (zero or text.count("−30 %") > 10)
        assert "| 260 |" in text and "Critère rempli" in text
