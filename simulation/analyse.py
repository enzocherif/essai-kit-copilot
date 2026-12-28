"""Les calculs et les schemas de l'etude.

  etude.json             2 000 cas, 7 reglages, faux modele          etude-suite.json       60 conversations de dix demandes, faux modele
  etude-vrai.json        les memes demandes, un vrai petit modele     etude-factures.json    25 vraies factures
  etude-sous-agent.json  l'ancien sous-agent, retire depuis

  python simulation/analyse.py              les tableaux
  python simulation/analyse.py --ecrire     ecrit les images et remplit les chiffres de ETUDE.md
"""
import json, math, random, re, statistics, sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(HERE), str(ROOT / "mesures")]
from demandes import TASKS
import dessins
from statistiques import THEMES, bar, number, svg, text

PRICES = {"rapide": (12.5, 1, 50), "fort": (250, 10, 1000), "opus": (500, 20, 2000)}  # nouveau, relu du cache, ecrit : credits par million
ARMS = {"normal": "Copilot, tout branché", "peu": "Copilot bien réglé", "court": "+ liste d'outils courte", "filtre": "+ filtre MCP", "terminal": "Boîte à outils",
        "sansconsigne": "Boîte à outils sans les règles", "sanscontrole": "Boîte à outils sans le contrôle final"}
MCP = [n for n, c in TASKS.items() if c.server]
CODE = [n for n in TASKS if n not in MCP]


def load(name):
    path = HERE / name
    cases = defaultdict(dict)
    for r in json.loads(path.read_text(encoding="utf-8")) if path.exists() else []:
        cases[r["demande"], r["graine"]][r["bras"]] = r
    return cases


def cost(row, prices="rapide", size=1, warm=False, cache=True):
    """L'equation : ce qui est nouveau est paye plein tarif, tout le debut est relu du cache a chaque appel suivant.

    size : repete les etapes du milieu, pour une demande plus longue. warm : le debut est deja dans le cache. cache=False : rien n'est jamais relu."""
    new, cached, out = PRICES[prices]
    if not cache:
        cached = new
    calls = row["appels"]
    calls = calls[:1] + calls[1:-1] * size + calls[-1:] if len(calls) > 1 else calls
    held, total, seen = [0, 0], 0, set()
    for who, fresh, wrote in calls:
        first = who not in seen
        seen.add(who)
        prefix = min(fresh, row["catalogue"] + row["consignes"] if who == 0 else fresh * 0.95) if first and warm else 0
        total += (held[who] * cached + prefix * cached + (fresh - prefix) * new + wrote * out) / 1e6
        held[who] += fresh
    return total


def pairs(cases, a, b, names=None, **how):
    """Le meme cas, avec deux bras."""
    return [(cost(x[a], **how), cost(x[b], **how)) for (name, _), x in sorted(cases.items()) if (names is None or name in names) and a in x and b in x]


def gain(values):
    return 1 - sum(b for _, b in values) / sum(a for a, _ in values)


def spread(cases, a, b, names=None, rounds=2000, value=None, **how):
    """Intervalle a 95 % de l'economie. On retire au sort des TYPES de demandes, pas des cas : cent variantes d'une meme demande se ressemblent."""
    value = value or (lambda row: cost(row, **how))
    groups = defaultdict(list)
    for (name, _), x in sorted(cases.items()):
        if (names is None or name in names) and a in x and b in x:
            groups[name].append((value(x[a]), value(x[b])))
    kinds, dice = [(sum(p for p, _ in v), sum(q for _, q in v)) for v in groups.values()], random.Random(1)
    found = []
    for _ in range(rounds):
        some = [kinds[dice.randrange(len(kinds))] for _ in kinds]
        found.append(1 - sum(q for _, q in some) / sum(p for p, _ in some))
    found.sort()
    return found[int(rounds * 0.025)], found[int(rounds * 0.975)]


def wins(values):
    return sum(b < a for a, b in values), len(values)


def success(cases, arm, names=None):
    rows = [x[arm] for (name, _), x in cases.items() if arm in x and (names is None or name in names)]
    return sum(not r["defauts"] for r in rows), len(rows)


def low(good, n):
    z, s = 1.96, good / n
    return (s + z * z / 2 / n - z * math.sqrt(s * (1 - s) / n + z * z / 4 / n ** 2)) / (1 + z * z / n)


def shares(cases, arm, prices="rapide", size=1):
    """Ou part l'argent : liste d'outils, consignes, ce que Copilot a lu, ce que le modele a ecrit."""
    new, cached, out = PRICES[prices]
    parts = defaultdict(float)
    for x in cases.values():
        r = x.get(arm)
        if not r:
            continue
        calls = r["appels"][:1] + r["appels"][1:-1] * size + r["appels"][-1:]
        main = [c for c in calls if c[0] == 0]
        n = len(main)
        parts["outils"] += r["catalogue"] * (new + cached * (n - 1))
        parts["consignes"] += r["consignes"] * (new + cached * (n - 1))
        parts["ecrit"] += sum(c[2] for c in calls) * out
        parts["total"] += cost(r, prices, size) * 1e6
    parts["lu"] = parts["total"] - parts["outils"] - parts["consignes"] - parts["ecrit"]
    return {k: v / parts["total"] for k, v in parts.items() if k != "total"}


def breakeven(start, turns, answer, summary, extra, prices="rapide"):
    """Apres combien d'appels un sous-agent devient-il moins cher ? start : son depart. answer : la reponse du serveur. summary : ce qu'il en rend. extra : appels de plus."""
    new, cached, _ = PRICES[prices]
    more = start * (new + cached * turns) + summary * new + answer * (new + cached) - answer * new
    return more / (cached * (answer - summary)) if answer > summary else math.inf


# ---------------------------------------------------------------- schemas

