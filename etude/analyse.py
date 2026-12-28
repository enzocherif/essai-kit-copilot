"""Calcule les resultats de l'etude a partir des fichiers .jsonl. Ecrit avant les essais, en meme temps que PROTOCOLE.md.

  python etude/analyse.py etude/resultats/*.jsonl > etude/resultats/RESULTATS.md
"""
import glob, json, math, random, sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from demandes import TASKS

DRAWS, MARGIN, TURNS = 10000, 5, 28
PLANNED, KINDS = {"claude-haiku-5.5": 120, "gpt-6-luna": 80, "claude-sonnet-5.5": 60}, 15  # en dessous de 80 % des cas prevus, ou de 15 types : pas de verdict
NAMES = {"claude-haiku-5.5": "Haiku 5.5", "gpt-6-luna": "GPT-6 Luna", "claude-sonnet-5.5": "Sonnet 5.5"}
FAMILIES = {"code": "Code", "document": "Documents et journaux", "serveur": "Serveurs (tickets, wiki, pipelines)"}
PRICES = {"claude-haiku-5.5": (12.5, 1), "gpt-6-luna": (12.5, 1), "claude-sonnet-5.5": (250, 10)}  # credits par million de tokens : lu pour la premiere fois, relu
PIECES = {"moins-liste": "la liste d'outils courte", "moins-regles": "les consignes", "moins-controle": "le controle final", "moins-filtre": "le filtre des serveurs"}
LONG = {"sans": "Copilot seul", "sans-fenetre": "Copilot seul, fenetre de 100 000 tokens", "avec": "Boite a outils", "avec-resume": "Boite a outils, resume plus tot"}


def load(paths):
    """Un cas = une conversation. Une panne de Copilot est remplacee par sa seconde tentative ; deux pannes : cas ecarte, et compte."""
    tries = defaultdict(dict)
    for path in paths:
        for line in Path(path).read_text(encoding="utf-8").split("\n"):
            if not line.strip():
                continue
            r = json.loads(line)
            long = r["serie"].startswith("longue")
            tries[r["modele"], "longue" if long else "seule", r["graine"], "" if long else r["demande"], r["bras"], r["tentative"]][r["tour"]] = r  # un fichier lu deux fois ne compte qu'une fois
    cases, lost = {}, []
    for key, rows in sorted(tries.items()):
        rows = [rows[t] for t in sorted(rows)]
        whole = not any(r["panne"] for r in rows) and len(rows) == (TURNS if key[1] == "longue" else 1)
        if whole:
            cases.setdefault(key[:5], rows)
        else:
            lost.append(key)
    return cases, lost


def credits(rows):
    return sum(r["credits"] for r in rows)


def cold(rows):
    """Le meme cas si rien n'etait deja en memoire chez le fournisseur au premier appel."""
    new, again = PRICES[rows[0]["modele"]]
    return credits(rows) + (rows[0]["appels"][0][1] * (new - again) / 1e6 if rows[0]["appels"] else 0)


def pairs(cases, model, a, b, cost=credits, kinds=None):
    """{type de demande: [(cout du bras a, cout du bras b), ...]}, seulement les cas ou les deux bras existent."""
    out = defaultdict(list)
    for (m, how, seed, name, arm), rows in cases.items():
        other = cases.get((m, how, seed, name, b))
        if m == model and how == "seule" and arm == a and other and (not kinds or TASKS[name].kind in kinds):
            out[name].append((cost(rows), cost(other)))
    return out


def change(groups):
    x = [p for g in groups for p in g]
    return 100 * (sum(b for _, b in x) / sum(a for a, _ in x) - 1) if sum(a for a, _ in x) else 0.0


def interval(table):
    """Variation du cout en %, et intervalle a 95 % : tirage au sort des types de demandes, puis des cas dans chaque type."""
    dice, groups = random.Random(20270101), list(table.values())
    draws = sorted(change([[dice.choice(g) for _ in g] for g in (dice.choice(groups) for _ in groups)]) for _ in range(DRAWS))
    return change(groups), draws[int(.025 * DRAWS)], draws[int(.975 * DRAWS) - 1]


def at_most(k, n, risk=.025):
    """Clopper-Pearson : la plus grande proportion encore compatible avec k cas sur n."""
    if k >= n:
        return 1.0
    low, high = k / n, 1.0
    for _ in range(60):
        p = (low + high) / 2
        tail = sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k + 1))
        low, high = (p, high) if tail > risk else (low, p)
    return high


