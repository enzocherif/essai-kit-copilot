"""Le bilan du mois : qui a depense vos credits Copilot, et combien couterait le travail facile avec Haiku.

  python bilan.py                  le mois en cours
  python bilan.py --mois 2026-12   un autre mois
  python bilan.py --appels 10 --taille 60000     ce qu'on appelle « facile »

Lit les journaux de Copilot sur ce PC (VS Code et ligne de commande). N'ecrit rien, n'envoie rien, n'affiche aucun texte de conversation ni
nom de projet. N'y sont pas : les relectures de pull requests, l'agent dans le cloud, les autres PC. Pour le total : python credits.py RAPPORT.csv
"""
import argparse
import datetime
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from credits import HAIKU_MORE
from diagnostic import read

UTC = datetime.timezone.utc
BIG = 100_000  # au-dela, Haiku coute 5 fois plus
# Prix publics, credits par million de tokens : nouveau, relu du cache, mis en cache, ecrit (page de GitHub, copie du 10 decembre 2026)
PUBLIC = {"claude-haiku-5.5": (10, 1, 12.5, 50), "claude-sonnet-5.5": (200, 10, 250, 1000), "claude-sonnet-5.6": (200, 10, 250, 1000), "claude-opus-5.5": (400, 20, 500, 2000),
          "gpt-6-luna": (10, 1, 12.5, 50), "gpt-6.1-terra": (100, 5, 125, 500), "gpt-6.2-sol": (200, 10, 250, 1000)}


def as_haiku(call):
    """Les memes tokens au prix normal de Haiku, en credits. Tout texte nouveau est compte comme mis en cache. Le tarif quintuple au-dela de
    100 000 tokens n'est pas applique : avec la fenetre de 100K, Haiku resume avant, et HAIKU_MORE a ete mesure ainsi."""
    fresh = max(call["input"] - call["cached"], 0)
    return (fresh * 12.5 + call["cached"] + call["output"] * 50) / 1e6


def paid(call):
    return call["cost"] / 1e9


def threads(sessions):
    """Une conversation, et chaque sous-agent a part : ils ne partagent pas leur texte."""
    out = defaultdict(list)
    for i, s in enumerate(sessions):
        for c in s["calls"]:
            out[i, c["agent"]].append(c)
    return list(out.values())


def strong_models(calls):
    """Les modeles qui coutent plus de 3 fois Haiku pour les memes tokens, d'apres les montants factures."""
    real, cheap = defaultdict(float), defaultdict(float)
    for c in calls:
        real[c["model"]] += paid(c)
        cheap[c["model"]] += as_haiku(c)
    return {m for m in real if "haiku" not in m.lower() and real[m] > 3 * cheap[m] > 0}


def summary(sessions, max_calls=10, max_size=60_000):
    groups = threads(sessions)
    calls = [c for g in groups for c in g]
    strong, models, counts = strong_models(calls), defaultdict(float), defaultdict(int)
    for c in calls:
        models[c["model"]] += paid(c)
        counts[c["model"]] += 1
    total = sum(models.values())
    easy = [g for g in groups if len(g) <= max_calls and max(c["input"] for c in g) < max_size]
    moved = lambda some: [c for g in some for c in g if c["model"] in strong]
    mixed = [g for g in groups if len({c["model"] for c in g}) > 1]
    def case(some):
        real, cheap = sum(map(paid, moved(some))), sum(map(as_haiku, moved(some)))
        return {"paid": real, "equal": total - real + cheap, "likely": total - real + cheap * HAIKU_MORE}
    return {"total": total, "calls": len(calls), "threads": len(groups), "models": dict(models), "counts": dict(counts), "strong": strong,
            "subagents": sum(paid(c) for c in calls if c["sub"]),
            "big": sum(paid(c) for c in calls if c["input"] > BIG), "big_threads": sum(any(c["input"] > BIG for c in g) for g in groups),
            "switch": sum(paid(b) for g in groups for a, b in zip(g, g[1:]) if a["model"] != b["model"]),
            "mixed": len(mixed), "mixed_paid": sum(paid(c) for g in mixed for c in g), "easy_threads": sum(bool(moved([g])) for g in easy),
            "easy": case(easy), "all": case(groups)}


