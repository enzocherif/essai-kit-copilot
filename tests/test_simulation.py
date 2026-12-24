import json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "simulation"), str(ROOT / "mesures")]
import equipe as Q
import faux_modele, moteur, serveur


def small(**k):
    p = Q.options([]); p.essais = 20
    for a, b in k.items(): setattr(p, a, b)
    return p


def test_close_to_real_conversations():
    checks = Q.validation()
    assert len(checks) == 8 and sum(abs(a / b - 1) for *_, a, b in checks) / 8 < 0.2


def test_agent_never_sends_the_mcp_catalogue():
    for task in Q.MIX:
        assert Q.MEASURES[task, "boite"][0]["outils"] == 15 and Q.MEASURES[task, "normal_mcp"][0]["outils"] > 100


def test_cost_matches_the_measures():
    for task in Q.MIX:
        for setting in (*Q.NORMAL, "boite"):
            assert abs(Q.cost(task, setting, 1, "rapide") - sum(c["credits"] for c in Q.MEASURES[task, setting])) < 0.03
        assert Q.cost(task, "boite", 3, "rapide") > Q.cost(task, "boite", 1, "rapide") and 8 < Q.cost(task, "boite", 1, "fort") / Q.cost(task, "boite", 1, "rapide") < 21


def test_month():
    today = Q.simulate(small(), **Q.TODAY); again = Q.simulate(small(), **Q.TODAY)
    assert today == again and abs(sum(today["causes"].values()) - today["moyenne"]) < 1 and today["bas"] <= today["moyenne"] <= today["haut"]
    tool = Q.simulate(small(pr=0), boite=True); none = Q.simulate(small(pr=0), boite=False)
    assert tool["moyenne"] < none["moyenne"] and none["causes"]["relectures"] == 0 and Q.simulate(small(credits=10**9), **Q.TODAY)["jour"] is None


def test_bill_uses_the_cache():
    q = lambda *m: {"request": {"tools": [{"a": 1}], "messages": [{"role": "system", "content": "s" * 3890}, {"role": "user", "content": "u"}, *m]}, "answer": {"out": 10}}
    total, rows = moteur.bill([q(), q({"role": "assistant", "content": "x" * 389})])
    assert rows[0]["cache"] == 0 and rows[0]["nouveau"] > 1000 and rows[1]["cache"] == rows[0]["nouveau"] and 90 < rows[1]["nouveau"] < 130 and abs(total - sum(r["credits"] for r in rows)) < 0.001


def test_fake_model_speaks_openai():
    import urllib.request
    s = faux_modele.Server(lambda request, n: {"text": "ok", "tools": [("view", {"path": "a"})], "out": 5})
    ask = lambda stream: urllib.request.urlopen(urllib.request.Request(s.url + "/chat/completions", json.dumps({"messages": [], "stream": stream}).encode()), timeout=5).read().decode()
    assert json.loads(ask(False))["choices"][0]["message"]["tool_calls"][0]["function"]["name"] == "view"
    assert "[DONE]" in ask(True) and '"tool_calls"' in ask(True) and len(s.calls) == 3
    s.shutdown()


def test_fake_servers():
    tools, call = serveur.tickets(); assert len(tools) == 46 and call("lire_ticket", {"id": 94})[0]["auteur"]["nom"] == "Personne 3" and "B47" in str(call("lister_tickets", {}))
    tools, call = serveur.wiki(); assert "| Appel paiement | 30 s | 120 s |" in call("lire_page", {"titre": "paiement"})
    tools, call = serveur.pipelines(); assert "CS0246" in call("lire_journal", {}); assert len(serveur.vscode()[0]) == 76


def test_page_is_there():
    page = (ROOT / "simulation/SIMULATION.md").read_text(encoding="utf-8")
    assert "Écart moyen" in page and "None" not in page and "nan" not in page
