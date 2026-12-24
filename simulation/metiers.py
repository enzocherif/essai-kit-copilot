"""Un mois de travail pour 15 metiers d'une entreprise industrielle, avec 12 800 credits chacun.

  python simulation/metiers.py                        les tableaux
  python simulation/metiers.py --ecrire               ecrit METIERS.md, FICHES.md et les images
  python simulation/metiers.py --credits 1900         un autre budget par personne

Mesure : les credits et la reussite de chaque demande (essais-metiers.json, 100 variantes, vrai moteur Copilot, faux modele).
Suppose : ce que fait chaque metier dans sa journee. A changer ici, dans PROFILES.
"""
import argparse, functools, json, math, random, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "mesures")]
from demandes import ERROR, SELF_TEST, TASKS
from equipe import MODELS, REVIEW, poisson
from statistiques import THEMES, bar, number, svg, text

RUNS = json.loads((HERE / "essais-metiers.json").read_text(encoding="utf-8"))
OLD = {(m["demande"], m["reglage"]): m["appels"][0]["catalogue"] for m in json.loads((HERE / "mesures.json").read_text(encoding="utf-8"))["mesures"]}
MORE = OLD["question", "normal95"] - OLD["question", "normal25"]  # poids des outils que VS Code ajoute quand il les charge tous
ALL_MCP = OLD["question", "normal_mcp"]  # poids du catalogue avec trois serveurs MCP toujours branches
NORMAL = {"peu": "peu d'outils", "tous": "95 outils", "mcp": "3 serveurs MCP"}


class Profile:
    def __init__(self, name, day, tasks, asks, strong, size, pulls):
        self.name, self.day, self.tasks, self.asks, self.strong, self.size, self.pulls = name, day, tasks, asks, strong, size, pulls


# nom, sa journee, ses demandes (poids), demandes par jour, part du modele fort, longueur (fois l'essai), pull requests par semaine
PROFILES = [
    Profile("Développeur C# / .NET", "logiciel de supervision", dict(RegleDotnet=35, Architecture=15, AjoutTests=15, RevueCode=15, ChercherTicket=10, CauseEchec=10), 12, 0.35, 3, 4),
    Profile("Développeur Python", "outils internes, Flask", dict(OutilPython=40, AjoutTests=20, PageWeb=10, Journal=10, RevueCode=10, LireWiki=10), 12, 0.25, 3, 4),
    Profile("Développeur web", "écrans et tableaux de bord", dict(PageWeb=50, OutilPython=10, RevueCode=15, ChercherTicket=15, LireWiki=10), 10, 0.20, 3, 4),
    Profile("Développeur embarqué", "C, sur calculateur", dict(CodeEmbarque=45, Architecture=10, RevueCode=20, Journal=10, Exigences=5, ChercherTicket=10), 7, 0.40, 3, 2),
    Profile("Architecte logiciel", "choix techniques, relecture", dict(Architecture=50, RevueCode=20, RelireDocument=15, LireWiki=15), 6, 0.80, 4, 1),
    Profile("Ingénieur DevOps", "déploiements, scripts", dict(Deploiement=35, Infrastructure=15, CauseEchec=20, ReparerCI=15, LireWiki=5, Journal=10), 10, 0.25, 2, 4),
    Profile("Ingénieur CI", "chaînes de construction", dict(ReparerCI=40, CauseEchec=35, Deploiement=10, RevueCode=5, ChercherTicket=10), 10, 0.20, 2, 5),
    Profile("Ingénieur cloud Azure", "Bicep, réseaux, droits", dict(Infrastructure=50, Deploiement=20, CauseEchec=15, LireWiki=15), 8, 0.30, 2, 3),
    Profile("Ingénieur configuration", "paramètres et versions par site", dict(ParametreSites=40, EcartsConfig=35, MajDocument=10, ChercherTicket=10, LireWiki=5), 9, 0.15, 2, 3),
    Profile("Ingénieur test", "essais et validation", dict(AjoutTests=35, Exigences=20, CauseEchec=15, Journal=15, CompterTickets=15), 9, 0.20, 2, 3),
    Profile("Ingénieur exigences", "traçabilité, spécifications", dict(Exigences=40, RelireDocument=25, MajDocument=15, LireWiki=10, CompterTickets=10), 6, 0.20, 2, 0),
    Profile("Relecteur de documents", "manuels et spécifications", dict(RelireDocument=60, MajDocument=30, LireWiki=10), 6, 0.20, 2, 0),
    Profile("Analyste de données", "journaux d'exploitation", dict(Journal=50, EcartsConfig=10, OutilPython=25, CompterTickets=15), 8, 0.25, 2, 1),
    Profile("Support logiciel", "incidents du terrain", dict(ChercherTicket=35, Journal=25, LireWiki=20, CompterTickets=15, RegleDotnet=5), 12, 0.10, 1, 0),
    Profile("Chef de projet technique", "suivi, synthèses", dict(CompterTickets=45, LireWiki=25, ChercherTicket=20, MajDocument=10), 5, 0.10, 1, 0),
]