def box(x, y, w, h, theme, lines, fill=None, size=13, stroke=None, strong=True):
    """Un rectangle avec une a trois lignes de texte centrees."""
    color = {"surface": theme["surface"]} if fill is None else {}
    out = [f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="8" fill="{fill or color["surface"]}" stroke="{stroke or theme["box"]}" stroke-width="1.5"/>']
    top = y + h / 2 - (len(lines) - 1) * 8.5 + 4.5
    for i, line in enumerate(lines):
        out.append(text(x + w / 2, top + 17 * i, line, theme, size if i == 0 else size - 1, soft=i > 0, weight=600 if i == 0 and strong else 400, anchor="middle"))
    return out


def arrow(x1, y1, x2, y2, theme, label="", side=0, color=None):
    angle = math.atan2(y2 - y1, x2 - x1)
    a, b = (x2 - 8 * math.cos(angle - 0.45), y2 - 8 * math.sin(angle - 0.45)), (x2 - 8 * math.cos(angle + 0.45), y2 - 8 * math.sin(angle + 0.45))
    c = color or theme["soft"]
    out = [f'<line x1="{x1:g}" y1="{y1:g}" x2="{x2:g}" y2="{y2:g}" stroke="{c}" stroke-width="1.6"/>', f'<path d="M{x2:g} {y2:g}L{a[0]:.1f} {a[1]:.1f}L{b[0]:.1f} {b[1]:.1f}z" fill="{c}"/>']
    if label:
        out.append(text((x1 + x2) / 2 + side, (y1 + y2) / 2 - 7, label, theme, 12, True, anchor="middle"))
    return out


def seg(x, y, w, h, color, opacity=1):
    return f'<rect x="{x:.1f}" y="{y:g}" width="{max(w - 1.5, 1):.1f}" height="{h}" rx="2" fill="{color}" opacity="{opacity}"/>'


def picture_calls(theme, cases):
    """Ce que Copilot envoie a chaque aller-retour : tout, encore et encore. Moyennes mesurees, demandes d'au moins quatre allers-retours."""
    body = [text(24, 34, "Ce que Copilot envoie au modèle, aller-retour après aller-retour", theme, 18, weight=600),
            text(24, 56, "Largeur : nombre de tokens. Foncé : payé plein tarif. Clair : déjà envoyé, moins cher, mais repayé à chaque fois.", theme, 12.5, True)]
    x0, y, sizes = 150, 84, []
    for key, name, arm in (("normal", "Copilot bien réglé", "peu"), ("tool", "Boîte à outils", "terminal")):
        rows = [x[arm] for x in cases.values() if min(len(x[a]["appels"]) for a in ("peu", "terminal")) >= 4]
        mean = lambda f: statistics.mean(map(f, rows))
        tools, rules = mean(lambda r: r["catalogue"]), mean(lambda r: r["consignes"])
        sizes.append((key, name, tools, rules, [mean(lambda r: r["appels"][0][1]) - tools - rules, *(mean(lambda r: r["appels"][i][1]) for i in (1, 2, 3))]))
    scale = 570 / max(t + c + sum(more) for *_, t, c, more in sizes)
    for key, name, tools, rules, steps_ in sizes:
        body.append(text(24, y + 6, name, theme, 14, weight=600))
        y += 18
        grown = 0
        for i, more in enumerate(steps_):
            x, fade = x0, 1 if i == 0 else 0.28
            body.append(text(x0 - 12, y + 15, f"envoi {i + 1}", theme, 12.5, True, anchor="end"))
            for size, color, shade in ((tools, theme[key], fade), (rules, theme["soft"], fade), (grown, theme["ink"], 0.28), (more, theme["ink"], 1)):
                if size:
                    body.append(seg(x, y, size * scale, 20, color, shade))
                x += size * scale
            if i == 0:
                body.append(text(x0 + tools * scale / 2, y + 15, "liste d'outils" if tools * scale > 100 else "outils", {**theme, "ink": "#ffffff"}, 12, weight=600, anchor="middle"))
            if i == 3:
                body.append(text(x + 8, y + 15, f"{whole(100 * round((tools + rules + grown + more) / 100))} tokens", theme, 12, True))
            grown += more
            y += 26
        y += 22
    for x, color, label in ((24, theme["normal"], "liste d'outils (sans)"), (186, theme["tool"], "liste d'outils (avec)"), (348, theme["soft"], "consignes"), (446, theme["ink"], "votre demande, le code lu, les réponses")):
        body += [f'<rect x="{x}" y="{y - 6}" width="12" height="12" rx="3" fill="{color}"/>', text(x + 18, y + 5, label, theme, 12.5, True)]
    return svg(840, y + 22, theme, "À chaque aller-retour, Copilot renvoie la liste d'outils, les consignes et toute la conversation", body)


def picture_method(theme, counts):
    body = [text(24, 34, "L'expérience : le même cas, avec chaque réglage", theme, 18, weight=600)]
    body += box(24, 74, 150, 74, theme, ["Un cas tiré au sort", "fichiers, données", "la réponse est connue"]) + arrow(174, 111, 214, 111, theme)
    body += box(214, 60, 190, 102, theme, ["7 réglages", "de « tout branché »", "à « boîte à outils »,", "une pièce à la fois"], stroke=theme["tool"]) + arrow(404, 111, 444, 111, theme)
    body += box(444, 74, 150, 74, theme, ["Le vrai Copilot", "ligne de commande,", "sans compte ni crédit"]) + arrow(594, 111, 634, 111, theme)
    body += box(634, 74, 142, 74, theme, ["Contrôle", "réponse juste ?", "combien de crédits ?"])
    body += arrow(500, 148, 500, 196, theme) + arrow(538, 196, 538, 148, theme)
    body += box(300, 196, 220, 60, theme, ["Faux modèle : le PRIX", f"{counts[0]} conversations"]) + box(536, 196, 240, 60, theme, ["Vrai petit modèle : la QUALITÉ", f"{counts[1]} conversations"], stroke=theme["normal"])
    body += [text(24, 216, "Faux modèle : mêmes gestes partout.", theme, 12.5, True), text(24, 234, "On mesure le prix, sans le hasard.", theme, 12.5, True), text(24, 252, "Vrai modèle : la qualité tient-elle ?", theme, 12.5, True)]
    return svg(800, 276, theme, "Le plan de l'expérience", body)


# ---------------------------------------------------------------- graphiques

def average(cases, arm, names, **how):
    values = [cost(x[arm], **how) for (name, _), x in cases.items() if name in names and arm in x]
    return sum(values) / len(values) if values else None


def chart_tasks(cases, theme):
    """Les vingt tests : du meilleur cas de Copilot normal au candidat retenu."""
    body = [text(24, 34, "Les vingt tests, un par un", theme, 18, weight=600), text(24, 56, "Crédits par demande. Cent cas par test, les mêmes pour chaque point.", theme, 13, True)]
    x0, top, wide = 300, 112, 440
    rows = sorted(TASKS, key=lambda n: -average(cases, "peu", [n]))
    most = max(average(cases, "normal", [n]) for n in TASKS)
    x = 24
    for name, color in (("Copilot, tout branché", theme["grid"]), ("Copilot bien réglé", theme["normal"]), ("Boîte à outils", theme["tool"])):
        body += [f'<circle cx="{x + 5}" cy="78" r="6" fill="{color}" stroke="{theme["soft"] if color == theme["grid"] else color}"/>', text(x + 18, 83, name, theme, 13, True)]
        x += 180
    for t in (0, 0.5, 1, 1.5):
        if t <= most:
            body += [f'<line x1="{x0 + t / most * wide:.0f}" x2="{x0 + t / most * wide:.0f}" y1="{top - 8}" y2="{top + 25 * len(rows)}" stroke="{theme["grid"]}"/>', text(x0 + t / most * wide, top + 25 * len(rows) + 16, number(t, 1), theme, 12, True, anchor="middle")]
    for i, n in enumerate(rows):
        y = top + 25 * i + 6
        a, b, c = (x0 + average(cases, arm, [n]) / most * wide for arm in ("normal", "peu", "terminal"))
        body += [text(x0 - 14, y + 4, TASKS[n].title, theme, 12.5, anchor="end"), f'<line x1="{c:.0f}" x2="{a:.0f}" y1="{y}" y2="{y}" stroke="{theme["box"]}" stroke-width="2"/>',
                 f'<circle cx="{a:.0f}" cy="{y}" r="5" fill="{theme["grid"]}" stroke="{theme["soft"]}"/>', f'<circle cx="{b:.0f}" cy="{y}" r="5.5" fill="{theme["normal"]}"/>', f'<circle cx="{c:.0f}" cy="{y}" r="5.5" fill="{theme["tool"]}"/>']
    return svg(800, top + 25 * len(rows) + 28, theme, "Crédits par demande pour les vingt tests", body)


def curve(points, color, wide=2.5, dash=""):
    return f'<polyline points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in points)}" fill="none" stroke="{color}" stroke-width="{wide}"{f" stroke-dasharray={chr(34)}{dash}{chr(34)}" if dash else ""}/>'


def chart_subagent(theme, start, turns, raw, slim, summary):
    """Cout, en credits, d'une reponse gardee dans la conversation, ou confiee a un sous-agent, selon le nombre d'appels qui suivent."""
    new, cached, _ = PRICES["rapide"]
    keep = lambda size, n: size * (new + cached * n) / 1e6
    away = lambda size, n: (start * (new + cached * turns) + size * (new + cached) + summary * (new + cached * n)) / 1e6
    x0, y0, wide, high, last = 80, 340, 520, 240, 140
    most = 0.5
    X, Y = lambda n: x0 + n / last * wide, lambda v: y0 - v / most * high
    body = [text(24, 34, "Quand un sous-agent devient-il rentable ?", theme, 18, weight=600), text(24, 56, "Prix de la lecture d'une réponse de serveur, selon le nombre d'appels qui la traînent ensuite.", theme, 13, True)]
    for v in range(0, 6):
        body += [f'<line x1="{x0}" x2="{x0 + wide}" y1="{Y(v / 10):.0f}" y2="{Y(v / 10):.0f}" stroke="{theme["grid"]}"/>', text(x0 - 10, Y(v / 10) + 4, number(v / 10, 1), theme, 12, True, anchor="end")]
    for n in range(0, last + 1, 20):
        body.append(text(X(n), y0 + 20, str(n), theme, 12, True, anchor="middle"))
    body.append(text(x0 + wide / 2, y0 + 42, "appels qui suivent dans la même conversation", theme, 12.5, True, anchor="middle"))
    N = range(0, last + 1, 2)
    lines = [(lambda n: keep(raw, n), theme["normal"], "", f"réponse brute, gardée ({raw / 1000:.0f} 000 tokens)"), (lambda n: away(raw, n), theme["normal"], "5 4", "réponse brute, sous-agent"),
             (lambda n: away(slim, n), theme["tool"], "5 4", "réponse filtrée, sous-agent"), (lambda n: keep(slim, n), theme["tool"], "", "réponse filtrée, gardée")]
    ends = []
    for f, color, dash, label in lines:
        inside = [n for n in N if f(n) <= most]
        body.append(curve([(X(n), Y(f(n))) for n in inside], color, 2.6, dash))
        if inside[-1] < last:
            body.append(text(X(inside[-1]) + 10, Y(f(inside[-1])) + 14, label, theme, 12))
        else:
            ends.append([Y(f(last)), label])
    cross = breakeven(start, turns, slim, summary, 0)
    body += [f'<circle cx="{X(cross):.0f}" cy="{Y(keep(slim, cross)):.0f}" r="6" fill="none" stroke="{theme["ink"]}" stroke-width="2"/>', text(X(cross), Y(keep(slim, cross)) - 14, f"{cross:.0f} appels", theme, 12.5, weight=600, anchor="middle")]
    first = breakeven(start, turns, raw, summary, 0)
    body += [f'<circle cx="{X(first):.0f}" cy="{Y(keep(raw, first)):.0f}" r="6" fill="none" stroke="{theme["ink"]}" stroke-width="2"/>', text(X(first) + 14, Y(keep(raw, first)) + 19, f"{first:.0f} appels", theme, 12.5, weight=600)]
    ends.sort()
    for i in range(1, len(ends)):
        ends[i][0] = max(ends[i][0], ends[i - 1][0] + 18)
    for y, label in ends:
        body.append(text(X(last) + 8, y + 4, label, theme, 12))
    return svg(860, y0 + 58, theme, "Prix d'une réponse de serveur, avec ou sans sous-agent", body)


def chart_length(theme):
    """L'economie quand la conversation s'allonge : mesuree, dix demandes a la suite."""
    x0, y0, wide, high, runs = 80, 330, 470, 230, load_suite()
    last = len(next(iter(runs.values()))["peu"]["credits"])
    body = [text(24, 34, "Plus la conversation est longue, plus le gain baisse", theme, 18, weight=600), text(24, 56, f"Économie depuis le début, face à Copilot avec les trois serveurs branchés. Mesuré sur {len(runs)} conversations.", theme, 13, True)]
    X, Y = lambda n: x0 + (n - 1) / (last - 1) * wide, lambda g: y0 - g / 0.6 * high
    for g in (0, 0.2, 0.4, 0.6):
        body += [f'<line x1="{x0}" x2="{x0 + wide}" y1="{Y(g):.0f}" y2="{Y(g):.0f}" stroke="{theme["grid"]}"/>', text(x0 - 10, Y(g) + 4, f"{round(100 * g)} %", theme, 12, True, anchor="end")]
    for n in range(1, last + 1):
        body.append(text(X(n), y0 + 20, str(n), theme, 12, True, anchor="middle"))
    body.append(text(x0 + wide / 2, y0 + 42, "demandes dans la même conversation", theme, 12.5, True, anchor="middle"))
    points = [(X(n), Y(suite_gain(runs, n))) for n in range(1, last + 1)]
    body += [curve(points, theme["tool"]), *[f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4.5" fill="{theme["tool"]}"/>' for x, y in points]]
    for n in (1, last):
        body.append(text(X(n) + (12 if n == last else 10), Y(suite_gain(runs, n)) - (0 if n == last else 10) + 4, f"−{round(100 * suite_gain(runs, n))} %", theme, 15, weight=600))
    return svg(800, y0 + 58, theme, "Économie selon la longueur de la conversation", body)


def load_suite():
    path, runs = HERE / "etude-suite.json", defaultdict(dict)
    for r in json.loads(path.read_text(encoding="utf-8")):
        runs[r["graine"]][r["bras"]] = r
    return runs


def suite_gain(runs, n, arm="terminal", base="peu", own=False):
    """Economie apres n demandes. own : celle de la n-ieme demande seulement."""
    spent = lambda x: x["credits"][n - 1] - (x["credits"][n - 2] if own and n > 1 else 0)
    return 1 - sum(spent(x[arm]) for x in runs.values()) / sum(spent(x[base]) for x in runs.values())


def chart_bills(theme):
    """L'equation contre la vraie facture, une conversation par point."""
    bills = json.loads((HERE / "etude-factures.json").read_text(encoding="utf-8"))
    x0, y0, side, most = 80, 372, 290, 1.2
    X, Y = lambda v: x0 + v / most * side, lambda v: y0 - v / most * side
    body = [text(24, 34, "L'équation, comparée à la vraie facture", theme, 18, weight=600), text(24, 56, "Un point : une vraie conversation. Sur la ligne : calcul parfait.", theme, 13, True)]
    for v in (0, 0.4, 0.8, 1.2):
        body += [f'<line x1="{x0}" x2="{x0 + side}" y1="{Y(v):.0f}" y2="{Y(v):.0f}" stroke="{theme["grid"]}"/>', text(x0 - 10, Y(v) + 4, number(v, 1), theme, 12, True, anchor="end"), text(X(v), y0 + 20, number(v, 1), theme, 12, True, anchor="middle")]
    body += [f'<line x1="{X(0):.0f}" y1="{Y(0):.0f}" x2="{X(most):.0f}" y2="{Y(most):.0f}" stroke="{theme["soft"]}" stroke-width="1.5"/>', text(x0 + side / 2, y0 + 42, "crédits facturés", theme, 12.5, True, anchor="middle"), text(x0 + 8, Y(most) + 16, "crédits calculés", theme, 12.5, True)]
    body += [f'<circle cx="{X(a):.1f}" cy="{Y(b):.1f}" r="5.5" fill="{theme["tool"]}" fill-opacity="0.75" stroke="{theme["surface"]}" stroke-width="1.5"/>' for a, b, _ in bills]
    x, (r2, real, found, each) = 440, fit()
    for i, (big, small) in enumerate(((f"{number(real)} → {number(found)}", "crédits, facture totale → total calculé"), (f"{round(100 * r2)} %", "des écarts de prix entre conversations expliqués"), (f"{round(100 * each)} %", "d'erreur moyenne sur une seule conversation"))):
        body += [text(x, 130 + 82 * i, big, theme, 26, weight=600), text(x, 152 + 82 * i, small, theme, 13, True)]
    return svg(800, y0 + 58, theme, "Crédits calculés et crédits facturés pour 25 vraies conversations", body)


def fit():
    bills = json.loads((HERE / "etude-factures.json").read_text(encoding="utf-8"))
    a, b = [x[0] for x in bills], [x[1] for x in bills]
    ma, mb = statistics.mean(a), statistics.mean(b)
    r2 = sum((x - ma) * (y - mb) for x, y in zip(a, b)) ** 2 / sum((x - ma) ** 2 for x in a) / sum((y - mb) ** 2 for y in b)
    return r2, sum(a), sum(b), statistics.mean(abs(y / x - 1) for x, y in zip(a, b))


# ---------------------------------------------------------------- les idees des autres, passees dans l'equation

def changed(row, read=1.0, wrote=1.0, more=0.0, base=0):
    """La meme conversation, avec les textes lus ou ecrits plus courts, des appels en plus, ou un debut plus lourd."""
    calls, before = [], {}
    for i, (who, fresh, out) in enumerate(row["appels"]):
        if who in before:
            said = min(fresh, before[who])  # ce que le modele vient d'ecrire revient dans la conversation, puis ce que Copilot a lu
            fresh = said * wrote + (fresh - said) * read
        elif who == 0:
            fresh += base
        before[who] = out
        calls.append([who, fresh, out * wrote])
    total = cost({**row, "appels": calls, "catalogue": row["catalogue"] + base})
    main = [c for c in calls if c[0] == 0]
    held = sum(c[1] for c in main) - main[-1][1] / 2
    return total + more * (held * PRICES["rapide"][1] + 150 * sum(PRICES["rapide"][1:]) + 150 * PRICES["rapide"][0]) / 1e6


IDEAS = [
    ("Compresser ce que le terminal et les fichiers renvoient (RTK, squeez, Headroom)", "60 % de texte lu en moins, sans aucune perte", dict(read=0.4)),
    ("… si le modèle relance une commande une fois sur deux", "même chose, plus un demi-appel", dict(read=0.4, more=0.5)),
    ("… s'il la relance à chaque fois", "même chose, plus un appel", dict(read=0.4, more=1)),
    ("Faire parler le modèle en style télégraphique (Caveman), mesure de JetBrains", "8,5 % de texte écrit en moins", dict(wrote=0.915)),
    ("… en comptant ses propres consignes", "même chose, plus 1 250 tokens au départ", dict(wrote=0.915, base=1250)),
    ("Fichier de consignes deux fois plus long", "1 200 tokens de plus au départ", dict(base=1200)),
    ("Brancher un serveur MCP de plus, brut", "9 700 tokens de catalogue en plus", dict(base=9700)),
    ("Un appel de moins par demande", "gestes groupés dans une commande", dict(more=-1)),
]


def ideas(cases):
    rows = []
    for name, supposed, how in IDEAS:
        found = []
        for arm in ("peu", "terminal"):
            both = [(cost(x[arm]), changed(x[arm], **how)) for x in cases.values()]
            found.append(gain(both))
        rows.append((name, supposed, *found))
    return rows


# ---------------------------------------------------------------- le vrai modele

def real_cost(row, prices="rapide"):
    """Meme equation, avec les tokens comptes par le vrai modele : [sous-agent ?, envoyes, ecrits, relus]."""
    new, cached, out = PRICES[prices]
    total, before = 0, 0
    for _, sent, wrote, _ in row["appels"]:
        if sent:  # 0 : appel coupe, puis repete
            again = min(before, sent)
            total += (again * cached + (sent - again) * new + wrote * out) / 1e6
            before = sent
    return total


FAMILIES = (("Code et fichiers", CODE), ("Serveur MCP", MCP), ("**Tout**", CODE + MCP))
CUT = "trop long"


def real_pairs(names=None, a="peu", b="terminal", cut=False, file="etude-vrai.json"):
    """Les cas faits avec les deux reglages. cut=False : sans ceux qu'une limite de temps a coupes, d'un cote ou de l'autre."""
    out = []
    for (name, _), x in sorted(load(file).items()):
        if (names is None or name in names) and a in x and b in x and (cut or not any(CUT in x[k]["defauts"] for k in (a, b))):
            out.append((x[a], x[b]))
    return out


def per_success(both):
    """Credits depenses pour une reponse juste : [avant, apres]."""
    return [sum(real_cost(p[k]) for p in both) / max(1, sum(not p[k]["defauts"] for p in both)) for k in (0, 1)]


def difference(both, rounds=4000):
    """Ecart de reussite, en points, et son intervalle a 95 %, en retirant au sort des types de demandes."""
    groups, dice = defaultdict(list), random.Random(1)
    for a, b in both:
        groups[a["demande"]].append((not b["defauts"]) - (not a["defauts"]))
    kinds, found = list(groups.values()), []
    for _ in range(rounds):
        some = [v for _ in kinds for v in kinds[dice.randrange(len(kinds))]]
        found.append(100 * sum(some) / len(some))
    found.sort()
    return 100 * sum(map(sum, kinds)) / len(both), found[int(rounds * 0.025)], found[int(rounds * 0.975)]


def mcnemar(both):
    """Reussites gagnees, perdues, et la probabilite d'un tel ecart par hasard (test exact)."""
    up, down = sum(bool(a["defauts"]) and not b["defauts"] for a, b in both), sum(not a["defauts"] and bool(b["defauts"]) for a, b in both)
    n = up + down
    return up, down, min(1, 2 * sum(math.comb(n, k) for k in range(min(up, down) + 1)) / 2 ** n) if n else 1


def real_table():
    rows, cases = [], load("etude-vrai.json")
    for label, names in FAMILIES:
        both = real_pairs(names)
        good = [sum(not p[k]["defauts"] for p in both) for k in (0, 1)]
        costs = [(real_cost(a), real_cost(b)) for a, b in both]
        each = per_success(both)
        rows.append([label, len(both), f"{good[0]} → {good[1]}", f"{number(statistics.mean(a for a, _ in costs))} → {number(statistics.mean(b for _, b in costs))}", percent(gain(costs)), f"{number(each[0])} → **{number(each[1])}**"])
    return table(["Demandes", "Cas", "Réponses justes", "Crédits par demande", "Écart", "Crédits par réponse juste"], rows)


def second_table():
    """Les deux petits modeles, l'un sous l'autre."""
    rows = []
    for label, file in (("Qwen3.5-4B", "etude-vrai.json"), ("gpt-oss-20b", "etude-vrai2.json")):
        both, every = real_pairs(file=file), real_pairs(file=file, cut=True)
        g, low_, high = paired_gain(both, real_cost)
        d, each = difference(both), per_success(both)
        rows.append([label, len(both), len(every) - len(both), " → ".join(str(sum(not p[k]["defauts"] for p in both)) for k in (0, 1)), f"{d[0]:+.0f} ({d[1]:+.0f} à {d[2]:+.0f})".replace("-", "−"), f"{percent(g)} ({number(100 * low_, 0)} à {number(100 * high, 0)})".replace("(-0 ", "(0 "), f"{number(each[0])} → **{number(each[1])}**"])
    return table(["Modèle", "Cas", "Cas coupés, non comptés", "Réponses justes", "Écart en points", "Écart de prix", "Crédits par réponse juste"], rows)


def chart_pairs(theme, title, about, data, price):
    """Reussite et prix, sur les memes cas. data : (famille, paires)."""
    body = [text(24, 34, title, theme, 18, weight=600), text(24, 56, about, theme, 13, True)]
    for x, name, color in ((24, "Sans la boîte à outils", theme["normal"]), (200, "Avec", theme["tool"])):
        body += [f'<rect x="{x}" y="72" width="12" height="12" rx="3" fill="{color}"/>', text(x + 18, 83, name, theme, 13, True)]
    x0, x1, wide = 160, 500, 210
    mean = lambda p, k: statistics.mean(price(v[k]) for v in p)
    most = max(mean(p, k) for _, p in data for k in (0, 1))
    body += [text(x0, 112, "Réponses justes", theme, 13, weight=600), text(x1, 112, "Crédits par demande", theme, 13, weight=600)]
    for i, (label, both) in enumerate(data):
        y = 124 + 62 * i
        body += [text(x0 - 14, y + 22, label, theme, 13, weight=600, anchor="end"), text(x0 - 14, y + 39, f"{len(both)} cas", theme, 12, True, anchor="end")]
        for k, color in ((0, theme["normal"]), (1, theme["tool"])):
            good, paid = sum(not p[k]["defauts"] for p in both) / len(both), mean(both, k)
            body += [bar(x0, y + 24 * k, good * wide, 21, color), text(x0 + good * wide + 7, y + 24 * k + 15, f"{round(100 * good)} %", theme, 13, weight=600), bar(x1, y + 24 * k, paid / most * wide, 21, color), text(x1 + paid / most * wide + 7, y + 24 * k + 15, number(paid), theme, 13, weight=600)]
    return svg(800, 124 + 62 * len(data) + 6, theme, title, body)


def chart_real(theme):
    return chart_pairs(theme, "Avec un vrai petit modèle", "Qwen3.5-4B, un modèle ouvert, dans Copilot en ligne de commande. Les mêmes cas des deux côtés.", [(label.strip("*"), real_pairs(names)) for label, names in FAMILIES], real_cost)


# ---------------------------------------------------------------- le vrai VS Code, un vrai compte

def vscode_pairs(names=None, same=False):
    """Les cas faits des deux cotes dans VS Code. same : seulement quand Copilot a choisi le meme modele."""
    out = []
    for (name, _), x in sorted(load("etude-vscode.json").items()):
        if (names is None or name in names) and {"sans", "avec"} <= set(x) and not (same and x["sans"]["modele"] != x["avec"]["modele"]):
            out.append((x["sans"], x["avec"]))
    return out


def paired_gain(both, price=lambda r: r["credits"], rounds=4000):
    """Economie, et son intervalle a 95 % en retirant au sort des types de demandes, puis des cas dans chaque type."""
    groups, dice = defaultdict(list), random.Random(1)
    for a, b in both:
        groups[a["demande"]].append((price(a), price(b)))
    kinds, found = list(groups.values()), []
    for _ in range(rounds):
        some = [v[dice.randrange(len(v))] for v in (kinds[dice.randrange(len(kinds))] for _ in kinds) for _ in v]
        found.append(gain(some))
    found.sort()
    return gain([v for k in kinds for v in k]), found[int(rounds * 0.025)], found[int(rounds * 0.975)]


SEEN = (("Code et fichiers", [n for n in CODE if n != "RelireDocument"]), ("Relire un document", ["RelireDocument"]), ("Serveur MCP", MCP), ("**Tout**", CODE + MCP))


def vscode_table():
    rows = []
    for label, names in SEEN:
        both = vscode_pairs(names)
        g, low_, high = paired_gain(both)
        good = [sum(not p[k]["defauts"] for p in both) for k in (0, 1)]
        paid = [statistics.mean(p[k]["credits"] for p in both) for k in (0, 1)]
        rows.append([label, len(both), f"{number(paid[0])} → **{number(paid[1])}**", f"{percent(g)} ({number(100 * low_, 0)} à {number(100 * high, 0)})", f"{good[0]} → {good[1]}", f"{sum(b['credits'] < a['credits'] for a, b in both)} sur {len(both)}"])
    return table(["Demandes", "Cas", "Crédits par demande", "Écart (intervalle à 95 %)", "Réponses justes", "Cas moins chers"], rows)


def vscode_detail():
    rows = []
    for n in TASKS:
        both = vscode_pairs([n])
        if both:
            paid = [statistics.mean(p[k]["credits"] for p in both) for k in (0, 1)]
            rows.append([TASKS[n].title, len(both), f"{number(paid[0])} → {number(paid[1])}", percent(1 - paid[1] / paid[0]), " → ".join(str(sum(not p[k]["defauts"] for p in both)) for k in (0, 1))])
    return table(["Demande", "Cas", "Crédits par demande", "Écart", "Réponses justes"], rows)


MODEL_NAMES = {"mai-code-2-flash": "MAI Code 2 Flash", "gpt-6-luna": "GPT-6 Luna"}


def cold(row):
    """Le meme essai, si rien n'avait ete dans le cache au premier envoi (ce que paie quelqu'un qui revient apres une pause)."""
    full = 10 if row["modele"].startswith("mai") else PRICES["rapide"][0]  # tarif lu dans les vraies factures de chaque modele
    return row["credits"] + row["appels"][0][1] * (full - PRICES["rapide"][1]) / 1e6


def vscode_checks():
    """Le meme resultat, regarde autrement."""
    both, same = vscode_pairs(), vscode_pairs(same=True)
    views = [("Tous les cas", both, None), ("Si le début n'était jamais déjà dans le cache", both, cold), ("Sans la relecture de document", [p for p in both if p[0]["demande"] != "RelireDocument"], None), ("Code et fichiers, sans la relecture de document", [p for p in vscode_pairs(CODE) if p[0]["demande"] != "RelireDocument"], None)]
    views += [(f"Seulement quand Copilot a pris {MODEL_NAMES.get(m, m)} des deux côtés", v, None) for m in sorted({p[0]["modele"] for p in same}) if len(v := [p for p in same if p[0]["modele"] == m]) >= 5]
    rows = []
    for label, some, price in views:
        g, low_, high = paired_gain(some, price or (lambda x: x["credits"]))
        rows.append([label, len(some), f"{percent(g)} ({number(100 * low_, 0)} à {number(100 * high, 0)})", " → ".join(str(sum(not p[k]["defauts"] for p in some)) for k in (0, 1))])
    return table(["On garde", "Cas", "Écart (intervalle à 95 %)", "Réponses justes"], rows)


def chart_vscode(theme):
    return chart_pairs(theme, "Dans le vrai VS Code, avec un vrai compte Copilot", "Les mêmes demandes des deux côtés, posées automatiquement pendant une nuit. Modèle choisi par Copilot.", [(label.strip("*"), vscode_pairs(names)) for label, names in SEEN], lambda r: r["credits"])


# ---------------------------------------------------------------- Haiku et Sonnet, un vrai compte Pro, Copilot en ligne de commande

NAMES = {"claude-haiku-5.5": "Haiku 5.5", "claude-sonnet-5.5": "Sonnet 5.5"}


def paid_rows(kind, version=12):
    path = HERE / "etude-reel.json"
    return [r for r in json.loads(path.read_text(encoding="utf-8")) if r["sorte"] == kind and r["version"] == version] if path.exists() else []


def paid_pairs(model, names=None, a="sans", b="avec", version=12):
    cases = defaultdict(dict)
    for r in paid_rows("seule", version):
        if r["modele"] == model and (names is None or r["demande"] in names):
            cases[r["demande"], r["graine"]][r["bras"]] = r
    return [(x[a], x[b]) for _, x in sorted(cases.items()) if a in x and b in x]


def paid_line(label, both):
    g, low_, high = paired_gain(both)
    paid = [statistics.mean(p[k]["credits"] for p in both) for k in (0, 1)]
    good = [sum(not p[k]["defauts"] for p in both) for k in (0, 1)]
    return [label, len(both), f"{number(paid[0])} → **{number(paid[1])}**", f"{percent(g)} ({number(100 * low_, 0)} à {number(100 * high, 0)})", f"{good[0]} → {good[1]}"]


def paid_table():
    rows = [paid_line(f"**{name}** : {label.strip("*").replace("Code", "code").replace("Tout", "tout")}", paid_pairs(model, names)) for model, name in NAMES.items() for label, names in SEEN if label != "Relire un document"]
    return table(["Modèle et demandes", "Cas", "Crédits par demande", "Écart (intervalle à 95 %)", "Réponses justes"], rows)


def paid_effort():
    haiku = "claude-haiku-5.5"
    return table(["Haiku, sur les mêmes cas", "Cas", "Crédits par demande", "Écart (intervalle à 95 %)", "Réponses justes"],
                 [paid_line("Réflexion basse, sans la boîte à outils", paid_pairs(haiku, b="sans+low")), paid_line("La boîte à outils", paid_pairs(haiku)), paid_line("La boîte à outils et réflexion basse", paid_pairs(haiku, b="avec+low"))])


TALKS = [("sans", 11, "Copilot, tel quel", "normal"), ("sans+fenetre", 12, "Copilot, fenêtre au tarif normal", "soft"), ("avec", 12, "Boîte à outils", "tool"), ("resume", 12, "Boîte à outils, résumé plus tôt", "ink")]


def talk_costs(arm, version, model="claude-haiku-5.5"):
    """Les conversations d'un reglage : {graine: [credits depenses apres chaque demande]}, et ses reponses."""
    rows = [r for r in paid_rows("longue", version) if r["bras"] == arm and r["modele"] == model]
    talks = defaultdict(dict)
    for r in rows:
        talks[r["graine"]][r["tour"]] = r["credits"]
    return {g: [sum(v[i] for i in range(1, n + 1)) for n in range(1, 29)] for g, v in talks.items() if len(v) == 28}, rows


def talk_table():
    out = []
    for arm, version, name, _ in TALKS:
        costs, rows = talk_costs(arm, version)
        rows = [r for r in rows if r["graine"] in costs]
        mean = lambda n: number(statistics.mean(v[n - 1] for v in costs.values()), 1)
        memory = [r for r in rows if r["demande"].startswith("rappel")]
        out.append([name, len(costs), mean(7), mean(14), f"**{mean(28)}**", f"{sum(not r['defauts'] for r in rows)} sur {len(rows)}", f"{sum(not r['defauts'] for r in memory)} sur {len(memory)}"])
    return table(["Haiku, une seule conversation", "Conversations", "Crédits après 7 demandes", "après 14", "après 28", "Réponses justes", "dont questions de mémoire"], out)


def chart_talks(theme):
    """Ce que coute une conversation de 28 demandes, demande apres demande."""
    x0, y0, wide, high, most = 70, 350, 450, 250, 45
    body = [text(24, 34, "Une longue conversation avec Haiku, demande après demande", theme, 18, weight=600), text(24, 56, "Crédits dépensés depuis le début. Vrai compte Copilot, vrai modèle, moyenne de plusieurs conversations.", theme, 13, True)]
    X, Y = lambda n: x0 + (n - 1) / 27 * wide, lambda v: y0 - v / most * high
    for v in range(0, most + 1, 10):
        body += [f'<line x1="{x0}" x2="{x0 + wide}" y1="{Y(v):.0f}" y2="{Y(v):.0f}" stroke="{theme["grid"]}"/>', text(x0 - 10, Y(v) + 4, str(v), theme, 12, True, anchor="end")]
    for n in (1, 7, 14, 21, 28):
        body.append(text(X(n), y0 + 20, str(n), theme, 12, True, anchor="middle"))
    body.append(text(x0 + wide / 2, y0 + 42, "demandes dans la même conversation", theme, 12.5, True, anchor="middle"))
    last = 1e9
    for arm, version, name, color in TALKS:
        costs, _ = talk_costs(arm, version)
        means = [statistics.mean(v[n] for v in costs.values()) for n in range(28)]
        body.append(curve([(X(n + 1), Y(m)) for n, m in enumerate(means)], theme[color]))
        y = max(Y(means[-1]), 90 if last > 1e8 else last + 36)
        last = y
        body += [text(X(28) + 12, y, f"{number(means[-1], 1)}", theme, 15, weight=600), text(X(28) + 12, y + 16, name, theme, 12, True)]
    return svg(800, y0 + 58, theme, "Le prix d'une longue conversation avec Haiku", body)


# ---------------------------------------------------------------- tableaux

def percent(v, digits=0):
    return f"{'+' if v < 0 else '-' if round(100 * v, digits) else ''}{number(abs(100 * v), digits)} %"


def whole(n):
    return f"{n:,}".replace(",", "\u00a0")


def span(cases, a, b, names=None, **how):
    low_, high = sorted(abs(v) for v in spread(cases, a, b, names, **how))
    return f"{percent(gain(pairs(cases, a, b, names, **how)))} ({number(100 * low_, 0)} à {number(100 * high, 0)})"


def table(head, rows):
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head), *("| " + " | ".join(map(str, r)) + " |" for r in rows)])