def quality(cases, a, b, models=None):
    """(paires, justes en a, justes en b, justes seulement en a, justes seulement en b)"""
    n = right_a = right_b = only_a = only_b = 0
    for (m, how, seed, name, arm), rows in cases.items():
        other = cases.get((m, how, seed, name, b))
        if how == "seule" and arm == a and other and (not models or m in models):
            x, y = not rows[0]["defauts"], not other[0]["defauts"]
            n, right_a, right_b, only_a, only_b = n + 1, right_a + x, right_b + y, only_a + (x and not y), only_b + (y and not x)
    return n, right_a, right_b, only_a, only_b


def verdict(model, table):
    """Prouve : toute la fourchette est sous zero, avec assez de cas."""
    n, (_, low, high) = sum(map(len, table.values())), interval(table)
    if n < .8 * PLANNED[model] or len(table) < KINDS:
        return "pas assez de cas"
    return "prouvé" if high < 0 else "plus cher" if low > 0 else "non prouvé"


def f(x, digits=0):
    return (f"{x:+.{digits}f}" if x else "0").replace("-", "−").replace(".", ",") + " %"


def n2(x):
    return f"{x:.2f}".replace(".", ",")


def table(head, rows):
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head), *("| " + " | ".join(map(str, r)) + " |" for r in rows)]) + "\n"


