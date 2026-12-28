"""Le premier depart s'est-il bien passe ? Sinon, le reste de l'etude n'est pas lance et ses credits sont gardes.

  python etude/verifier.py resultats.jsonl [--a-blanc]

Ne compare jamais les reponses ni les prix avec et sans la boite a outils : ce controle ne peut donc pas influencer le resultat.
"""
import json, sys
from pathlib import Path


def problems(rows, blank=False):
    last = {}
    for r in rows:
        last[r["graine"], r["demande"], r["bras"], r["tour"]] = r
    rows = list(last.values())
    if not rows:
        return ["aucun resultat"]
    good, out = [r for r in rows if not r["panne"]], []

    def check(ok, text):
        if not ok:
            out.append(text)
    check(len(rows) >= 125, f"{len(rows)} cas au lieu de 135")
    check(len(good) >= .9 * len(rows), f"{len(rows) - len(good)} pannes : {next((r['panne'] for r in rows if r['panne']), '')[:200]}")
    check(not [r for r in rows if any("controle impossible" in d for d in r["defauts"])], "le controle des reponses plante")
    if blank or not good:
        return out
    check(all(r["modele"] in r["vrai_modele"] for r in good), "un autre modele a repondu")
    check(all(r["credits"] > 0 for r in good), "des credits ne sont pas releves")
    check(all(r["outils"] <= 15 for r in good if r["bras"] in ("avec", "avec-bas")), "la liste d'outils courte n'est pas appliquee")
    check(all(r["outils"] >= 20 for r in good if r["bras"] in ("sans", "sans-bas")), "Copilot seul n'a pas ses outils habituels")
    check(all(r["fenetre"] == 100000 for r in good if not r["bras"].startswith("sans")), "la fenetre de 100 000 tokens n'est pas appliquee")
    check(sum(not r["defauts"] for r in good) >= .6 * len(good), "trop de reponses fausses, tous reglages confondus : le controle est sans doute en cause")
    check(sum(r["credits"] for r in rows) <= 90, "le depart a coute bien plus que prevu")
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    found = problems([json.loads(x) for x in Path(sys.argv[1]).read_text(encoding="utf-8").split("\n") if x.strip()], "--a-blanc" in sys.argv)
    print("\n".join(found) or "Tout est normal : la suite peut partir.")
    sys.exit(bool(found))