def discounts(calls):
    """{modele: paye / prix public}, sur les appels sous 100 000 tokens. 0,90 : une remise de 10 % est deja dans le journal."""
    real, listed = defaultdict(float), defaultdict(float)
    for c in calls:
        price = PUBLIC.get(re.sub(r"^.*/", "", c["model"].lower()))
        if price and 0 < c["input"] <= BIG:
            new = max(c["input"] - c["cached"] - c["written"], 0)
            listed[c["model"]] += (new * price[0] + c["cached"] * price[1] + c["written"] * price[2] + c["output"] * price[3]) / 1e6
            real[c["model"]] += paid(c)
    return {m: real[m] / listed[m] for m in real if listed[m]}


def show(data, rates):
    total, f = data["total"], lambda x: f"{x:,.1f}".replace(",", " ").replace(".", ",")
    line = lambda name, amount, more="": print(f"  {name[:44]:<44}{f(amount):>10}  {amount / total:>4.0%}{more}")
    print(f"{f(total)} credits, {data['calls']} appels au modele, {data['threads']} conversations (chaque sous-agent compte a part).\n\nPar modele")
    for m, amount in sorted(data["models"].items(), key=lambda x: -x[1]):
        line(m, amount, f"  {data['counts'][m] / data['calls']:>4.0%} des appels" + ("   gros modele" if m in data["strong"] else ""))
    print("\nOu encore (ces lignes se recoupent)")
    line("sous-agents", data["subagents"])
    line("appels au-dela de 100 000 tokens", data["big"], f"  dans {data['big_threads']} conversation(s)")
    line("conversations a plusieurs modeles", data["mixed_paid"], f"  {data['mixed']} conversation(s)")
    line("premier appel apres un changement de modele", data["switch"], "  tout est relu au prix fort : changer dans un nouveau chat")
    if rates:
        print("\nPaye par rapport au prix public : " + ", ".join(f"{m} {r:.0%}" for m, r in sorted(rates.items()))
              + ".\n  90 % : la remise d'Auto est visible. 70 % : celle de Fusion. 100 % : aucune remise dans ce journal.")
        unknown = sorted(m for m in data["models"] if m not in rates)
        if unknown:
            print("  Prix public inconnu de ce programme, non compare : " + ", ".join(unknown) + ".")
    print("\nET SI ? CALCUL, PAS UNE MESURE")
    if not data["strong"]:
        print("  Aucun gros modele ici : passer a Haiku ne ferait rien gagner.")
        return
    print(f"  {'':<46}{'paye':>10}{'memes tokens':>14}{'plus probable':>15}")
    for name, key in ((f"Le travail facile passe a Haiku ({data['easy_threads']} conv.)", "easy"), ("Tout passe a Haiku (plafond, deconseille)", "all")):
        c = data[key]
        print(f"  {name:<46}{f(total):>10}{f(c['equal']):>14}{f(c['likely']):>15}  {c['likely'] / total - 1:+.0%}")
    print(f"  « Facile » veut dire court, rien de plus. Une question courte peut etre difficile.\n  « Plus probable » : dans nos essais, Haiku a demande {str(HAIKU_MORE).replace('.', ',')} "
          "fois plus pour la meme sorte de travail (5 taches).\n  Suppose la fenetre de Haiku reglee a 100K. Les reprises apres une erreur ne sont pas comptees.")


def main(argv=None):
    now = datetime.datetime.now(UTC)
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--mois", default=f"{now:%Y-%m}")
    p.add_argument("--appels", type=int, default=10)
    p.add_argument("--taille", type=int, default=60_000)
    p.add_argument("--dossier", default=str(Path.home() / ".copilot" / "session-state"))
    a = p.parse_args(argv)
    try:
        first = datetime.datetime.strptime(a.mois, "%Y-%m").replace(tzinfo=UTC)
    except ValueError:
        p.error("--mois attend AAAA-MM, par exemple 2026-12")
    after = (first + datetime.timedelta(days=32)).replace(day=1)
    sessions, unread = [], 0
    for path in sorted(Path(a.dossier).glob("*/events.jsonl")):
        try:
            s = read(path)
        except OSError:
            unread += 1
            continue
        s["calls"] = [c for c in s["calls"] if first <= c["when"] < after]
        sessions += [s] if s["calls"] else []
    if unread:
        print(f"ATTENTION : {unread} journal(aux) illisible(s), non compte(s).")
    data = summary(sessions, a.appels, a.taille) if sessions else {"total": 0}
    if data["total"] <= 0:
        print(f"Aucun credit en {a.mois} dans {a.dossier}.")
        return 1
    print(f"Bilan {a.mois}, sur ce PC seulement")
    show(data, discounts([c for s in sessions for c in s["calls"]]))
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    sys.exit(main())
