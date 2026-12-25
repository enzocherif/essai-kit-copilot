"""Les calculs et les schemas de l'etude, a partir de etude.json (faux modele) et etude-vrai.json (vrai modele).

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
from statistiques import THEMES, bar, number, svg, text

PRICES = {"rapide": (12.5, 1, 50), "fort": (250, 10, 1000), "opus": (500, 20, 2000)}  # nouveau, relu du cache, ecrit : credits par million
ARMS = {"normal": "Copilot chargé", "peu": "Copilot léger", "court": "Liste d'outils courte", "filtre": "… avec filtre MCP", "sous": "… avec sous-agent, sans filtre", "boite": "Boîte à outils v8.6",
        "direct": "Outils MCP filtrés, sans sous-agent", "terminal": "MCP au terminal (v9)"}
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


def interval(values, rounds=2000):
    """Intervalle a 95 % de l'economie : on retire les cas au sort, avec remise."""
    dice, n = random.Random(1), len(values)
    found = sorted(gain([values[dice.randrange(n)] for _ in range(n)]) for _ in range(rounds))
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


def picture_calls(theme):
    """Ce que Copilot envoie a chaque appel : tout, encore et encore."""
    body = [text(24, 34, "Ce que Copilot envoie au modèle, appel après appel", theme, 18, weight=600),
            text(24, 56, "Largeur : nombre de tokens. Foncé : payé plein tarif. Clair : relu du cache, 12 fois moins cher.", theme, 12.5, True)]
    scale, x0 = 620 / 40000, 150
    sizes = [("normal", "Copilot, 95 outils", 30000, 3500), ("tool", "Boîte à outils", 3100, 5900)]
    y = 84
    for key, name, tools, rest in sizes:
        body.append(text(24, y + 6, name, theme, 14, weight=600))
        y += 18
        grown = 0
        for i, more in enumerate((900, 1300, 700, 500)):
            x = x0
            body.append(text(x0 - 12, y + 15, f"appel {i + 1}", theme, 12.5, True, anchor="end"))
            fade = 1 if i == 0 else 0.28
            body.append(seg(x, y, tools * scale, 20, theme[key], fade))
            if i == 0 and tools > 9000:
                body.append(text(x + tools * scale / 2, y + 15, "liste des outils", {**theme, "ink": "#ffffff"}, 12.5, weight=600, anchor="middle"))
            x += tools * scale
            body.append(seg(x, y, rest * scale, 20, theme["soft"], fade))
            x += rest * scale
            if grown:
                body.append(seg(x, y, grown * scale, 20, theme["ink"], 0.28))
                x += grown * scale
            body.append(seg(x, y, more * scale, 20, theme["ink"], 1))
            grown += more
            y += 26
        y += 22
    for x, color, label in ((24, theme["normal"], "liste des outils (normal)"), (208, theme["tool"], "liste des outils (boîte)"), (384, theme["soft"], "consignes"), (482, theme["ink"], "votre demande, le code lu, les réponses")):
        body += [f'<rect x="{x}" y="{y - 6}" width="12" height="12" rx="3" fill="{color}"/>', text(x + 18, y + 5, label, theme, 12.5, True)]
    return svg(800, y + 22, theme, "À chaque appel, Copilot renvoie la liste des outils, les consignes et toute la conversation", body)


