"""Les tableaux des longues taches. Ecrit avant les essais, en meme temps que PROTOCOLE.md.

  python etude/analyse_taches.py resultats/*.jsonl > etude/resultats/TACHES.md
"""
import glob, json, sys
from collections import defaultdict
from pathlib import Path

NAMES = {"claude-haiku-5.5": "Haiku 5.5", "gpt-6-luna": "GPT-6 Luna", "claude-sonnet-5.5": "Sonnet 5.5"}
TITLES = {"Icd": "Adapter un parseur C# à partir d'ICD", "MergeRequest": "Débloquer une merge request", "Site": "Travailler sur un site inconnu", "Commande": "Corriger quatre problèmes dans une application .NET", "Gold": "Accélérer un tableau de bord",
          "IcdDur": "Adapter un parseur C#, puis une révision qui arrive en route", "MergeRequestDur": "Débloquer une merge request, puis un conflit", "SiteDur": "Trois rapports, des fiches et une synthèse sur un site inconnu", "CommandeDur": "Corriger six problèmes dans une application .NET, puis ajouter une règle", "GoldDur": "Accélérer un tableau de bord, puis ajouter deux règles",
          "Neuve": "Arrêter le compteur des délais dans un outil de maintenance"}
OUTSIDE, SPECS = ("Neuve",), ("Icd", "IcdDur")  # ecrite sans avoir vu la boite a outils ; celle que la boite a outils connait le mieux
MARGIN = .05  # une tache reussie de moins sur vingt, au plus, pour que l'economie compte
MANY = 12  # en dessous, aucune conclusion sur le cout


def load(paths, one="sans", two="avec"):
    """Les cas essayes avec les deux reglages `one` et `two`. La derniere tentative de chaque cas. Une panne de Copilot ne compte pas comme un echec : le cas est ecarte, avec son jumeau."""
    last, lost = {}, []
    for path in paths:
        for line in Path(path).read_text(encoding="utf-8").split("\n"):
            if line.strip():
                r = json.loads(line)
                if r["bras"] not in (one, two):
                    continue
                key = r["modele"], r["demande"], r["graine"], r["bras"]
                if key not in last or r["tentative"] >= last[key]["tentative"]:
                    last[key] = r
    pairs = {}
    for (m, name, seed, arm), r in last.items():
        if r["panne"]:
            lost.append(f"{NAMES.get(m, m)} {name} {seed} {arm}")
        elif arm == one and (m, name, seed, two) in last and not last[m, name, seed, two]["panne"]:
            pairs[m, name, seed] = r, last[m, name, seed, two]
        else:
            lost.append(f"{NAMES.get(m, m)} {name} {seed} {arm}, sans son jumeau") if (m, name, seed, two if arm == one else one) not in last else None
    return pairs, lost


def chance(k, n):
    """Test des signes : la probabilite d'un tel ecart, ou plus grand, si les deux reglages se valaient."""
    from math import comb
    low = min(k, n - k)
    return min(1.0, 2 * sum(comb(n, i) for i in range(low + 1)) / 2 ** n)


def n1(x):
    return f"{x:.1f}".replace(".", ",")


def pct(x):
    return f"{x:+.0f} %".replace("-", "−")


def row(title, pairs):
    a, b = [x for x, _ in pairs], [y for _, y in pairs]
    cost = lambda x: sum(r["credits"] for r in x)
    good = lambda x: sum(r["reussi"] for r in x)
    each = lambda x: n1(cost(x) / good(x)) if good(x) else "aucune réussie"
    return [title, len(pairs), f"{good(a)} → **{good(b)}**", f"{n1(cost(a) / len(a))} → **{n1(cost(b) / len(b))}**", f"**{pct(100 * (cost(b) / cost(a) - 1))}**" if cost(a) else "", f"{each(a)} → **{each(b)}**", f"{sum(y['credits'] < x['credits'] for x, y in pairs)} / {len(pairs)}"]


def table(head, rows):
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head), *("| " + " | ".join(map(str, r)) + " |" for r in rows)]) + "\n"


HEAD = ["", "Tâches", "Réussies, sans → avec", "Crédits par tâche", "Écart", "Crédits par tâche réussie", "Moins chères avec"]


