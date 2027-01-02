"""Montre ou partent les credits Copilot, a partir du rapport d'usage de GitHub (CSV).

  python credits.py RAPPORT.csv                 resume
  python credits.py RAPPORT.csv --moi LOGIN     seulement vos propres lignes

Tout reste sur ce PC. Les noms des collegues ne sont jamais affiches.
"""
import argparse
import csv
import io
import math
import re
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path


HAIKU_MORE = 1.9  # 5 taches faites par les deux modeles : 30,4 credits Haiku contre 16,2 pour les tokens de Sonnet au prix de Haiku


def number(text):
    text = re.sub(r"\s", "", text or "")
    if "," in text and "." in text:  # the last sign is the decimal one: 1.234,5 or 1,234.5
        thousands = "," if text.rfind(".") > text.rfind(",") else "."
        text = text.replace(thousands, "")
    value = float(text.replace(",", ".") or 0)
    if not math.isfinite(value):
        raise ValueError
    return value


def iso_day(text):
    """GitHub writes 2026-12-01. A French Excel may save it as 01/12/2026."""
    text = text.strip()[:10]
    return datetime.strptime(text, "%d/%m/%Y" if "/" in text else "%Y-%m-%d").strftime("%Y-%m-%d")


def open_text(path):
    data = Path(path).read_bytes()
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", "replace")


def load(path, me):
    """Return (rows, ignored line numbers, lines of other products) with rows = (date, user, model, credits, input, output, cached, sku)."""
    with io.StringIO(open_text(path), newline="") as file:
        head = file.readline()
        file.seek(0)
        reader = csv.DictReader(file, delimiter=";" if head.count(";") > head.count(",") else ",")
        names = {(n or "").strip().lower(): n for n in reader.fieldnames or []}
        if not {"date", "model"} <= set(names) or not {"aic_quantity", "quantity"} & set(names):
            sys.exit("Ce fichier n'est pas le rapport d'usage IA attendu. Il faut une ligne d'en-tete avec date, model, et aic_quantity ou quantity.")
        if me and "username" not in names:
            sys.exit("Ce rapport n'a pas de colonne username : --moi est impossible.")
        rows, ignored, others = [], [], defaultdict(float)
        for row in reader:
            get = lambda n: row.get(names.get(n, ""), "") or ""
            if me and get("username").strip().lower() != me.lower():
                continue
            product = get("product").strip().lower()
            unit = get("unit_type").strip().lower()
            if product and "copilot" not in product:
                others[product] += 1
                continue
            try:
                # A row counted in premium requests has no credits unless GitHub converted it.
                credits = number(get("aic_quantity")) if get("aic_quantity").strip() else number(get("quantity")) if "credit" in unit else None
                if credits is None:
                    raise ValueError
                rows.append((iso_day(get("date")), get("username"), get("model").strip() or "(sans modele)", credits,
                             number(get("input")), number(get("output")), number(get("cache_read")), get("sku").strip()))
            except ValueError:
                ignored.append(reader.line_num)
    return rows, ignored, others


def replay(rows):
    """{modele fort: (credits payes, rejoue au plus bas, rejoue au plus haut)}. Le rapport ne dit pas si « input » contient deja le cache : on fait
    les deux calculs. Un modele est « fort » s'il coute plus de 3 fois Haiku pour les memes tokens."""
    sums = defaultdict(lambda: [0.0] * 4)
    for _, _, model, credits, fresh, written, cached, sku in rows:
        if not re.search(r"review", f"{sku} {model}", re.I) and fresh + written > 0:
            sums[model] = [a + b for a, b in zip(sums[model], (credits, fresh, written, cached))]
    out = {}
    for model, (paid, fresh, written, cached) in sums.items():
        both = sorted((new * 12.5 + cached + written * 50) / 1e6 for new in (max(fresh - cached, 0), fresh))
        if "haiku" not in model.lower() and paid > 3 * both[1]:
            out[model] = (paid, *both)
    return out


def table(title, totals, total, limit=12):
    print(f"\n{title}")
    ranked = sorted(totals.items(), key=lambda x: -x[1])
    for name, value in ranked[:limit]:
        print(f"  {name[:38]:<38} {value:>10.1f}  {value / total:>5.0%}  {'#' * round(value / total * 30)}")
    if len(ranked) > limit:
        print(f"  {'autres (' + str(len(ranked) - limit) + ')':<38} {sum(v for _, v in ranked[limit:]):>10.1f}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("rapport")
    parser.add_argument("--moi", metavar="LOGIN")
    args = parser.parse_args()
    try:
        rows, ignored, others = load(args.rapport, args.moi)
    except (OSError, csv.Error) as exc:
        sys.exit(f"Lecture impossible : {exc}")
    total = sum(r[3] for r in rows)
    if ignored:
        print(f"ATTENTION : {len(ignored)} ligne(s) sans credits lisibles, non comptees (lignes {', '.join(map(str, ignored[:8]))}{'...' if len(ignored) > 8 else ''}).\n")
    if others:
        print(f"Autres produits non comptes : {', '.join(f'{k} ({v:.0f} lignes)' for k, v in others.items())}.\n")
    if total <= 0:
        sys.exit("Aucun credit IA dans ce rapport (ou aucune ligne pour ce login).")
    models, days, users, uses, reviews = defaultdict(float), defaultdict(float), defaultdict(float), defaultdict(float), 0.0
    for date, user, model, credits, *_, sku in rows:
        uses[sku] += credits
        reviews += credits if re.search(r"review", f"{sku} {model}", re.I) else 0
        models[model] += credits
        days[date] += credits
        users[user] += credits
    print(f"{min(days)} au {max(days)} : {total:.0f} credits, soit {total / 100:.2f} $ au prix public (1 credit = 0,01 $)")
    table("Par modele", models, total)
    if len(uses) > 1:
        table("Par fonction de Copilot (colonne sku)", uses, total)
    if reviews:
        print(f"\nRelectures de pull requests par Copilot : {reviews / total:.0%} du total. Voir FACTURE.md pour les regler.")
    table("Jours les plus chers", days, total, 5)
    tokens = [sum(r[i] for r in rows) for i in (4, 5, 6)]
    if any(tokens):
        show = [f"{t:,.0f}".replace(",", " ") for t in tokens]
        print(f"\nTokens : entree {show[0]}, sortie {show[1]}, relus depuis le cache {show[2]}")
    if len(users) >= 5:
        ranked = sorted(users.values(), reverse=True)
        top = max(1, round(len(ranked) / 5))
        print(f"\n{len(ranked)} personnes. Les {top} plus gros usages font {sum(ranked[:top]) / total:.0%} du total.")
    strong = replay(rows)
    if strong:
        paid, low, high = (sum(v[i] for v in strong.values()) for i in range(3))
        print(f"\nGros modeles ({', '.join(sorted(strong))}) : {paid:.0f} credits, {paid / total:.0%} du total.")
        print(f"CALCUL, PAS UNE MESURE : les memes tokens au prix de Haiku couteraient {low:.0f} a {high:.0f} credits. Dans nos essais, Haiku a demande "
              f"{HAIKU_MORE} fois plus pour finir la meme sorte de travail : plutot {low * HAIKU_MORE:.0f} a {high * HAIKU_MORE:.0f}, reprises non comptees. Tout ne doit pas "
              "passer a Haiku : voir FACTURE.md. Detail sur ce PC : python bilan.py")
    elif not any(tokens):
        print("\nCe rapport ne donne pas les tokens : impossible de rejouer la facture. Voir python bilan.py")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    main()
