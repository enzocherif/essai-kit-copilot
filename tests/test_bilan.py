import datetime, hashlib, json, re, subprocess, sys
from pathlib import Path
import pytest
KIT = Path(__file__).resolve().parents[1] / "kit"
sys.path[:0] = [str(KIT), str(KIT / ".github/eco")]
sys.dont_write_bytecode = True
import bilan, credits, diagnostic

PRIX = {"claude-haiku-5.5": (10, 1, 12.5, 50), "claude-sonnet-5.5": (200, 10, 250, 1000), "gpt-6-luna": (10, 1, 12.5, 50), "gpt-6.1-terra": (100, 5, 125, 500)}
SECRET = "MOT-TRES-SECRET"

def appel(modele, lus, cache, ecrits, jour="2026-12-15", agent="", remise=1.0, sorte="conversation-agent", details=True):
    n, r, w, o = PRIX[modele]
    k = 5 if modele.startswith("claude-haiku") and lus > 100_000 else 1
    nano = ((lus - cache) * w + cache * r + ecrits * o) * 1000 * k * remise
    lots = [{"tokenType": t, "costPerBatch": p * 1e9 * k, "batchSize": 1_000_000} for t, p in zip(("input", "cache_read", "cache_write", "output"), (n, r, w, o))]
    return {"type": "session.usage_record", "timestamp": f"{jour}T10:00:00.000Z", "agentId": agent, "data": {"usage": {
        "model": modele, "inputTokens": lus, "cacheReadTokens": cache, "cacheWriteTokens": lus - cache, "outputTokens": ecrits, "interactionType": sorte,
        "copilotUsage": {"totalNanoAiu": nano, "tokenDetails": lots if details else []}}}}

def journal(base, nom, *appels):
    f = base / nom / "events.jsonl"; f.parent.mkdir(parents=True)
    debut = [{"type": "session.start", "data": {"context": {"cwd": f"/x/{SECRET}"}}}, {"type": "user.message", "data": {"content": SECRET}}]
    f.write_text("\n".join(json.dumps(x) for x in debut + list(appels)) + "\npas du json\n{\"type\": \"session.usage_record\"}\n", encoding="utf-8")
    return f

def lire(base): return [diagnostic.read(f) for f in sorted(base.glob("*/events.jsonl"))]

@pytest.fixture
def melange(tmp_path):
    journal(tmp_path, "a", appel("gpt-6-luna", 20_000, 0, 500), appel("claude-sonnet-5.5", 30_000, 0, 1000), appel("gpt-6-luna", 31_000, 20_000, 500))  # comme Fusion
    journal(tmp_path, "b", *[appel("claude-sonnet-5.5", 50_000 + i * 1000, 50_000 if i else 0, 800) for i in range(15)])                                   # longue
    journal(tmp_path, "c", appel("claude-haiku-5.5", 120_000, 100_000, 400), appel("gpt-6.1-terra", 10_000, 0, 300, agent="s1", sorte="conversation-subagent"))
    return tmp_path

def test_parts_et_total(melange):
    d = bilan.summary(lire(melange))
    assert d["total"] == pytest.approx(sum(d["models"].values())) and d["calls"] == 20
    assert d["strong"] == {"claude-sonnet-5.5", "gpt-6.1-terra"}
    assert d["mixed"] == 1 and d["threads"] == 4                      # le sous-agent est a part
    assert d["subagents"] == pytest.approx((10_000 * 125 + 300 * 500) / 1e6)
    assert d["big_threads"] == 1 and d["big"] == pytest.approx(5 * (20_000 * 12.5 + 100_000 + 400 * 50) / 1e6)

def test_rejeu_calcule_a_la_main(melange):
    d = bilan.summary(lire(melange))
    sonnet, terra = (30_000 * 250 + 1000 * 1000) / 1e6, (10_000 * 125 + 300 * 500) / 1e6    # la longue conversation ne bouge pas
    haiku = (30_000 * 12.5 + 1000 * 50 + 10_000 * 12.5 + 300 * 50) / 1e6
    assert d["easy"]["paid"] == pytest.approx(sonnet + terra) and d["easy_threads"] == 2
    assert d["easy"]["equal"] == pytest.approx(d["total"] - sonnet - terra + haiku)
    assert d["easy"]["likely"] == pytest.approx(d["total"] - sonnet - terra + 1.9 * haiku)
    assert d["all"]["equal"] < d["easy"]["equal"]

def test_un_petit_modele_ne_rapporte_rien(tmp_path, capsys):
    journal(tmp_path, "a", appel("claude-haiku-5.5", 20_000, 0, 500), appel("gpt-6-luna", 150_000, 100_000, 500))
    assert bilan.main(["--dossier", str(tmp_path), "--mois", "2026-12"]) == 0
    assert "ne ferait rien gagner" in capsys.readouterr().out