def report(pairs, lost):
    out = ["# Longues tâches : résultats\n", "Page écrite par `etude/analyse_taches.py`. Les règles ont été fixées avant les essais : [protocole](../../PROTOCOLE.md).\n"]
    if not pairs:
        return "\n".join(out + ["Aucune tâche complète des deux côtés.\n"])
    everything = list(pairs.values())
    n, less = len(everything), sum(y["credits"] < x["credits"] for x, y in everything)
    differ = sum(y["credits"] != x["credits"] for x, y in everything)  # deux couts egaux ne disent rien
    p = chance(less, differ) if differ else 1
    won, lostit = sum(y["reussi"] and not x["reussi"] for x, y in everything), sum(x["reussi"] and not y["reussi"] for x, y in everything)
    a, b = sum(x["reussi"] for x, _ in everything), sum(y["reussi"] for _, y in everything)
    each = lambda side, good: sum(x[side]["credits"] for x in everything) / good if good else float("inf")
    success = f"**Réussite : {b} tâches sur {n} avec, {a} sans.**" + (f" La boîte à outils réussit moins souvent, au-delà de la marge fixée d'avance ({MARGIN:.0%}) : l'économie ne compte pas." if a - b > MARGIN * n else " L'écart de réussite reste dans la marge fixée d'avance." if b < a else "") + f" Réussies d'un seul côté : {won} avec, {lostit} sans."
    price = f"**Crédits par tâche réussie : {n1(each(1, b)) if b else 'aucune réussie'} avec, {n1(each(0, a)) if a else 'aucune réussie'} sans.**"
    if n < MANY:
        sure = f"{n} tâches : pas assez pour conclure."
    else:
        sure = f"La boîte à outils est {'moins chère' if less > differ / 2 else 'plus chère'} dans {max(less, differ - less)} tâches sur {differ}, ce qui {'dépasse' if p < .05 else 'ne dépasse pas'} le hasard (test des signes, p = {p:.3f})."
    other = [x for k, x in pairs.items() if k[1] in OUTSIDE]
    if other:
        x, y = (sum(v[i]["credits"] for v in other) for i in (0, 1))
        sure += f"\n\n**Sur la tâche écrite sans avoir vu la boîte à outils** : {pct(100 * (y / x - 1)) if x else ''} de crédits avec, {sum(v[1]['reussi'] for v in other)} réussies sur {len(other)} avec, {sum(v[0]['reussi'] for v in other)} sans." + (" **Le gain disparaît sur cette tâche.**" if y >= x else "")
    told = [x for x in everything if "contradiction_signalee" in (x[0].get("details") or {})]
    if told:
        sure += f"\n\nContradiction entre les spécifications signalée, d'après un programme (à relire à la main) : {sum(bool((y.get('details') or {}).get('contradiction_signalee')) for _, y in told)} fois sur {len(told)} avec, {sum(bool(x['details']['contradiction_signalee']) for x, _ in told)} sans."
    verdict = f"{success}\n\n{price}\n\n{sure}"
    peek = sum(r.get("indiscretions", 0) > 0 for x in everything for r in x)
    if peek:
        verdict += f"\n\nÀ relire : dans {peek} essais, Copilot a touché à un fichier de l'étude."
    out += [verdict + "\n", "## Par modèle\n", table(HEAD, [row(NAMES.get(m, m), [v for k, v in pairs.items() if k[0] == m]) for m in dict.fromkeys(k[0] for k in pairs)] + [row("**Ensemble**", everything)])]
    out += ["## Par tâche\n", table(HEAD, [row(t, [v for k, v in pairs.items() if k[1] == name]) for name, t in TITLES.items() if any(k[1] == name for k in pairs)])]
    origins = [("Écrite sans avoir vu la boîte à outils", lambda k: k[1] in OUTSIDE), ("Écrites par l'auteur de la boîte à outils", lambda k: k[1] not in OUTSIDE), ("Toutes, sauf la tâche des spécifications", lambda k: k[1] not in SPECS)]
    out += ["## Et si les tâches étaient taillées pour la boîte à outils ?\n", table(HEAD, [row(t, v) for t, keep in origins if (v := [x for k, x in pairs.items() if keep(k)])])]
    mean = lambda side, f: n1(sum(f(x[side]) for x in everything) / n)
    first = lambda r: 100 * (r["reussi"] and not (r.get("details") or {}).get("relances"))
    habits = [("Points de la correction remplis (%)", lambda r: 100 * sum(r["criteres"].values()) / max(1, len(r["criteres"]))), ("Réussies du premier coup, sans relance (%)", first), ("Arrêtées au plafond (%), coût réel plus élevé", lambda r: 100 * bool(r.get("plafond"))), ("Messages que l'utilisateur doit envoyer", lambda r: r["messages"]), ("Minutes", lambda r: r["secondes"] / 60), ("Allers-retours avec le modèle", lambda r: len(r["appels"])), ("Milliers de tokens écrits par le modèle", lambda r: sum(a[2] for a in r["appels"]) / 1000), ("Milliers de tokens lus pour la première fois", lambda r: sum(a[0] - a[1] for a in r["appels"]) / 1000), ("Milliers de tokens relus", lambda r: sum(a[1] for a in r["appels"]) / 1000), ("Gestes déjà faits à l'identique", lambda r: sum(t["gestes_repetes"] for t in r["tours"])),
              ("Gestes dans le navigateur", lambda r: sum(t["navigateur"] for t in r["tours"])), ("Résumés de la conversation", lambda r: r["resumes"])]
    out += ["## Pourquoi\n", table(["Moyenne par tâche", "Sans", "Avec"], [[t, mean(0, f), mean(1, f)] for t, f in habits])]
    fails = defaultdict(lambda: [0, 0, 0])
    for x, y in everything:
        for c in x["criteres"]:
            f = fails[TITLES[x["demande"]], c]
            f[0] += 1
            f[1] += not x["criteres"][c]
            f[2] += not y["criteres"].get(c)
    out += ["## Ce qui échoue\n", table(["Tâche", "Critère", "Essais", "Échecs sans", "Échecs avec"], [[t, c, *f] for (t, c), f in fails.items() if f[1] or f[2]]) if any(f[1] or f[2] for f in fails.values()) else "Rien.\n"]
    out += ["## Chaque essai\n", table(["Modèle", "Tâche", "Numéro", "Sans", "Avec"], [[NAMES.get(m, m), name, seed, *(f"{'réussie' if r['reussi'] else 'ratée'}, {n1(r['credits'])}" + (", plafond atteint" if r.get("plafond") else "") + (", trop long" if r.get("trop_long") else "") for r in v)] for (m, name, seed), v in sorted(pairs.items())])]
    out += ["## Écarté\n", "Pannes de Copilot après deux tentatives, ou essai sans jumeau : " + "; ".join(lost) + ".\n" if lost else "Rien.\n"]
    return "\n".join(out)


