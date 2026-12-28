"""Le bilan des essais dans VS Code : cas par cas, et rien ne se perd en silence."""
import json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "essais"))
import bilan


def row(name, seed, arm, credits, state="fini", bad=()):
    return dict(demande=name, graine=seed, bras=arm, credits=credits, etat=state, defauts=list(bad), vrai_modele="m", appels=[[1, 0, 1, credits]], outils=9, duree=5, heure="h", reponse="secret", session="id")


def test_pairs_retries_and_private_text(tmp_path):
    rows = [row("A", 1, "sans", 2), row("A", 1, "avec", 0, "panne"), row("A", 1, "avec", 1), row("A", 1, "avec", 9), row("B", 1, "sans", 3), row("A", 700, "sans", 5), row("A", 700, "avec", 5), row("A", 2, "sans", 4), row("A", 2, "v2", 1)]
    (tmp_path / "r.jsonl").write_text("\n".join(map(json.dumps, rows)) + "\n", encoding="utf-8")
    kept, again, _ = bilan.gather(tmp_path / "r.jsonl")
    assert [(r["bras"], r["credits"]) for r in kept] == [("sans", 2), ("avec", 1)] and again == {"avec": 1, "sans": 0}
    assert "secret" not in json.dumps(kept) and "session" not in kept[0]
    assert len(bilan.gather(tmp_path / "r.jsonl", first=2, arm="v2")[0]) == 2


def test_a_hung_trial_is_removed_on_both_sides(tmp_path):
    rows = [row("A", 1, "sans", 2, "trop long", ["trop long"]), row("A", 1, "avec", 1), row("B", 1, "sans", 2), row("B", 1, "avec", 1)]
    (tmp_path / "r.jsonl").write_text("\n".join(map(json.dumps, rows)), encoding="utf-8")
    kept, _, cut = bilan.gather(tmp_path / "r.jsonl", whole=True)
    assert {r["demande"] for r in kept} == {"B"} and cut == {"sans": 1}


def test_whole_rounds_only(tmp_path):
    rows = [row(n, s, a, 1) for n, s in (("A", 1), ("B", 1), ("A", 2)) for a in ("sans", "avec")]
    (tmp_path / "r.jsonl").write_text("\n".join(map(json.dumps, rows)), encoding="utf-8")
    assert {r["graine"] for r in bilan.gather(tmp_path / "r.jsonl", whole=True)[0]} == {1}