def picture_paths(theme, figures):
    """Trois facons de poser une question a un serveur MCP."""
    body = [text(24, 34, "Trois façons de poser une question à un serveur MCP", theme, 18, weight=600), text(24, 56, "Exemple : « quel ticket parle du module B47 ? » Prix moyens des cent essais, modèle rapide.", theme, 13, True)]
    warm, cool = theme["normal"], theme["tool"]
    y = 84
    body += [text(24, y + 14, "1. Outils bruts", theme, 14, weight=600), text(776, y + 14, f"{figures[0]} crédit", theme, 14, weight=600, anchor="end")]
    body += box(24, y + 26, 190, 58, theme, ["Agent", "+ 46 outils au catalogue"], stroke=warm) + arrow(214, y + 47, 420, y + 47, theme, "question") + arrow(420, y + 67, 214, y + 67, theme) + box(420, y + 26, 150, 58, theme, ["Serveur", "réponse entière"], stroke=warm)
    body.append(text(590, y + 52, "tout reste dans la", theme, 12.5, True)), body.append(text(590, y + 69, "conversation, à chaque appel", theme, 12.5, True))
    y += 112
    body += [text(24, y + 14, "2. Sous-agent et filtre (v8.6)", theme, 14, weight=600), text(776, y + 14, f"{figures[1]} crédit", theme, 14, weight=600, anchor="end")]
    body += box(24, y + 26, 130, 58, theme, ["Agent", "+ outil « agent »"]) + arrow(154, y + 55, 214, y + 55, theme) + box(214, y + 26, 170, 58, theme, ["Sous-agent", "départ : 6 000 tokens"], stroke=warm, size=13) + arrow(384, y + 55, 444, y + 55, theme) + box(444, y + 26, 130, 58, theme, ["Filtre", "l'utile seulement"], stroke=cool) + arrow(574, y + 55, 634, y + 55, theme) + box(634, y + 26, 142, 58, theme, ["Serveur"])
    y += 112
    body += [text(24, y + 14, "3. Terminal et filtre (v9)", theme, 14, weight=600), text(776, y + 14, f"{figures[2]} crédit", theme, 14, weight=600, anchor="end")]
    body += box(24, y + 26, 190, 58, theme, ["Agent", "deux lignes d'explication"], stroke=cool) + arrow(214, y + 55, 330, y + 55, theme, "commande") + box(330, y + 26, 150, 58, theme, ["Filtre", "l'utile seulement"], stroke=cool) + arrow(480, y + 55, 634, y + 55, theme) + box(634, y + 26, 142, 58, theme, ["Serveur"])
    return svg(800, y + 106, theme, "Outils bruts, sous-agent, ou terminal : trois chemins vers un serveur MCP", body)


def picture_method(theme, counts):
    body = [text(24, 34, "L'expérience : le même cas, avec chaque réglage", theme, 18, weight=600)]
    body += box(24, 74, 150, 74, theme, ["Un cas tiré au sort", "fichiers, données", "la réponse est connue"]) + arrow(174, 111, 214, 111, theme)
    body += box(214, 60, 190, 102, theme, ["8 réglages", "de « Copilot normal »", "à « boîte à outils »,", "une pièce à la fois"], stroke=theme["tool"]) + arrow(404, 111, 444, 111, theme)
    body += box(444, 74, 150, 74, theme, ["Le vrai Copilot", "ligne de commande,", "sous Windows"]) + arrow(594, 111, 634, 111, theme)
    body += box(634, 74, 142, 74, theme, ["Contrôle", "réponse juste ?", "combien de crédits ?"])
    body += arrow(500, 148, 500, 196, theme) + arrow(538, 196, 538, 148, theme)
    body += box(300, 196, 220, 60, theme, ["Faux modèle", f"{counts[0]} conversations"]) + box(536, 196, 240, 60, theme, ["Vrai modèle ouvert", f"{counts[1]} conversations"], stroke=theme["normal"])
    body += [text(24, 216, "Faux modèle : mêmes gestes partout.", theme, 12.5, True), text(24, 234, "On mesure le prix, sans le hasard.", theme, 12.5, True), text(24, 252, "Vrai modèle : la qualité tient-elle ?", theme, 12.5, True)]
    return svg(800, 276, theme, "Le plan de l'expérience", body)


# ---------------------------------------------------------------- graphiques

def average(cases, arm, names, **how):
    values = [cost(x[arm], **how) for (name, _), x in cases.items() if name in names and arm in x]
    return sum(values) / len(values) if values else None