def test_retrouve_nos_cinq_taches(tmp_path):
    """Les 5 vraies taches Sonnet : 270,1 credits payes ; 30,4 avec Haiku. Controle de coherence : le facteur 1,9 vient de ces memes taches."""
    source = Path(__file__).resolve().parents[3] / "donnees/essai-sonnet.jsonl"
    if not source.exists(): pytest.skip("donnees absentes")
    for i, l in enumerate(source.read_text(encoding="utf-8").splitlines()):
        r = json.loads(l)
        if r["bras"] == "avec": journal(tmp_path, str(i), *[appel("claude-sonnet-5.5", *a[:3]) for a in r["appels"]])
    d = bilan.summary(lire(tmp_path))
    assert d["total"] == pytest.approx(270.1, abs=.3) and d["all"]["likely"] == pytest.approx(30.4, abs=.6)

@pytest.mark.parametrize("remise", [1.0, .9, .7])
def test_remise_visible(tmp_path, remise):
    journal(tmp_path, "a", appel("claude-sonnet-5.5", 30_000, 10_000, 1000, remise=remise))
    assert bilan.discounts(lire(tmp_path)[0]["calls"])["claude-sonnet-5.5"] == pytest.approx(remise)

def test_prix_absents_du_journal(tmp_path):
    journal(tmp_path, "a", appel("claude-sonnet-5.5", 30_000, 10_000, 1000, details=False))
    assert bilan.summary(lire(tmp_path))["strong"] == {"claude-sonnet-5.5"}

def test_lecture_seule_rien_de_prive_et_dit_que_c_est_un_calcul(melange, capsys):
    avant = {f: hashlib.sha256(f.read_bytes()).hexdigest() for f in melange.rglob("*") if f.is_file()}
    assert bilan.main(["--dossier", str(melange), "--mois", "2026-12"]) == 0
    t = capsys.readouterr().out
    assert SECRET not in t and "CALCUL, PAS UNE MESURE" in t and "reprises" in t
    assert avant == {f: hashlib.sha256(f.read_bytes()).hexdigest() for f in melange.rglob("*") if f.is_file()}

def test_le_mois_est_respecte(tmp_path, capsys):
    journal(tmp_path, "a", appel("claude-sonnet-5.5", 1000, 0, 10, "2026-11-30"), appel("claude-sonnet-5.5", 1000, 0, 10, "2026-12-01"))
    bilan.main(["--dossier", str(tmp_path), "--mois", "2026-12"]); assert "1 appels" in capsys.readouterr().out
    assert bilan.main(["--dossier", str(tmp_path), "--mois", "2026-10"]) == 1
    with pytest.raises(SystemExit): bilan.main(["--mois", "decembre"])

def rapport(f, lignes):
    f.write_text("date,username,model,sku,product,unit_type,quantity,aic_quantity,input,output,cache_read\n" + "\n".join(lignes), encoding="utf-8"); return str(f)

def test_rapport_csv(tmp_path, capsys, monkeypatch):
    f = rapport(tmp_path / "r.csv", ["2026-12-01,u,Claude Sonnet 5.5,copilot_chat,copilot,ai-credits,10,10,40000,1000,30000", "2026-12-01,u,Claude Haiku 5.5,copilot_chat,copilot,ai-credits,1,1,40000,1000,30000",
                                     "2026-12-02,u,,copilot_code_review,copilot,ai-credits,150,150,10,10,0"])
    rows, _, _ = credits.load(f, None); r = credits.replay(rows)
    assert set(r) == {"Claude Sonnet 5.5"}
    assert r["Claude Sonnet 5.5"][1:] == pytest.approx(((10_000 * 12.5 + 30_000 + 50_000) / 1e6, (40_000 * 12.5 + 30_000 + 50_000) / 1e6))
    monkeypatch.setattr(sys, "argv", ["credits.py", f]); credits.main(); assert "CALCUL, PAS UNE MESURE" in capsys.readouterr().out

def test_rapport_csv_sans_tokens(tmp_path, capsys, monkeypatch):
    f = rapport(tmp_path / "r.csv", ["2026-12-01,u,Claude Sonnet 5.5,x,copilot,ai-credits,10,10,,,"])
    monkeypatch.setattr(sys, "argv", ["credits.py", f]); credits.main(); assert "ne donne pas les tokens" in capsys.readouterr().out

def test_chaque_agent_porte_un_seul_modele():
    for f in (KIT / ".github/agents").glob("*.md"):
        tete = f.read_text(encoding="utf-8").split("---")[1]
        assert re.findall(r"^model: (.+)$", tete, re.M) == ["claude-sonnet-5.5" if f.name in ("expert.agent.md", "verifier.agent.md") else "claude-haiku-5.5"], f.name
        assert "opus" not in tete.lower()


def test_changement_de_modele_compte(melange, capsys):
    bilan.main(["--dossier", str(melange), "--mois", "2026-12"]); t = capsys.readouterr().out
    attendu = sum(bilan.paid(c) for s in lire(melange)[:1] for c in s["calls"][1:])
    assert bilan.summary(lire(melange))["switch"] == pytest.approx(attendu) and "changement de modele" in t


def test_un_prix_inconnu_est_dit(tmp_path, capsys):
    PRIX["mai-code-2-flash"] = (20, 2, 25, 100)
    journal(tmp_path, "a", appel("mai-code-2-flash", 30_000, 0, 500), appel("claude-sonnet-5.5", 30_000, 0, 500))
    bilan.main(["--dossier", str(tmp_path), "--mois", "2026-12"]); assert "inconnu de ce programme, non compare : mai-code-2-flash" in capsys.readouterr().out