def tables(cases):
    out, old = {}, load("etude-sous-agent.json")
    runs = lambda n: f"{whole(n[0])} sur {whole(n[1])}"
    out["resultat"] = table(["Demandes", "Copilot bien réglé", "Boîte à outils", "Écart (intervalle à 95 %)", "Demandes pour 1 $", "Cas moins chers"],
                            [[label, number(a := average(cases, "peu", names)), number(b := average(cases, "terminal", names)), span(cases, "peu", "terminal", names), f"{round(100 / a)} → **{round(100 / b)}**", runs(wins(pairs(cases, "peu", "terminal", names)))] for label, names in FAMILIES])
    out["reglages"] = table(["Réglage", "Code et fichiers", "Serveur MCP", "Réponses justes"], [[name, number(c, 3) if (c := average(cases, arm, CODE)) else "comme la ligne du dessus", number(average(cases, arm, MCP), 3), runs(success(cases, arm))] for arm, name in ARMS.items()])
    out["retirer"] = table(["On retire", "Effet sur le prix", "Réponses justes"], [[label, percent(gain(pairs(cases, "terminal", arm)), 1), f"{runs(success(cases, 'terminal'))} → {runs(success(cases, arm))}"] for label, arm in (("Les règles générales", "sansconsigne"), ("Le contrôle final", "sanscontrole"))])
    part = {a: shares(cases, a) for a in ("normal", "peu", "terminal")}
    out["argent"] = table(["Où va l'argent", *(ARMS[a] for a in part)], [[label, *(f"{round(100 * part[a][k])} %" for a in part)] for label, k in (("Liste d'outils", "outils"), ("Consignes, surtout celles de Copilot", "consignes"), ("Ce que Copilot a lu : code, tickets, journaux", "lu"), ("Ce que le modèle a écrit", "ecrit"))])
    how = [("Mesure de base : modèle rapide", {}), ("Prix de Sonnet", dict(prices="fort")), ("Prix d'Opus", dict(prices="opus")), ("Demandes trois fois plus longues", dict(size=3)), ("Demandes dix fois plus longues", dict(size=10)), ("Début déjà dans le cache", dict(warm=True)), ("Cache jamais utilisé", dict(cache=False))]
    out["solidite"] = table(["Hypothèse changée", "Écart (intervalle à 95 %)", "Cas moins chers"], [[n, span(cases, "peu", "terminal", **h), runs(wins(pairs(cases, "peu", "terminal", **h)))] for n, h in how])
    out["sousagent"] = table(["Le seul changement", "Effet sur le prix", "Cas moins chers"], [[n, span(old, a, b, names), runs(wins(pairs(old, a, b, names)))] for n, a, b, names in (("Ajouter un sous-agent, sans filtre", "court", "sous", MCP), ("Ajouter un sous-agent au filtre", "filtre", "boite", MCP), ("Retirer l'outil « sous-agent », demandes de code", "boite", "direct", CODE))])
    if (HERE / "etude-vrai.json").exists():
        out["vrai"] = real_table()
        rows = []
        for n in TASKS:
            both = real_pairs([n])
            if both:
                good = [sum(not p[k]["defauts"] for p in both) for k in (0, 1)]
                paid = [statistics.mean(real_cost(p[k]) for p in both) for k in (0, 1)]
                rows.append([TASKS[n].title, len(both), f"{good[0]} → {good[1]}", f"{number(paid[0])} → {number(paid[1])}", percent(1 - paid[1] / paid[0])])
        out["vraidetail"] = table(["Demande", "Cas", "Réponses justes", "Crédits par demande", "Écart"], rows)
    out["vraideux"] = second_table()
    if (HERE / "etude-vscode.json").exists():
        out.update(vscode=vscode_table(), vscodedetail=vscode_detail(), vscoderobuste=vscode_checks())
    if (HERE / "etude-reel.json").exists():
        out.update(reel=paid_table(), reeleffort=paid_effort(), reellongues=talk_table())
    out["idees"] = table(["Idée", "Ce que l'on suppose", "Sur Copilot bien réglé", "Sur la boîte à outils"], [[n, s, percent(a, 1), percent(b, 1)] for n, s, a, b in ideas(cases)])
    return out


