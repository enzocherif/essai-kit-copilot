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
    assert len(CASES) == 2000 and sum(len(x) for x in CASES.values()) == 14000 - 100 * len(A.CODE)
    for (name, seed), x in CASES.items():
        assert 601 <= seed <= 700 and set(A.ARMS) - set(x) == (set() if name in A.MCP else {"filtre"})


def test_interval_resamples_kinds_of_requests():
    """Cent variantes d'une meme demande se ressemblent : la fourchette doit etre plus large que si l'on tirait au sort des cas."""
    low, high = A.spread(CASES, "peu", "terminal")
    assert low < A.gain(A.pairs(CASES, "peu", "terminal")) < high and high - low > 0.05


def test_real_model_pairs():
    both = A.real_pairs()
    assert both and all(a["demande"] == b["demande"] and a["graine"] == b["graine"] and not any(A.CUT in x["defauts"] for x in (a, b)) for a, b in both)
    assert len({(a["demande"], a["graine"]) for a, _ in both}) == len(both) <= len(A.real_pairs(cut=True)) <= 300
    assert all(601 <= a["graine"] <= 615 for a, _ in both)


def test_long_conversations():
    runs = A.load_suite()
    assert len(runs) >= 50 and all(len(r["credits"]) == 10 and r["credits"] == sorted(r["credits"]) for x in runs.values() for r in x.values())


def test_figures_quoted_in_the_text():
    """Un pourcentage ecrit dans une page doit etre celui que l'on recalcule."""
    save = lambda names=None: round(100 * A.gain(A.pairs(CASES, "peu", "terminal", names)))
    readme, page, mcp = ((ROOT / n).read_text(encoding="utf-8") for n in ("README.md", "ETUDE.md", "kit/MCP.md"))
    assert f"−{save()} %" in readme and f"{save()} % de moins" in page and "**deux fois moins**" in mcp and 48 <= save(A.MCP) <= 60
    r2, billed, found, each = A.fit()
    assert (round(billed, 2), round(found, 2), round(each, 2)) == (11.38, 11.41, 0.22) and "11,41" in page and "11,38" in page


def test_page_and_pictures_up_to_date():
    for path, content in A.outputs().items():
        assert path.read_text(encoding="utf-8") == content, path.name
