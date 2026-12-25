import random, sys
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "simulation"), str(ROOT / "mesures")]
import analyse as A

CASES = A.load("etude.json")


def talk(rng, catalogue, calls=None):
    n = calls or rng.randint(1, 30)
    return {"catalogue": catalogue, "consignes": 0, "appels": [[0, catalogue + rng.randint(500, 5000), rng.randint(20, 900)]] + [[0, rng.randint(50, 9000), rng.randint(20, 900)] for _ in range(n - 1)]}


@pytest.mark.parametrize("seed", range(100))
def test_removing_a_useless_tool_always_saves(seed):
    """Consequence A : cent conversations au hasard, l'ecart est exactement F x (plein tarif + (n - 1) x cache)."""
    rng = random.Random(seed)
    big, extra = talk(rng, 30000), rng.randint(1, 25000)
    small = {**big, "catalogue": 30000 - extra, "appels": [[0, big["appels"][0][1] - extra, big["appels"][0][2]], *big["appels"][1:]]}
    for prices, (new, cached, _) in A.PRICES.items():
        saved = A.cost(big, prices) - A.cost(small, prices)
        assert saved > 0 and saved == pytest.approx(extra * (new + (len(big["appels"]) - 1) * cached) / 1e6)


@pytest.mark.parametrize("seed", range(100))
def test_an_early_answer_costs_more(seed):
    """Consequence B : le meme texte, recu plus tot, coute plus cher."""
    base = talk(random.Random(seed), 5000, 12)
    price = lambda k: A.cost({**base, "appels": [[w, f + (8000 if i == k else 0), o] for i, (w, f, o) in enumerate(base["appels"])]})
    prices = [price(k) for k in range(12)]
    assert prices == sorted(prices, reverse=True)


def test_nothing_saves_more_than_the_part_it_touches():
    """Consequence C, sur les 2 000 vraies formes de conversation."""
    part = A.shares(CASES, "terminal")
    for cut in (0.3, 0.6, 1.0):
        both = [(A.cost(x["terminal"]), A.changed(x["terminal"], read=1 - cut)) for x in CASES.values()]
        assert 0 < A.gain(both) <= cut * part["lu"] + 1e-6


def test_change_nothing_changes_nothing():
    for x in list(CASES.values())[::50]:
        for row in x.values():
            assert A.changed(row) == pytest.approx(A.cost(row)) and A.cost(row) == pytest.approx(row["credits"], abs=0.03)


def test_subagent_breakeven():
    raw, slim = (A.breakeven(6000, 2, size, 150, 0) for size in (20000, 1000))
    assert round(raw) == 5 and round(slim) == 106
    new, cached, _ = A.PRICES["rapide"]
    keep = lambda a, n: a * (new + cached * n)
    away = lambda a, n: 6000 * (new + 2 * cached) + a * (new + cached) + 150 * (new + cached * n)
    for a, n in ((20000, raw), (1000, slim)):
        assert keep(a, n) == pytest.approx(away(a, n)) and keep(a, n + 5) > away(a, n + 5) and keep(a, n - 2) < away(a, n - 2)


def test_same_cases_everywhere():
    assert len(CASES) == 2000 and sum(len(x) for x in CASES.values()) == 13000
    for (name, seed), x in CASES.items():
        assert 201 <= seed <= 300 and {"normal", "peu", "court", "boite", "direct", "terminal"} <= set(x) and ("filtre" in x) == (name in A.MCP)


def test_figures_quoted_in_the_text():
    all_ = lambda a, b, **k: round(100 * A.gain(A.pairs(CASES, a, b, **k)))
    assert (all_("normal", "terminal"), all_("peu", "terminal"), all_("peu", "terminal", size=10)) == (73, 34, 15)
    assert round(100 * A.gain(A.pairs(CASES, "peu", "terminal", A.MCP))) == 53 and round(100 * A.gain(A.pairs(CASES, "boite", "terminal", A.MCP))) == 27
    r2, billed, found, each = A.fit()
    assert (round(r2, 2), round(billed, 2), round(found, 2), round(each, 2)) == (0.94, 11.38, 11.41, 0.22)
    for page in ("ETUDE.md", "README.md"):
        text = (ROOT / page).read_text(encoding="utf-8")
        assert all(x in text for x in ("34 % de moins", "73 % de moins", "11,41", "11,38"))
    assert all(x in (ROOT / "kit/MCP.md").read_text(encoding="utf-8") for x in ("53 % moins cher", "27 % moins cher"))


def test_real_model_figures():
    both = A.real_pairs(list(A.TASKS))
    assert len(both) == 97 and [sum(not x[i]["defauts"] for x in both) for i in (0, 1)] == [64, 75] and A.mcnemar(both)[:2] == (18, 7) and 0.04 < A.mcnemar(both)[2] < 0.05
    costs = [(A.real_cost(a), A.real_cost(b)) for a, b in both]
    assert 0.44 < A.interval(costs)[0] < A.gain(costs) < 0.56 and round(100 * A.gain(costs)) == 50
    assert [sum("trop long" in x[i]["defauts"] for x in both) for i in (0, 1)] == [12, 4]
    first = [(x["peu"], x["terminal1"]) for (name, _), x in A.load("etude-vrai.json").items() if name == "LireWiki" and {"peu", "terminal1"} <= set(x)]
    assert len(first) == 14 and [sum(not x[i]["defauts"] for x in first) for i in (0, 1)] == [10, 6]


def test_page_and_pictures_up_to_date():
    for path, content in A.outputs().items():
        assert path.read_text(encoding="utf-8") == content, path.name