def chart_pieces(cases, theme):
    """Une piece a la fois : le prix moyen, demandes de code a gauche, demandes MCP a droite."""
    body = [text(24, 34, "Une pièce à la fois : prix moyen d'une demande, en crédits", theme, 18, weight=600), text(24, 56, "Les mêmes cas pour chaque ligne, modèle rapide. Moins, c'est mieux.", theme, 13, True)]
    x0, x1, wide, top = 250, 545, 200, 104
    most = max(average(cases, "normal", n) for n in (CODE, MCP))
    body += [text(x0, 88, "Code et fichiers", theme, 13, weight=600), text(x1, 88, "Serveur MCP", theme, 13, weight=600)]
    for i, (arm, name) in enumerate(ARMS.items()):
        y = top + 34 * i
        color = theme["normal"] if arm in ("normal", "peu") else theme["tool"] if arm in ("direct", "terminal") else theme["box"]
        body.append(text(x0 - 14, y + 16, name, theme, 13, weight=600 if arm in ("direct", "terminal") else 400, anchor="end"))
        for x, names in ((x0, CODE), (x1, MCP)):
            value = average(cases, arm, names)
            if value is None:
                body.append(text(x, y + 16, "même chose que « courte »", theme, 12, True))
            else:
                body += [bar(x, y, value / most * wide, 22, color), text(x + value / most * wide + 7, y + 16, number(value), theme, 13, weight=600)]
    return svg(800, top + 34 * len(ARMS) + 10, theme, "Prix moyen d'une demande pour chaque réglage", body)


def chart_tasks(cases, theme):
    """Les vingt tests : du meilleur cas de Copilot normal au candidat retenu."""
    body = [text(24, 34, "Les vingt tests, un par un", theme, 18, weight=600), text(24, 56, "Crédits par demande. Cent cas par test, les mêmes pour chaque point.", theme, 13, True)]
    x0, top, wide = 300, 112, 440
    rows = sorted(TASKS, key=lambda n: -average(cases, "peu", [n]))
    most = max(average(cases, "normal", [n]) for n in TASKS)
    x = 24
    for name, color in (("Copilot chargé", theme["grid"]), ("Copilot léger", theme["normal"]), ("Boîte à outils v9", theme["tool"])):
        body += [f'<circle cx="{x + 5}" cy="78" r="6" fill="{color}" stroke="{theme["soft"] if color == theme["grid"] else color}"/>', text(x + 18, 83, name, theme, 13, True)]
        x += 150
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