def why(files):
    """Le troisieme reglage, « mini » : seulement une liste d'outils courte. Il dit ce que le reste de la boite a outils apporte vraiment."""
    out = []
    for one, two, title in (("sans", "mini", "Une liste d'outils courte, et rien d'autre"), ("mini", "avec", "Le reste de la boîte à outils, en plus de la liste courte")):
        pairs, _ = load(files, one, two)
        if pairs:
            rows = list(pairs.values())
            less, differ = sum(y["credits"] < x["credits"] for x, y in rows), sum(y["credits"] != x["credits"] for x, y in rows)
            out += [f"### {title}\n", table(["", "Tâches", f"Réussies, {one} → {two}", *HEAD[3:6], f"Moins chères avec « {two} »"], [row(NAMES.get(m, m), [v for k, v in pairs.items() if k[0] == m]) for m in dict.fromkeys(k[0] for k in pairs)] + [row("**Ensemble**", rows)]),
                    f"Moins chère dans {less} tâches sur {differ} (test des signes, p = {chance(less, differ):.3f})." + (" Pas assez de tâches pour conclure." if len(rows) < MANY else "") + "\n"]
    return "\n".join(["\n## Qu'est-ce qui fait gagner ?\n", *out]) if out else ""


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    files = sorted(x for a in sys.argv[1:] for x in glob.glob(a))
    print(report(*load(files)) + why(files) if files else __doc__)
