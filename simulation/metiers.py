"""Un mois de travail pour 15 metiers d'une entreprise industrielle. Chaque personne a son propre plafond de 12 800 credits.

  python simulation/metiers.py                        les tableaux
  python simulation/metiers.py --ecrire               ecrit METIERS.md, FICHES.md et les images
  python simulation/metiers.py --credits 1900         un autre budget par personne

Mesure : les credits et la reussite de chaque demande (essais-metiers.json, variantes 601 a 700, vrai moteur Copilot, faux modele).
Suppose : ce que fait chaque metier dans sa journee. A changer ici, dans PROFILES.
"""
import argparse, copy, functools, json, math, random, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "mesures")]
from demandes import ERROR, SELF_TEST, TASKS
from fidelite import MODELS, REVIEW, poisson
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


def heavy(p):
    """Usage intensif : deux fois plus de demandes, deux fois plus longues, et le modele fort deux fois plus souvent."""
    q = copy.copy(p)
    q.asks, q.size, q.strong = p.asks * 2, p.size * 2, min(1, p.strong * 2)
    return q


def month(p, x, rng, setting, strong, review, top="fort"):
    """Credits par jour. `review` : niveau de relecture automatique et nombre de passages, ou None."""
    days = []
    for _ in range(x.jours):
        spent = 0
        for _ in range(poisson(p.asks, rng)):
            task = rng.choices(list(p.tasks), p.tasks.values())[0]
            size = min(20, max(1, round(rng.lognormvariate(math.log(p.size), 0.8))))
            spent += cost(task, setting, rng.randrange(len(RUNS[task]["boite"])), size, top if rng.random() < strong else "rapide")
        for _ in range(poisson(p.pulls / 5 * review[1], rng) if review else 0):
            middle, low, high = REVIEW[review[0]]
            spent += min(high, max(low, rng.lognormvariate(math.log(middle) - 0.245, 0.7)))
        days.append(spent)
    return days


