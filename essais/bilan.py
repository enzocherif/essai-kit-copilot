"""Compare les essais de nuit.py, cas par cas : sans et avec la boite a outils.

  python essais/bilan.py                      le tableau
  python essais/bilan.py --sortie FICHIER     ecrit aussi les donnees, sans le texte des reponses ni les identifiants
  options : --lire resultats.jsonl  --de GRAINE  --avec NOM_DE_VERSION  --complet (seulement les graines ou toutes les demandes sont faites)
"""
import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent


def gather(path, first=0, arm="avec", whole=False):
    """(essais gardes, essais recommences par cote, cas coupes par la limite de temps par cote).

    Un essai en panne est refait : on garde le premier qui a abouti. Un cas coupe d'un cote est retire des deux."""
    tries, kept = defaultdict(list), {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        r = json.loads(line) if line.strip() else {}
        if r.get("graine", -1) >= first and r["bras"] in ("sans", arm) and r["graine"] != 700:  # 700 : la verification du debut
            tries[r["demande"], r["graine"], "sans" if r["bras"] == "sans" else "avec"].append(r)
    again = Counter()
    for (name, seed, side), runs in tries.items():
        good = [r for r in runs if r["etat"] in ("fini", "trop long")]
        again[side] += len(runs) - len(good)
        if good:
            r = good[0]
            kept[name, seed, side] = dict(demande=name, graine=seed, bras=side, modele=r["vrai_modele"], credits=round(r["credits"], 4), appels=r["appels"], outils=r["outils"], secondes=r["duree"], defauts=r["defauts"], heure=r["heure"])
    cut = Counter(side for (_, _, side), r in kept.items() if "trop long" in r["defauts"])
    late = {(n, s) for (n, s, _), r in kept.items() if "trop long" in r["defauts"]}
    both = {(n, s) for n, s, _ in kept if (n, s, "sans") in kept and (n, s, "avec") in kept}
    if whole:
        full = Counter(s for _, s in both)
        both = {(n, s) for n, s in both if full[s] == max(full.values())}
    return [r for (n, s, _), r in kept.items() if (n, s) in both - late], again, cut


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--lire", default=HERE / "resultats.jsonl")
    p.add_argument("--de", type=int, default=0)
    p.add_argument("--avec", default="avec")
    p.add_argument("--complet", action="store_true")
    p.add_argument("--sortie")
    p = p.parse_args()
    if not Path(p.lire).is_file():
        sys.exit(f"Aucun resultat : {p.lire}. Lancer d'abord nuit.py.")
    rows, again, cut = gather(p.lire, p.de, p.avec, p.complet)
    if not rows:
        sys.exit("Aucun cas fait des deux cotes.")
    print(f"{'':<18}{'cas':>4}{'sans':>8}{'avec':>8}{'ecart':>8}   justes")
    for name in [*sorted({r["demande"] for r in rows}), "TOUT"]:
        a, b = ([r for r in rows if r["bras"] == side and name in (r["demande"], "TOUT")] for side in ("sans", "avec"))
        x, y = (sum(r["credits"] for r in v) for v in (a, b))
        print(f"{name:<18}{len(a):>4}{x / len(a):>8.3f}{y / len(b):>8.3f}{100 * (y / x - 1) if x else 0:>+7.0f}%   {sum(not r['defauts'] for r in a)} -> {sum(not r['defauts'] for r in b)}")
    print(f"Essais recommences apres une panne : {again['sans']} sans, {again['avec']} avec.")
    print(f"Cas coupes au bout de 15 minutes, retires des deux cotes : {cut['sans']} sans, {cut['avec']} avec.")
    if p.sortie:
        Path(p.sortie).write_text(json.dumps(rows, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


if __name__ == "__main__":
    main()