def figures(cases):
    """Les moyennes du premier schema : [Copilot bien regle, boite a outils]."""
    rows = {a: [x[a] for x in cases.values()] for a in ("peu", "terminal")}
    return {"debut": [statistics.mean(r["appels"][0][1] for r in v) for v in rows.values()], "appels": [statistics.mean(len(r["appels"]) for r in v) for v in rows.values()], "prix": [statistics.mean(cost(r) for r in v) for v in rows.values()]}


def steps(cases):
    a = lambda arm, names: average(cases, arm, names)
    return [("Code et fichiers", [("Copilot bien réglé", a("peu", CODE)), ("+ liste d'outils courte", a("court", CODE)), ("Boîte à outils : + règles, contrôle final", a("terminal", CODE))]),
            ("Serveur MCP", [("Copilot bien réglé", a("peu", MCP)), ("+ liste d'outils courte", a("court", MCP)), ("+ filtre des réponses", a("filtre", MCP)), ("Boîte à outils : terminal, règles, contrôle", a("terminal", MCP))])]


def rungs(cases):
    return [("Vraies factures", "25 conversations dans VS Code", ["Le calcul du prix", "est juste, au total"], ["Que la boîte à outils", "coûte moins"]),
            ("Faux modèle, vrai Copilot", f"{whole(len(cases))} cas, 7 réglages", ["Le prix de chaque pièce,", "à gestes égaux"], ["Qu'un vrai modèle fait", "ces gestes-là"]),
            ("Vrai petit modèle, vrai Copilot", f"{len(real_pairs())} cas jamais vus", ["Un vrai modèle s'en sert,", "et le prix baisse"], ["Que ce soit pareil avec", "un modèle plus fort"]),
            ("Vrais modèles, vrai VS Code", f"{len(vscode_pairs())} cas, avec un vrai compte", ["Les crédits facturés", "baissent, sans perte visible"], ["Que ce soit pareil avec", "Sonnet, ou chez vous"]),
            ("Haiku et Sonnet, vrai compte", f"{len(paid_pairs('claude-haiku-5.5')) + len(paid_pairs('claude-sonnet-5.5'))} cas, 23 conversations", ["Le prix baisse aussi", "avec ces modèles"], ["Le même chiffre dans", "VS Code, ou avec Opus"])]