def report(cases, lost):
    out, models = [], [m for m in NAMES if cases and pairs(cases, m, "sans", "avec")]
    out.append("## Question 1 : est-ce que ça coûte moins ?\n")
    rows = []
    for m in NAMES:
        if not pairs(cases, m, "sans", "avec"):
            rows.append([NAMES[m], "Toutes", 0, "", "", "", "", "pas assez de cas"])
        for title, kinds in [("Toutes", None), *((FAMILIES[k], [k]) for k in FAMILIES)]:
            t = pairs(cases, m, "sans", "avec", kinds=kinds)
            if t:
                x, c = [p for g in t.values() for p in g], interval(t)
                rows.append([NAMES[m], title, len(x), n2(sum(a for a, _ in x) / len(x)), n2(sum(b for _, b in x) / len(x)), f"**{f(c[0])}**", f"{f(c[1])} à {f(c[2])}", "" if kinds else verdict(m, t)])
    out.append(table(["Modèle", "Demandes", "Cas", "Crédits sans", "Crédits avec", "Écart", "Intervalle à 95 %", "Verdict"], rows))
    out.append("## Question 2 : les réponses restent-elles aussi justes ?\n")
    n, ra, rb, a, b = quality(cases, "sans", "avec")
    if n:
        worst = 100 * at_most(a, n)
        out.append(table(["Modèle", "Cas", "Justes sans", "Justes avec", "Gâtés par la boîte", "Sauvés par la boîte"], [[NAMES[m], *quality(cases, "sans", "avec", [m])] for m in models] + [["**Ensemble**", n, ra, rb, a, b]]))
        out.append(f"Au pire, la boîte à outils gâte {worst:.1f} % des demandes (borne haute à 97,5 %). Limite fixée d'avance : {MARGIN} %. **{'Pas assez de cas' if any(quality(cases, 'sans', 'avec', [m])[0] < .8 * PLANNED[m] for m in NAMES) else 'Critère rempli' if worst < MARGIN else 'Critère non rempli'}.**\n".replace(".", ",", 1))
    haiku = "claude-haiku-5.5"
    out.append("## Question 3 : quelle pièce fait gagner ?\n")
    rows = []
    for arm, title in PIECES.items():
        t = pairs(cases, haiku, "avec", arm)
        if t:
            c, q = interval(t), quality(cases, "avec", arm, [haiku])
            rows.append([f"Sans {title}", q[0], f"**{f(c[0])}**", f"{f(c[1])} à {f(c[2])}", f"{q[1]} → {q[2]}"])
    out.append(table(["Boîte à outils", "Cas", "Le coût change de", "Intervalle à 95 %", "Réponses justes"], rows))
    out.append("## Question 4 : faire moins réfléchir le modèle ?\n")
    rows = []
    for a, b, title in (("sans", "sans-bas", "Copilot seul, réflexion basse, face à Copilot seul"), ("avec", "avec-bas", "Boîte à outils, réflexion basse, face à la boîte à outils"), ("sans", "avec-bas", "Les deux ensemble, face à Copilot seul"), ("sans-bas", "avec-bas", "L'effet de la boîte à outils, réflexion basse des deux côtés")):
        t = pairs(cases, haiku, a, b)
        if t:
            c, q = interval(t), quality(cases, a, b, [haiku])
            rows.append([title, q[0], f"**{f(c[0])}**", f"{f(c[1])} à {f(c[2])}", f"{q[1]} → {q[2]}"])
    out.append(table(["Réglage", "Cas", "Écart", "Intervalle à 95 %", "Réponses justes"], rows))
    out.append("## Question 5 : et dans une longue conversation ?\n")
    rows = []
    for m in NAMES:
        base = {k[2]: credits(r) for k, r in cases.items() if k[0] == m and k[1] == "longue" and k[4] == "sans"}
        for arm, title in LONG.items():
            talks = {k[2]: r for k, r in cases.items() if k[0] == m and k[1] == "longue" and k[4] == arm}
            if talks:
                costs, both = [credits(r) for r in talks.values()], [s for s in talks if s in base]
                asks, back = [x for r in talks.values() for x in r if not x["rappel"]], [x for r in talks.values() for x in r if x["rappel"]]
                gain = f(100 * (sum(credits(talks[s]) for s in both) / sum(base[s] for s in both) - 1)) if both and arm != "sans" else ""
                rows.append([NAMES[m], title, len(talks), n2(sum(costs) / len(costs)), f"{n2(min(costs))} à {n2(max(costs))}", gain, f"{sum(not x['defauts'] for x in asks)} / {len(asks)}", f"{sum(not x['defauts'] for x in back)} / {len(back)}"])
    out.append(table(["Modèle", "Réglage", "Conversations", "Crédits par conversation", "De … à", "Écart, mêmes conversations", "Demandes justes", "Rappels justes"], rows))
    out.append("## Vérifications\n")
    rows = []
    for m in models:
        warm, chill = pairs(cases, m, "sans", "avec"), pairs(cases, m, "sans", "avec", cold)
        logs = [math.log(b / a) for g in warm.values() for a, b in g if a and b]
        mean = sum(logs) / max(1, len(logs))
        order = {True: defaultdict(list), False: defaultdict(list)}
        for k, r in cases.items():
            other = cases.get((*k[:4], "avec"))
            if k[0] == m and k[1] == "seule" and k[4] == "sans" and other:
                order[other[0]["place"] < r[0]["place"]][k[3]].append((credits(r), credits(other)))
        ratio = " / ".join(f(change(order[p].values())) if order[p] else "" for p in (True, False))
        warm_less = {name: g for name, g in warm.items() if name != "RelireDocument"}
        rows.append([NAMES[m], f(change(warm.values())), f(change(chill.values())), f(change(warm_less.values())), f(100 * (math.exp(mean) - 1)), f"{sum(b < a for g in warm.values() for a, b in g)} / {len(logs)}", ratio])
    out.append(table(["Modèle", "Résultat principal", "Départ à froid", "Sans la relecture de document", "Moyenne géométrique des cas", "Cas moins chers avec", "Quand « avec » passe avant / après"], rows))
    out.append("## Par type de demande\n")
    head, rows = ["Demande", *(f"{NAMES[m]} : écart" for m in models), "Justes sans", "Justes avec", "Cas"], []
    for name in TASKS:
        cells, n = [], [0, 0, 0]
        for m in models:
            g = pairs(cases, m, "sans", "avec").get(name)
            cells.append(f(change([g])) if g else "")
        for (m, how, seed, task, arm), r in cases.items():
            if task == name and arm == "sans" and (m, how, seed, task, "avec") in cases:
                n = [n[0] + (not r[0]["defauts"]), n[1] + (not cases[m, how, seed, task, "avec"][0]["defauts"]), n[2] + 1]
        rows.append([TASKS[name].title, *cells, *n])
    out.append(table(head, rows))
    out.append("## Ce qui n'est pas compté\n")
    out.append(("Conversations interrompues par une panne de Copilot, ou incomplètes : " + "; ".join(" ".join(map(str, k)).replace("  ", " ") for k in lost) + ".") if lost else "Rien : toutes les conversations sont allées au bout.")
    return "\n".join(out) + "\n"


def main():
    sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    files = sorted(x for a in sys.argv[1:] for x in glob.glob(a))
    if not files:
        sys.exit(__doc__)
    print("# Résultats\n\nPage écrite par `etude/analyse.py`. Les règles ont été fixées avant les essais : [protocole](../../PROTOCOLE.md).\n")
    print(report(*load(files)))


if __name__ == "__main__":
    main()
