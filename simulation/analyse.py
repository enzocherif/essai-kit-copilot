"""Les calculs et les schemas de l'etude, a partir de etude.json (faux modele) et etude-vrai.json (vrai modele).

  python simulation/analyse.py              les tableaux
  python simulation/analyse.py --ecrire     ecrit les images et remplit les chiffres de ETUDE.md
"""
import json, math, random, re, sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(HERE), str(ROOT / "mesures")]
from demandes import TASKS
from statistiques import THEMES, bar, number, svg, text

PRICES = {"rapide": (12.5, 1, 50), "fort": (250, 10, 1000), "opus": (500, 20, 2000)}  # nouveau, relu du cache, ecrit : credits par million
ARMS = {"normal": "Copilot chargé", "peu": "Copilot léger", "court": "Liste d'outils courte", "filtre": "… avec filtre MCP", "sous": "… avec sous-agent, sans filtre", "boite": "Boîte à outils v8.6",
        "direct": "Candidat A : outils MCP filtrés", "terminal": "Candidat B : MCP au terminal"}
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