def chart_length(cases, theme):
    """L'economie quand la demande s'allonge."""
    x0, y0, wide, high = 80, 330, 480, 230
    sizes = [1, 2, 3, 5, 8, 12, 20]
    body = [text(24, 34, "Plus la demande est longue, plus le gain baisse", theme, 18, weight=600), text(24, 56, "Économie de la v9, en %. Au-delà de l'essai mesuré (×1), c'est l'équation qui prolonge.", theme, 13, True)]
    X, Y = lambda s: x0 + math.log(s) / math.log(20) * wide, lambda g: y0 - g * high
    for g in (0, 0.25, 0.5, 0.75, 1):
        body += [f'<line x1="{x0}" x2="{x0 + wide}" y1="{Y(g):.0f}" y2="{Y(g):.0f}" stroke="{theme["grid"]}"/>', text(x0 - 10, Y(g) + 4, f"{round(100 * g)} %", theme, 12, True, anchor="end")]
    for s in sizes:
        body.append(text(X(s), y0 + 20, f"×{s}", theme, 12, True, anchor="middle"))
    body.append(text(x0 + wide / 2, y0 + 42, "longueur de la demande", theme, 12.5, True, anchor="middle"))
    for base, color, label in (("normal", theme["soft"], "face à Copilot chargé"), ("peu", theme["normal"], "face à Copilot léger")):
        points = [(X(s), Y(gain(pairs(cases, base, "terminal", size=s)))) for s in sizes]
        body += [curve(points, color), *[f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="{color}"/>' for x, y in points], text(points[-1][0] + 12, points[-1][1] + 4, label, theme, 13)]
    return svg(800, y0 + 58, theme, "Économie selon la longueur de la demande", body)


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

CODE_REAL = ["OutilPython", "MajDocument", "ParametreSites", "Journal", "EcartsConfig"]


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


def real_pairs(names):
    """Les cas faits avec les deux reglages, et eux seuls."""
    return [(x["peu"], x["terminal"]) for (name, _), x in sorted(load("etude-vrai.json").items()) if name in names and "peu" in x and "terminal" in x]


def mcnemar(both):
    """Reussites gagnees, perdues, et la probabilite d'un tel ecart par hasard (test exact)."""
    up, down = sum(bool(a["defauts"]) and not b["defauts"] for a, b in both), sum(not a["defauts"] and bool(b["defauts"]) for a, b in both)
    n = up + down
    return up, down, min(1, 2 * sum(math.comb(n, k) for k in range(min(up, down) + 1)) / 2 ** n) if n else 1


def real_table():
    rows = []
    for label, names in (("Tickets", ["ChercherTicket", "CompterTickets"]), ("Wiki", ["LireWiki"]), ("Journal de CI", ["CauseEchec"]), ("Code et fichiers", CODE_REAL), ("**Tout**", MCP + CODE_REAL)):
        both = real_pairs(names)
        if not both:
            continue
        good = [sum(not x[i]["defauts"] for x in both) for i in (0, 1)]
        costs = [(real_cost(a), real_cost(b)) for a, b in both]
        calls = [statistics.mean(sum(c[1] > 0 for c in x[i]["appels"]) for x in both) for i in (0, 1)]
        rows.append([label, len(both), f"{good[0]} → **{good[1]}**", f"{number(calls[0], 1)} → {number(calls[1], 1)}", f"{number(statistics.mean(a for a, _ in costs))} → {number(statistics.mean(b for _, b in costs))}", span(costs) if len(both) > 9 else percent(gain(costs))])
    return table(["Demandes", "Cas", "Réponses justes", "Appels", "Crédits, au prix d'un modèle rapide", "Écart"], rows)


def chart_real(theme):
    """Le vrai modele : reponses justes et prix, sur les memes cas."""
    groups = (("Tickets", ["ChercherTicket", "CompterTickets"]), ("Wiki", ["LireWiki"]), ("Journal de CI", ["CauseEchec"]), ("Code et fichiers", CODE_REAL))
    body = [text(24, 34, "Avec un vrai modèle : plus souvent juste, et moins cher", theme, 18, weight=600), text(24, 56, "Qwen3.5-4B, un petit modèle ouvert. Les mêmes cas des deux côtés.", theme, 13, True)]
    for x, name, color in ((24, "Copilot léger", theme["normal"]), (160, "Boîte à outils v9", theme["tool"])):
        body += [f'<rect x="{x}" y="72" width="12" height="12" rx="3" fill="{color}"/>', text(x + 18, 83, name, theme, 13, True)]
    x0, x1, wide = 160, 500, 210
    body += [text(x0, 112, "Réponses justes", theme, 13, weight=600), text(x1, 112, "Crédits par demande", theme, 13, weight=600)]
    for i, (label, names) in enumerate(groups):
        both, y = real_pairs(names), 124 + 62 * i
        body += [text(x0 - 14, y + 22, label, theme, 13, weight=600, anchor="end"), text(x0 - 14, y + 39, f"{len(both)} cas", theme, 12, True, anchor="end")]
        for k, color in ((0, theme["normal"]), (1, theme["tool"])):
            good, price = sum(not p[k]["defauts"] for p in both) / len(both), statistics.mean(real_cost(p[k]) for p in both)
            body += [bar(x0, y + 24 * k, good * wide, 21, color), text(x0 + good * wide + 7, y + 24 * k + 15, f"{round(100 * good)} %", theme, 13, weight=600), bar(x1, y + 24 * k, price / 0.55 * wide, 21, color), text(x1 + price / 0.55 * wide + 7, y + 24 * k + 15, number(price), theme, 13, weight=600)]
    return svg(800, 124 + 62 * 4 + 6, theme, "Réponses justes et prix avec un vrai modèle", body)


# ---------------------------------------------------------------- tableaux

def percent(v, digits=0):
    return f"{'+' if v < 0 else '-' if round(100 * v, digits) else ''}{number(abs(100 * v), digits)} %"


def whole(n):
    return f"{n:,}".replace(",", "\u00a0")


def span(values):
    a, b = sorted(abs(v) for v in interval(values))
    return f"{percent(gain(values))} ({number(100 * a, 0)} à {number(100 * b, 0)})"


def table(head, rows):
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head), *("| " + " | ".join(map(str, r)) + " |" for r in rows)])


STEPS = [
    ("Débrancher les serveurs inutiles", "normal", "peu", None),
    ("Raccourcir la liste d'outils", "peu", "court", None),
    ("Mettre le filtre devant le serveur MCP", "court", "filtre", MCP),
    ("Mettre un sous-agent, sans filtre", "court", "sous", MCP),
    ("Ajouter un sous-agent au filtre", "filtre", "boite", MCP),
    ("Ajouter consignes, contrôle final et outil « sous-agent », sur du code", "court", "boite", CODE),
    ("Retirer le sous-agent, garder les outils filtrés", "boite", "direct", None),
    ("Appeler les serveurs depuis le terminal", "direct", "terminal", None),
]