def pictures(cases):
    import metiers
    talks = whole(sum(len(x) for x in cases.values()))
    old = load("etude-sous-agent.json")
    begin = statistics.mean(next(c[1] for c in x["boite"]["appels"] if c[0]) for x in old.values() if any(c[0] for c in x["boite"]["appels"]))
    real = whole(2 * len(real_pairs()))
    person, bars = metiers.levers()
    draw = {"avant-apres": lambda t: dessins.before_after(t, figures(cases)), "mots": dessins.words, "preuves": lambda t: dessins.ladder(t, rungs(cases)), "leviers": lambda t: dessins.levers(t, person, bars), "cascade": lambda t: dessins.waterfall(t, steps(cases)),
            "appels": lambda t: picture_calls(t, cases), "methode": lambda t: picture_method(t, (talks, real)), "factures": chart_bills, "sous-agent": lambda t: chart_subagent(t, round(begin, -2), 2, 20000, 1000, 150), "tests": lambda t: chart_tasks(cases, t), "longueur": chart_length, "vrai": chart_real, "vscode": chart_vscode, "conversations": chart_talks}
    return {f"etude-{name}-{shade}": f(theme) for name, f in draw.items() for shade, theme in THEMES.items()}


def outputs():
    cases = load("etude.json")
    files = {ROOT / f"mesures/images/{name}.svg": image for name, image in pictures(cases).items()}
    page = ROOT / "ETUDE.md"
    if page.exists():
        body = page.read_text(encoding="utf-8")
        for name, value in tables(cases).items():
            assert f"<!-- {name} -->" in body, name
            body = re.sub(rf"(<!-- {name} -->).*?(<!-- fin -->)", lambda m: f"{m[1]}\n{value}\n{m[2]}", body, count=1, flags=re.S)
        files[page] = body
    return files


if __name__ == "__main__":
    if "--ecrire" in sys.argv:
        for path, content in outputs().items():
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(content)
        print("Images et ETUDE.md ecrits.")
    else:
        for name, value in tables(load("etude.json")).items():
            print(f"\n== {name}\n{value}")
        print("\nEquation et vraies factures :", fit())
        both = real_pairs()
        print("Vrai modele, sans les cas coupes :", len(both), mcnemar(both), difference(both), per_success(both))
