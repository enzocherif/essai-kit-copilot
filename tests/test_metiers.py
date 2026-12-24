import json, sys
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "simulation"), str(ROOT / "mesures"), str(ROOT / "kit/.github/eco")]
import donnees, essais_metiers, mcp_econome, metiers, moteur, serveur
from demandes import TASKS, records

FEW = metiers.options(["--mois", "20"])


def test_fifteen_profiles_and_a_hundred_runs():
    assert len(metiers.PROFILES) == 15 and len(TASKS) == 20 and {t for p in metiers.PROFILES for t in p.tasks} == set(TASKS)
    for p in metiers.PROFILES:
        assert sum(p.tasks.values()) == 100
    for name in TASKS:
        for setting in ("normal", "boite"):
            assert [r["graine"] for r in metiers.RUNS[name][setting]] == list(range(101, 201))


def test_every_test_passes_its_threshold():
    for name in TASKS:
        good, number = metiers.count(name, "boite")
        assert good >= 95 and number == 100, name
        assert metiers.mean(name, "boite") < metiers.mean(name, "peu") < metiers.mean(name, "tous"), name
        assert all(r["outils"][0] <= 16 and r["outils"][1] <= 4 for r in metiers.RUNS[name]["boite"]), name


def test_cost_is_the_measured_one():
    for name in TASKS:
        for i in (0, 50, 99):
            for setting, key in (("peu", "normal"), ("boite", "boite")):
                assert abs(metiers.cost(name, setting, i, 1, "rapide") - metiers.RUNS[name][key][i]["credits"]) < 0.03


def test_pages_and_images_up_to_date():
    page, cards, images = metiers.report(metiers.options([]))
    assert (ROOT / "simulation/METIERS.md").read_text(encoding="utf-8") == page and (ROOT / "simulation/FICHES.md").read_text(encoding="utf-8") == cards
    for name, image in images.items():
        assert (ROOT / f"mesures/images/metiers-{name}.svg").read_text(encoding="utf-8") == image
    readme = (ROOT / "README.md").read_text(encoding="utf-8").replace("\u00a0", " ")
    rows, x = metiers.results(metiers.options([])), metiers.options([])
    for name, k in (("Usage courant", 1), ("Usage intensif, avec Sonnet", 2), ("Usage intensif, avec Opus", 3)):
        assert f"| {name} | " + " | ".join(str(sum(r[k][i]["jour"] <= x.jours for r in rows)) for i in range(3)) + " |" in readme
    good = [sum(metiers.count(t, s)[0] for t in TASKS) for s in ("boite", "normal")]
    assert f"{good[0]:,} sur 2 000".replace(",", " ") in readme and f"{good[1]:,} sur 2 000".replace(",", " ") in readme


def test_certainty():
    assert round(100 * metiers.sure(3, 3)) == 44 and round(100 * metiers.sure(100, 100)) == 96 and metiers.sure(50, 100) < 0.5


def test_profiles_month():
    p = metiers.PROFILES[0]
    a, b = metiers.simulate(p, FEW), metiers.simulate(p, FEW, "boite")
    assert a == metiers.simulate(p, FEW) and b["mois"] < a["mois"] and b["bas"] <= b["mois"] <= b["haut"] and metiers.simulate(p, metiers.options(["--mois", "20", "--credits", "50"]))["jour"] < 5


def test_heavy_use_and_stronger_models():
    p = metiers.PROFILES[0]
    q = metiers.heavy(p)
    assert (q.asks, q.size, p.asks) == (24, 6, 12) and metiers.simulate(q, FEW)["mois"] > 2 * metiers.simulate(p, FEW)["mois"]
    prices = [metiers.price("boite", 2, m) for m in ("rapide", "fort", "opus", "fable")]
    assert prices == sorted(prices) and metiers.price("boite", 2, "fort") < metiers.price(None, 2, "fort")


@pytest.mark.parametrize("name", TASKS)
def test_a_hundred_different_variants(name):
    seen = set()
    for seed in range(1, 101):
        a, b = TASKS[name](seed), TASKS[name](seed)
        assert a.files == b.files and a.question == b.question
        for file, old, new, bad in getattr(a, "fixes", []):
            assert not old or a.files[file].count(old) == 1 and old != new != bad
        truth = a.truth()
        if truth:
            assert not essais_metiers.judge(a, "Voici : " + ", ".join(f"**{x}**" for x in truth) + ".") and essais_metiers.judge(a, "Je ne sais pas.")
        seen.add((a.question, str(a.files), str(donnees.tickets(a.seed)["code"])))
    assert len(seen) > 90


def test_records():
    assert records('{"total":2}\n{"columns":["id","n"],"rows":[[1,2],[3,4]]}\n[CUT: x]') == [{"id": 1, "n": 2}, {"id": 3, "n": 4}]
    assert records(json.dumps({"tickets": [{"id": 1}], "total": 1}, indent=2)) == [{"id": 1}] and records("rien [x]") == []


def ask(text, limit=4000):
    a = mcp_econome.Answers(limit)
    return a, a.slim({"content": [{"type": "text", "text": text}]}, {"execution": 1})["content"][0]["text"]


def test_the_cause_in_a_long_log_is_shown_at_once():
    found = 0
    for seed in range(1, 101):
        d = donnees.pipelines(seed)
        a, shown = ask(donnees.journal(d))
        assert len(shown) < 4600
        found += d["cause"] in shown
        if "CUT" in shown and "CS0246" in d["cause"]:
            assert d["cause"] in a.search({"ref": "r1", "query": "error"})
    assert found == 100


def test_the_same_line_many_times_does_not_hide_the_rare_one():
    a, _ = ask("\n".join(f"0 Error(s) dans le projet {i}" for i in range(500)) + "\nerror CS1: vraie cause\n" + "\n".join(f"0 Error(s) dans le projet {i}" for i in range(500)))
    text = a.search({"ref": "r1", "query": "error"})
    assert "vraie cause" in text and "[and 999 similar lines]" in text and "1001 of" in text
    assert "501: error CS1" in a.search({"ref": "r1", "query": "vraie"}) and "[1001 of 1001 lines match, 11 to 20 shown]" in a.search({"ref": "r1", "query": "error", "offset": 10})


def test_ordinary_text_is_not_a_log():
    page = "\n\n".join(f"Partie {i}. Une erreur de type {'abcdefghij'[i % 10]}{'klmnopqrst'[i // 10 % 10]} est possible." for i in range(200))
    assert ask(page, 1000)[1].startswith("Partie 0") and "look like a problem" not in ask(page, 1000)[1]