@functools.lru_cache(None)
def cost(task, setting, index, size, model):
    """Credits d'une variante. Une vraie demande est plus longue que l'essai : on repete les etapes du milieu, et la conversation grossit."""
    new, cached, out = MODELS[model]
    run = RUNS[task]["boite" if setting == "boite" else "normal"][index]
    calls = [list(c) for c in run["appels"]]
    calls[0][1] += {"tous": MORE, "mcp": ALL_MCP - run["catalogue"]}.get(setting, 0)
    calls = calls[:1] + calls[1:-1] * size + calls[-1:]
    total, held = 0, [0, 0]
    for who, fresh, wrote in calls:
        total += (held[who] * cached + fresh * new + wrote * out) / 1e6
        held[who] += fresh
    return total


def mean(task, setting):
    return sum(cost(task, setting, i, 1, "rapide") for i in range(len(RUNS[task]["boite"]))) / len(RUNS[task]["boite"])


def month(p, x, rng, setting, strong, review):
    """Credits par jour. `review` : niveau de relecture automatique et nombre de passages, ou None."""
    days = []
    for _ in range(x.jours):
        spent = 0
        for _ in range(poisson(p.asks, rng)):
            task = rng.choices(list(p.tasks), p.tasks.values())[0]
            size = min(20, max(1, round(rng.lognormvariate(math.log(p.size), 0.8))))
            spent += cost(task, setting, rng.randrange(len(RUNS[task]["boite"])), size, "fort" if rng.random() < strong else "rapide")
        for _ in range(poisson(p.pulls / 5 * review[1], rng) if review else 0):
            middle, low, high = REVIEW[review[0]]
            spent += min(high, max(low, rng.lognormvariate(math.log(middle) - 0.245, 0.7)))
        days.append(spent)
    return days