def simulate(p, x, setting=None, strong=1, review=None, top="fort"):
    """Moyenne de x.mois mois. Sans reglage donne : un des trois reglages normaux, au hasard, selon le poste."""
    rng, totals, ends = random.Random(p.name), [], []
    for _ in range(x.mois):
        days = month(p, x, rng, setting or rng.choice(list(NORMAL)), p.strong * strong, review, top)
        totals.append(sum(days))
        left = x.credits
        for i, d in enumerate(days):
            left -= d
            if left < 0:
                break
        ends.append(i + 1 if left < 0 else None)
    totals.sort()
    return {"mois": sum(totals) / len(totals), "bas": totals[len(totals) // 10], "haut": totals[len(totals) * 9 // 10], "vide": sum(e is not None for e in ends) / len(ends), "jour": sorted(e or x.jours + 1 for e in ends)[len(ends) // 2]}


def levers():
    """La consommation d'un developpeur C#, en dollars par mois, avec un seul changement a la fois."""
    p, x = PROFILES[0], options([])
    dollars = lambda *how: simulate(p, x, *how)["mois"] / 100
    today, light = ("equilibre", 1.5), ("lite", 1)
    return p.name, [("Aujourd'hui, relectures comprises", dollars(None, 1, today)), ("Boîte à outils seule", dollars("boite", 1, today)), ("Modèle fort deux fois moins", dollars(None, 0.5, today)), ("Relectures en « Lite », une par demande", dollars(None, 1, light)), ("Les trois ensemble", dollars("boite", 0.5, light))]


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
    """Par metier : [aujourd'hui, boite a outils, et modele fort deux fois moins] pour chaque usage, et les relectures."""
    rows = []
    for p in PROFILES:
        three = lambda q, top="fort": [simulate(q, x, None, 1, None, top), simulate(q, x, "boite", 1, None, top), simulate(q, x, "boite", 0.5, None, top)]
        reviews = [simulate(p, x, None, 1, ("equilibre", 1.5)), simulate(p, x, "boite", 1, ("lite", 1))] if p.pulls else None
        rows.append((p, three(p), three(heavy(p)), three(heavy(p), "opus"), reviews))
    return rows


def price(setting, size, model):
    """Credits d'une demande moyenne, tous metiers confondus."""
    shares = {t: sum(p.tasks.get(t, 0) for p in PROFILES) for t in TASKS}
    settings = [setting] if setting else list(NORMAL)
    return sum(n * sum(cost(t, s, i, size, model) for i in range(0, 100, 5) for s in settings) for t, n in shares.items()) / (20 * len(settings) * sum(shares.values()))


def whole(n):
    return f"{round(n, -1 if n < 1000 else -2):,.0f}".replace(",", "\u00a0")


def less(a, b):
    return f"-{round(100 * (1 - b / a))} %"


def chart(rows, x, theme):
    top, x0, step = 120, 218, 36
    scale = 500 / (max(r[2][0]["mois"] for r in rows) * 1.02)
    body = [text(24, 34, "Usage intensif : crédits par mois et par personne", theme, 18, weight=600), text(24, 56, "Simulation. Chacun a son propre plafond : au-delà du trait, Copilot s'arrête.", theme, 13, True)]
    left = 24
    for name, color in (("Aujourd'hui", theme["normal"]), ("Boîte à outils", theme["rest"]), ("Et modèle fort deux fois moins souvent", theme["tool"])):
        body += [bar(left, 72, 14, 12, color), text(left + 20, 83, name, theme, 12, True)]
        left += 34 + 7.2 * len(name)
    limit, bottom = x0 + x.credits * scale, top + step * len(rows)
    body += [f'<line x1="{limit:.0f}" x2="{limit:.0f}" y1="{top - 4}" y2="{bottom - 4}" stroke="{theme["soft"]}" stroke-width="1.5" stroke-dasharray="6 4"/>', text(limit, top - 10, f"plafond : {whole(x.credits)}", theme, 12, True, anchor="middle")]
    for i, (p, _, use, *_) in enumerate(sorted(rows, key=lambda r: -r[2][0]["mois"])):
        y = top + step * i
        body.append(text(x0 - 12, y + 18, p.name, theme, 13, weight=500, anchor="end"))
        for j, (r, color) in enumerate(zip(use, (theme["normal"], theme["rest"], theme["tool"]))):
            body.append(bar(x0, y + 9 * j, max(2, r["mois"] * scale), 7, color))
        body.append(text(x0 + use[0]["mois"] * scale + 8 + (12 if 0 < limit - x0 - use[0]["mois"] * scale < 90 else 0), y + 18, f"{whole(use[0]['mois'])} → {whole(use[2]['mois'])}", theme, 12, weight=600))
    return svg(840, bottom + 8, theme, "Crédits par mois et par métier en usage intensif, avec le plafond de chacun", body)


def report(x):
    rows = results(x)
    good = {s: [sum(v) for v in zip(*(count(t, s) for t in TASKS))] for s in ("normal", "boite")}
    held = caught()
    runs = f"{good['boite'][1] + good['normal'][1]:,}".replace(",", "\u00a0")
    part = lambda r: f"{number(100 * r['mois'] / x.credits, 0)} %"
    stop = lambda r: f"**{whole(r['mois'])}** (arrêt vers le jour {r['jour']})" if r["jour"] <= x.jours else whole(r["mois"]) + (f" ({round(100 * r['vide'])} mois sur 100 dépassent)" if r["vide"] >= 0.05 else "")
    table = "\n".join(f"| **{p.name}** : {p.day} | {whole(a['mois'])} ({part(a)}) | {whole(b['mois'])} | {less(a['mois'], b['mois'])} | {whole(c['mois'])} | {less(a['mois'], c['mois'])} |" for p, (a, b, c), *_ in rows)
    hard = "\n".join(f"| {p.name} | {stop(a)} | {stop(b)} | {stop(c)} |" for p, _, (a, b, c), *_ in rows)
    opus = "\n".join(f"| {p.name} | {stop(a)} | {stop(b)} | {stop(c)} |" for p, _, _, (a, b, c), _ in rows if a["jour"] <= x.jours or a["vide"] >= 0.05)
    over = lambda k, i: sum(r[k][i]["jour"] <= x.jours for r in rows)
    pulls = "\n".join(f"| {p.name} | {p.pulls} | {whole(now[0]['mois'])} | {whole(r[0]['mois'])} ({part(r[0])}) | {whole(r[1]['mois'])} ({part(r[1])}) |" for p, now, _, _, r in rows if r)
    ranges = "\n".join(f"| {p.name} | " + " | ".join(less(simulate(p, x, s)["mois"], now[1]["mois"]) for s in NORMAL) + " |" for p, now, *_ in rows)
    work = "\n".join(f"| {p.name} | {number(p.asks, 0)} | {round(100 * p.strong)} % | ×{p.size} | " + ", ".join(f"{TASKS[t].title.lower()} ({n} %)" for t, n in p.tasks.items()) + " |" for p in PROFILES)
    models = (("Haiku 5.5, GPT-6 Luna", "rapide"), ("Sonnet 5.5", "fort"), ("Opus 5.5", "opus"), ("Fable 5.2", "fable"))
    daily = lambda s, size, m: (lambda n: whole(n) if n >= 100 else f"{n:.0f}")(x.credits / price(s, size, m) / x.jours)
    buys = "\n".join(f"| {name} | " + " | ".join(f"{daily(None, size, m)} → **{daily('boite', size, m)}**" for size in (2, 10)) + " |" for name, m in models)
    page = f"""# Quinze métiers, {whole(x.credits)} crédits par personne

Page écrite par `metiers.py --ecrire`. Ne pas la modifier à la main.

**{runs} conversations dans le vrai moteur de Copilot, avec un faux modèle : aucun crédit dépensé.** Le détail de chaque test est dans [les fiches](FICHES.md).

## Ce que veulent dire {whole(x.credits)} crédits

| | Crédits par personne et par mois | En dollars |
|---|---|---|
| Inclus dans Copilot Business | 1 900 | 19 $ |
| Inclus dans Copilot Enterprise | 3 900 | 39 $ |
| **Votre chiffre** | **{whole(x.credits)}** | **{number(x.credits / 100, 0)} $** |

- **Un crédit vaut 0,01 $.** {whole(x.credits)} crédits, c'est environ {whole(x.credits / x.jours)} par jour de travail, soit {number(x.credits / x.jours / 100, 2)} $.
- **Ce n'est pas le montant inclus dans une licence.** Les crédits inclus sont mis en commun par l'entreprise. {whole(x.credits)} par personne ressemble donc à un [budget par utilisateur](https://docs.github.com/en/copilot/concepts/billing-and-usage/organizations-and-enterprises/budgets), réglé par un administrateur. À lui faire confirmer.
- **C'est un arrêt net.** Ce budget compte tout ce que la personne consomme, crédits inclus compris. Une fois vide, Copilot s'arrête pour elle jusqu'au 1er du mois suivant (minuit UTC). Rien ne se reporte.
- **Le budget d'un collègue ne change pas le vôtre**, mais l'entreprise peut avoir une limite globale en plus.
- **Les suggestions pendant la frappe restent gratuites et illimitées**, même budget vide.

Sources : [facturation](https://docs.github.com/en/copilot/concepts/billing-and-usage/organizations-and-enterprises/billing), [prix des modèles](https://docs.github.com/en/copilot/reference/copilot-billing/models-and-pricing).

### Combien de demandes par jour ?

Avec {whole(x.credits)} crédits pour {x.jours} jours, si tout va au même modèle. Aujourd'hui → avec la boîte à outils.

| Modèle | Demandes courtes | Longues (×5) |
|---|---|---|
{buys}

**Le choix du modèle compte bien plus que tout le reste** : avec un modèle rapide, le plafond est presque hors d'atteinte.

## Usage courant

| Métier | Aujourd'hui (part du plafond) | Boîte à outils | Écart | Et modèle fort 2 fois moins | Écart |
|---|---|---|---|---|---|
{table}

**Personne n'approche son plafond.** Le gain ici, c'est de l'argent pour l'entreprise, ou de la place pour utiliser un modèle fort plus souvent.

## Usage intensif

Deux fois plus de demandes, deux fois plus longues, et le modèle fort (Sonnet) deux fois plus souvent.

<picture>
<source media="(prefers-color-scheme: dark)" srcset="../mesures/images/metiers-sombre.svg">
<img alt="Crédits par mois et par métier, en usage intensif" src="../mesures/images/metiers-clair.svg" width="100%">
</picture>

| Métier | Aujourd'hui | Boîte à outils | Et modèle fort 2 fois moins |
|---|---|---|---|
{hard}

Métiers bloqués avant la fin du mois : **{over(2, 0)} aujourd'hui, {over(2, 1)} avec la boîte à outils, {over(2, 2)} avec le modèle fort deux fois moins souvent.**

### Le même usage, avec Opus à la place de Sonnet

Seuls les métiers qui risquent de dépasser sont montrés.

| Métier | Aujourd'hui | Boîte à outils | Et Opus 2 fois moins |
|---|---|---|---|
{opus}

Métiers bloqués : **{over(3, 0)} aujourd'hui, {over(3, 1)} avec la boîte à outils, {over(3, 2)} avec Opus deux fois moins souvent.**

## Les relectures automatiques de pull requests

Environ 150 crédits chacune au niveau par défaut, 25 en *Lite*. **Qui paie ?**

- **Jusqu'au 29 décembre 2026**, si l'administrateur n'a rien choisi : l'auteur de la pull request, sur son propre plafond.
- **À partir du 30 décembre 2026**, si rien n'est choisi : [l'organisation](https://github.blog/changelog/2026-11-25-copilot-code-review-billing-will-default-to-the-organization/). Le plafond de la personne n'est plus touché, mais l'entreprise paie toujours.

Usage courant, quand la personne paie :

| Métier | Pull requests par semaine | Sans relecture | Relecture par défaut, 1,5 passage | Boîte à outils, *Lite*, 1 passage |
|---|---|---|---|---|
{pulls}

## L'économie dépend du poste

Usage courant, boîte à outils seule, comparée à trois façons dont Copilot est réglé aujourd'hui.

**Pourquoi moins que dans [l'étude](../ETUDE.md) ?** L'étude mesure des demandes courtes. Ici, une demande est supposée une à quatre fois plus longue, pour se rapprocher d'une vraie journée. Le gain porte surtout sur le début de chaque demande : plus elle est longue, plus il se dilue.

| Métier | {' | '.join(n[0].upper() + n[1:] for n in NORMAL.values())} |
|---|---|---|---|
{ranges}

## Ce que fait chaque métier

| Métier | Demandes par jour | Modèle fort | Longueur | Demandes |
|---|---|---|---|---|
{work}

## Limites

- **Les habitudes sont des suppositions** : nombre de demandes, longueur, part du modèle fort. Elles se changent en haut de `metiers.py`. « Intensif » aussi.
- Le faux modèle fait les mêmes gestes des deux côtés. Un vrai modèle peut se tromper autrement, et un modèle fort écrit souvent plus.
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

**Pas de triche** : les variantes 1 à 500 ont servi à la mise au point et aux versions précédentes. Les chiffres ci-dessous viennent des variantes 601 à 700, jamais vues avant.

| N° | Test | Copilot bien réglé | Boîte à outils | Taux prouvé | Crédits, sans | Crédits, avec | Écart |
|---|---|---|---|---|---|---|---|
{lines}
| | **Total** | **{good['normal'][0]} / {good['normal'][1]}** | **{good['boite'][0]} / {good['boite'][1]}** | **{number(100 * sure(*good['boite']), 1)} %** | | | |

- **Taux prouvé** : limite basse à 95 % (méthode de Wilson), pour la boîte à outils.
- **Crédits** : moyenne des cent essais, modèle rapide. Sans : de « bien réglé » à « 95 outils », le réglage de nos premiers essais dans VS Code.
- **Seuil** : un test passe à partir de 95 réussites sur 100, et s'il coûte moins que Copilot bien réglé.

## Les erreurs du modèle

Le faux modèle se trompe dans {round(100 * ERROR)} % des modifications, et oublie de lancer les tests {round(100 * (1 - SELF_TEST))} fois sur cent. **Ces deux taux sont supposés.** Ce qui est mesuré, c'est la suite :

| Erreurs que le modèle n'a pas vues | Corrigées avant la fin |
|---|---|
| Copilot bien réglé | {held['normal'][0]} sur {held['normal'][1]} |
| Boîte à outils, contrôle final | **{held['boite'][0]} sur {held['boite'][1]}** |

Les deux totaux diffèrent un peu : pour « Réparer la CI », les réponses du serveur ne sont pas les mêmes, donc les erreurs tirées au sort non plus.

C'est ce qui explique l'écart de réussite sur les modifications de code. Il faut un test dans le projet : sans test, une erreur passe des deux côtés.

## Ce que ces tests ne disent pas

Ils prouvent que **l'outillage** marche : la bonne information arrive au modèle, les erreurs vues par un test sont renvoyées, le prix baisse. Ils ne mesurent pas l'**intelligence** du modèle. Pour cela, il faut de vrais essais : niveau 4 du [plan de test](../PLAN-DE-TEST.md).

## Les fiches

{cards}
"""
    return page, fiches, {name: chart(rows, x, theme) for name, theme in THEMES.items()}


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
        print(page[page.index("## Ce que veulent"):page.index("## Ce que fait")])