def tables(cases):
    out = {}
    rows = []
    for arm, name in ARMS.items():
        c, m = (average(cases, arm, n) for n in (CODE, MCP))
        good, n = success(cases, arm)
        rows.append([name, number(c, 3) if c else "—", number(m, 3) if m else "—", f"{whole(good)} sur {whole(n)}"])
    out["reglages"] = table(["Réglage", "Code et fichiers", "Serveur MCP", "Réponses justes"], rows)
    out["pieces"] = table(["Le seul changement", "Effet sur le prix (intervalle à 95 %)", "Cas moins chers"], [[n, span(v := pairs(cases, a, b, names)), f"{whole(wins(v)[0])} sur {whole(wins(v)[1])}"] for n, a, b, names in STEPS])
    part = {a: shares(cases, a) for a in ("normal", "peu", "terminal")}
    out["argent"] = table(["Où va l'argent", ARMS["normal"], ARMS["peu"], "Boîte à outils v9"], [[label, *(f"{round(100 * part[a][k])} %" for a in part)] for label, k in (("Liste d'outils, renvoyée à chaque appel", "outils"), ("Consignes, celles de Copilot comprises", "consignes"), ("Ce que Copilot a lu : code, tickets, journaux", "lu"), ("Ce que le modèle a écrit", "ecrit"))])
    how = [("Mesure de base", {}), ("Prix de Sonnet", dict(prices="fort")), ("Prix d'Opus", dict(prices="opus")), ("Demande 3 fois plus longue", dict(size=3)), ("Demande 10 fois plus longue", dict(size=10)), ("Début déjà dans le cache", dict(warm=True)), ("Cache jamais utilisé", dict(cache=False))]
    out["solidite"] = table(["Hypothèse changée", "Face à Copilot chargé", "Face à Copilot léger", "Cas moins chers que Copilot léger"], [[n, percent(gain(pairs(cases, "normal", "terminal", **h))), percent(gain(v := pairs(cases, "peu", "terminal", **h))), f"{whole(wins(v)[0])} sur {whole(wins(v)[1])}"] for n, h in how])
    runs = json.loads((HERE / "essais-metiers.json").read_text(encoding="utf-8"))
    final = lambda names: [(cost(a), cost(b)) for n in names for a, b in zip(runs[n]["normal"], runs[n]["boite"])]
    good = lambda names, s: sum(not r["defauts"] for n in names for r in runs[n][s])
    out["verification"] = table(["Variantes 501 à 600", "Copilot léger", "Boîte à outils v9", "Écart (intervalle à 95 %)", "Cas moins chers", "Réponses justes, avant → après"],
                                [[label, number(sum(a for a, _ in v) / len(v), 3), number(sum(b for _, b in v) / len(v), 3), span(v), f"{whole(wins(v)[0])} sur {whole(len(v))}", f"{whole(good(names, 'normal'))} → {whole(good(names, 'boite'))}"] for label, names in (("Code et fichiers", CODE), ("Serveur MCP", MCP), ("**Tout**", CODE + MCP)) for v in [final(names)]])
    if (HERE / "etude-vrai.json").exists():
        out["vrai"] = real_table()
    out["idees"] = table(["Idée", "Supposé", "Sur Copilot léger", "Sur la boîte à outils v9"], [[n, s, percent(a, 1), percent(b, 1)] for n, s, a, b in ideas(cases)])
    return out


def pictures(cases):
    code = [average(cases, a, MCP) for a in ("court", "boite", "terminal")]
    n = whole(sum(len(x) for x in cases.values()))
    real = 2 * len(real_pairs(list(TASKS)))
    draw = {"appels": picture_calls, "chemins": lambda t: picture_paths(t, [number(v) for v in code]), "methode": lambda t: picture_method(t, (n, whole(real))), "factures": chart_bills, "pieces": lambda t: chart_pieces(cases, t),
            "sous-agent": lambda t: chart_subagent(t, 6000, 2, 20000, 1000, 150), "tests": lambda t: chart_tasks(cases, t), "longueur": lambda t: chart_length(cases, t), "vrai": chart_real}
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