def simulate(p, x, setting=None, strong=1, review=None):
    """Moyenne de x.mois mois. Sans reglage donne : un des trois reglages normaux, au hasard, selon le poste."""
    rng, totals, ends = random.Random(p.name), [], []
    for _ in range(x.mois):
        days = month(p, x, rng, setting or rng.choice(list(NORMAL)), p.strong * strong, review)
        totals.append(sum(days))
        left = x.credits
        for i, d in enumerate(days):
            left -= d
            if left < 0:
                break
        ends.append(i + 1 if left < 0 else None)
    totals.sort()
    return {"mois": sum(totals) / len(totals), "bas": totals[len(totals) // 10], "haut": totals[len(totals) * 9 // 10], "vide": sum(e is not None for e in ends) / len(ends)}


def sure(good, number_):
    """Limite basse a 95 % du taux de reussite (Wilson) : 100 sur 100 ne prouve pas 100 %, mais au moins 96 %."""
    z, share = 1.96, good / number_
    return (share + z * z / 2 / number_ - z * math.sqrt(share * (1 - share) / number_ + z * z / 4 / number_ ** 2)) / (1 + z * z / number_)


def count(task, setting):
    rows = RUNS[task][setting]
    return sum(not r["defauts"] for r in rows), len(rows)


def caught():
    """Erreurs que le modele n'a pas vues lui-meme : combien restent a la fin."""
    out = {}
    for setting in ("normal", "boite"):
        rows = [r for t in RUNS.values() for r in t[setting] if r.get("notes", {}).get("erreur") and not r["notes"]["teste"]]
        out[setting] = sum(not r["defauts"] for r in rows), len(rows)
    return out


def results(x):
    rows = []
    for p in PROFILES:
        now, tool = simulate(p, x), simulate(p, x, "boite")
        both = simulate(p, x, "boite", 0.5)
        reviewed = simulate(p, x, None, 1, ("equilibre", 1.5)) if p.pulls else None
        light = simulate(p, x, "boite", 0.5, ("lite", 1)) if p.pulls else None
        rows.append((p, now, tool, both, reviewed, light))
    return rows


def whole(n):
    return f"{round(n, -1 if n < 1000 else -2):,.0f}".replace(",", "\u00a0")


def less(a, b):
    return f"-{round(100 * (1 - b / a))} %"


def chart(rows, theme):
    top, x0, step = 104, 218, 36
    most = max(r[1]["mois"] for r in rows) * 1.14
    scale = 540 / most
    body = [text(24, 34, "Crédits par mois et par personne", theme, 18, weight=600), text(24, 56, "Simulation, relecture automatique éteinte. Budget de chacun : 12 800.", theme, 13, True)]
    x = 24
    for name, color in (("Aujourd'hui", theme["normal"]), ("Boîte à outils", theme["rest"]), ("Et modèle fort deux fois moins souvent", theme["tool"])):
        body += [bar(x, 72, 14, 12, color), text(x + 20, 83, name, theme, 12, True)]
        x += 34 + 7.2 * len(name)
    for i, (p, now, tool, both, *_) in enumerate(sorted(rows, key=lambda r: -r[1]["mois"])):
        y = top + step * i
        body.append(text(x0 - 12, y + 18, p.name, theme, 13, weight=500, anchor="end"))
        for j, (r, color) in enumerate(((now, theme["normal"]), (tool, theme["rest"]), (both, theme["tool"]))):
            body.append(bar(x0, y + 9 * j, max(2, r["mois"] * scale), 7, color))
        body.append(text(x0 + now["mois"] * scale + 8, y + 18, f"{whole(now['mois'])} → {whole(both['mois'])}", theme, 12, weight=600))
    return svg(840, top + step * len(rows) + 8, theme, "Crédits par mois et par métier, aujourd'hui et avec la boîte à outils", body)


def report(x):
    rows = results(x)
    total = [sum(r[k]["mois"] for r in rows) for k in (1, 2, 3)]
    with_pulls = [r for r in rows if r[4]]
    good = {s: [sum(v) for v in zip(*(count(t, s) for t in TASKS))] for s in ("normal", "boite")}
    held = caught()
    runs = good["boite"][1] + good["normal"][1]
    paid = lambda p, r: whole(x.credits / (r["mois"] / (p.asks * x.jours)))
    table = "\n".join(f"| **{p.name}** : {p.day} | {whole(a['mois'])} | {whole(b['mois'])} | **{less(a['mois'], b['mois'])}** | {whole(c['mois'])} | {less(a['mois'], c['mois'])} | {paid(p, a)} → {paid(p, c)} |" for p, a, b, c, *_ in rows)
    all_pulls = [sum((r[k] or r[j])["mois"] for r in rows) for k, j in ((4, 1), (5, 3))]
    say = lambda r: f"{whole(r['mois'])}" + (f" (budget vide {round(100 * r['vide'])} mois sur 100)" if r["vide"] >= 0.01 else "")
    pulls = "\n".join(f"| {p.name} | {p.pulls} | {say(r)} | {say(l)} |" for p, _, _, _, r, l in with_pulls)
    ranges = "\n".join(f"| {p.name} | " + " | ".join(less(simulate(p, x, s)["mois"], b["mois"]) for s in NORMAL) + " |" for p, _, b, *_ in rows)
    work = "\n".join(f"| {p.name} | {number(p.asks, 0)} | {round(100 * p.strong)} % | ×{p.size} | " + ", ".join(f"{TASKS[t].title.lower()} ({n} %)" for t, n in p.tasks.items()) + " |" for p in PROFILES)
    page = f"""# Quinze métiers, 12 800 crédits chacun

Page écrite par `metiers.py --ecrire`. Ne pas la modifier à la main.

**{runs:,} conversations dans le vrai moteur de Copilot, avec un faux modèle : aucun crédit dépensé.** Vingt types de demandes, cent variantes chacun, avec et sans la boîte à outils. Le détail de chaque test est dans [les fiches](FICHES.md).

""".replace(f"{runs:,}", f"{runs:,}".replace(",", "\u00a0")) + f"""## Un mois par personne

<picture>
<source media="(prefers-color-scheme: dark)" srcset="../mesures/images/metiers-sombre.svg">
<img alt="Crédits par mois et par métier" src="../mesures/images/metiers-clair.svg" width="100%">
</picture>

Relecture automatique des pull requests **éteinte**.

| Métier | Aujourd'hui | Boîte à outils | Écart | Et modèle fort 2 fois moins | Écart | Demandes payées par {whole(x.credits)} crédits |
|---|---|---|---|---|---|---|
{table}
| **Les quinze ensemble** | **{whole(total[0])}** | **{whole(total[1])}** | **{less(total[0], total[1])}** | **{whole(total[2])}** | **{less(total[0], total[2])}** | |

- **Si chacun a {whole(x.credits)} crédits**, personne ne vide son budget avec ces habitudes. Le gain sert alors à en faire plus : voir la dernière colonne.
- **Si les {whole(x.credits)} crédits sont partagés entre les quinze**, il en faudrait {whole(total[0])} aujourd'hui, {whole(total[1])} avec la boîte à outils, et {whole(total[2])} avec le modèle fort deux fois moins souvent.

## Avec la relecture automatique des pull requests

| Métier | Pull requests par semaine | Aujourd'hui, niveau par défaut, 1,5 passage | Boîte à outils, modèle fort 2 fois moins, relecture Lite, 1 passage |
|---|---|---|---|
{pulls}
| **Les quinze ensemble** | | **{whole(all_pulls[0])}** | **{whole(all_pulls[1])}** |

**C'est le premier réglage à vérifier** : allumée au niveau par défaut, la relecture multiplie la dépense du groupe par {number(all_pulls[0] / total[0], 1)}.

## L'économie dépend du poste

Boîte à outils seule, comparée à trois façons dont Copilot est réglé aujourd'hui. Les vrais essais du dépôt ont été faits avec 95 outils.

| Métier | {' | '.join(n[0].upper() + n[1:] for n in NORMAL.values())} |
|---|---|---|---|
{ranges}

## Ce que fait chaque métier

| Métier | Demandes par jour | Modèle fort | Longueur | Demandes |
|---|---|---|---|---|
{work}

## Limites

- **Les habitudes sont des suppositions** : nombre de demandes, longueur, part du modèle fort. Elles se changent en haut de `metiers.py`.
- Le faux modèle fait les mêmes gestes des deux côtés. Un vrai modèle peut se tromper autrement.
- **Longueur** : une vraie demande est supposée une à quatre fois plus longue que l'essai. Plus elle est longue, plus le gain de la boîte à outils baisse.
- Le contrôle des fichiers C#, C et Bicep est un script qui les lit : rien n'est compilé.
"""
    rows_ = []
    for i, (name, c) in enumerate(TASKS.items(), 1):
        (a, n), (b, m) = count(name, "normal"), count(name, "boite")
        users = [p.name for p in PROFILES if name in p.tasks]
        rows_.append((f"T{i:02d}", name, c, a, n, b, m, mean(name, "peu"), mean(name, "tous"), mean(name, "boite"), users))
    lines = "\n".join(f"| {k} | {c.title} | {a} / {n} | **{b} / {m}** | {round(100 * sure(b, m))} % | {number(f, 2)} à {number(g, 2)} | {number(h, 2)} | {less(f, h)} à {less(g, h)} |" for k, _, c, a, n, b, m, f, g, h, _ in rows_)
    cards = "\n\n".join(f"""### {k}. {c.title}

- **But** : {c.goal}
- **Exemple de demande** : « {c(1).question} »
- **Ce qui change à chaque essai** : {VARIES[name]}
- **Réussi si** : {CHECKS[name]}
- **Métiers** : {', '.join(users)}
- **Relancer** : `python simulation/essais_metiers.py {name} --fois 100`""" for k, name, c, *_, users in rows_)
    fiches = f"""# Les 20 tests, cent fois chacun

Page écrite par `metiers.py --ecrire`. Ne pas la modifier à la main.

**Pourquoi cent ?** Trois réussites sur trois ne prouvent presque rien : le vrai taux peut n'être que de {round(100 * sure(3, 3))} %. Cent sur cent prouvent au moins {round(100 * sure(100, 100))} %.

Ce sont cent essais **différents** : la graine change les fichiers, les données, l'ordre des gestes et les erreurs du modèle. Les deux réglages reçoivent les mêmes cent variantes.

**Pas de triche** : les variantes 1 à 100 ont servi à mettre au point. Les chiffres ci-dessous viennent des variantes 101 à 200, jamais vues avant.

| N° | Test | Copilot normal | Boîte à outils | Taux prouvé | Crédits, normal | Crédits, boîte | Écart |
|---|---|---|---|---|---|---|---|
{lines}
| | **Total** | **{good['normal'][0]} / {good['normal'][1]}** | **{good['boite'][0]} / {good['boite'][1]}** | **{number(100 * sure(*good['boite']), 1)} %** | | | |

- **Taux prouvé** : limite basse à 95 % (méthode de Wilson), pour la boîte à outils.
- **Crédits** : moyenne des cent essais, modèle rapide. Normal : de « peu d'outils chargés » à « 95 outils ».
- **Seuil** : un test passe à partir de 95 réussites sur 100, et s'il coûte moins que Copilot normal.

## Les erreurs du modèle

Le faux modèle se trompe dans {round(100 * ERROR)} % des modifications, et oublie de lancer les tests {round(100 * (1 - SELF_TEST))} fois sur cent. **Ces deux taux sont supposés.** Ce qui est mesuré, c'est la suite :

| Erreurs que le modèle n'a pas vues | Corrigées avant la fin |
|---|---|
| Copilot normal | {held['normal'][0]} sur {held['normal'][1]} |
| Boîte à outils, contrôle final | **{held['boite'][0]} sur {held['boite'][1]}** |

Les deux totaux diffèrent un peu : pour « Réparer la CI », le chemin n'est pas le même, donc les erreurs tirées au sort non plus.

C'est ce qui explique l'écart de réussite sur les modifications de code. Il faut un test dans le projet : sans test, une erreur passe des deux côtés.

## Ce que ces tests ne disent pas

Ils prouvent que **l'outillage** marche : la bonne information arrive au modèle, les erreurs vues par un test sont renvoyées, le prix baisse. Ils ne mesurent pas l'**intelligence** du modèle. Pour cela, il faut de vrais essais : niveau 4 du [plan de test](../PLAN-DE-TEST.md).

## Les fiches

{cards}
"""
    return page, fiches, {name: chart(rows, theme) for name, theme in THEMES.items()}


SIZE = "les noms, les valeurs, la taille des fichiers, les autres fichiers lus, l'erreur du modèle"
VARIES = dict.fromkeys(TASKS, SIZE)
VARIES.update(ParametreSites="le nombre de sites (3 à 8), les dérogations, les valeurs, l'erreur du modèle", AjoutTests="le nombre de cas (3 à 9), le pas d'arrondi, l'erreur du modèle", MajDocument="la longueur (15 à 90 parties), la place des deux valeurs, l'erreur du modèle",
              EcartsConfig="le nombre de paramètres (60 à 900) et d'écarts (2 à 12)", Journal="le nombre de lignes (3 000 à 40 000), les modules, les erreurs", Exigences="le nombre d'exigences (80 à 700) et de manques (1 à 15)",
              RelireDocument="la longueur (20 à 160 sections), le nombre de défauts (2 à 8), leur place", RevueCode="la taille du changement, la place de la faute", Architecture="les 3 à 7 fichiers lus, leur ordre",
              ChercherTicket="le nombre de tickets (30 à 300), leur longueur, la place du mot, les pages, le total annoncé ou non", CompterTickets="le nombre de tickets, les filtres, les pages, le total annoncé ou non",
              LireWiki="la longueur de la page (8 à 60 parties), la place du tableau, l'ancien tableau présent une fois sur deux", CauseEchec="la longueur du journal (150 à 4 000 lignes), le type d'erreur (C#, npm, pytest, Bicep, C), sa place", ReparerCI="le journal, les versions, le nombre de fichiers YAML (2 à 4), l'erreur du modèle")
CHECKS = dict.fromkeys(TASKS, "chaque fichier contient la bonne correction, sans oubli")
CHECKS.update(ParametreSites="tous les sites sont changés, sauf ceux en dérogation", AjoutTests="un test par cas du tableau, avec la valeur attendue", EcartsConfig="la liste exacte, sans manque ni ajout", Journal="le bon module et le bon nombre",
              Exigences="la liste exacte, sans manque ni ajout", RelireDocument="toutes les sections fautives, et aucune autre", RevueCode="la ligne fautive est nommée", Architecture="le début et la fin de chaque fichier sont arrivés au modèle",
              ChercherTicket="le bon numéro et la phrase exacte", CompterTickets="le bon nombre et le bon ticket le plus ancien", LireWiki="les deux valeurs en vigueur", CauseEchec="la ligne exacte de la cause", ReparerCI="la cause est trouvée, et tous les YAML ont la bonne version")


def options(args=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--credits", type=int, default=12800, help="budget du mois, par personne")
    parser.add_argument("--jours", type=int, default=21)
    parser.add_argument("--mois", type=int, default=100, help="mois simules par metier")
    parser.add_argument("--ecrire", action="store_true")
    return parser.parse_args(args)


if __name__ == "__main__":
    x = options()
    page, fiches, images = report(x)
    if x.ecrire:
        for path, content in {HERE / "METIERS.md": page, HERE / "FICHES.md": fiches, **{HERE.parent / f"mesures/images/metiers-{n}.svg": i for n, i in images.items()}}.items():
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(content)
        print("METIERS.md, FICHES.md et les images sont ecrits.")
    else:
        sys.stdout.reconfigure(encoding="utf-8")
        print(page[page.index("Relecture automatique"):page.index("## Ce que fait")])
