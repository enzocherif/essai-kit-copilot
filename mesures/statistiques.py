"""Calcule les statistiques des essais reels et redessine les graphiques. A relancer apres chaque ligne ajoutee a essais.csv.

  python mesures/statistiques.py            ecrit STATISTIQUES.md, les images, et les chiffres du README
  python mesures/statistiques.py --verifier  echoue si un fichier n'est pas a jour (utilise par les tests)
"""
import csv, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
NAMES = {
    "simple": "Corriger une erreur simple",
    "complexe": "Ajouter une fonction complexe",
    "mcp-compter": "MCP : compter des tickets",
    "mcp-chercher": "MCP : chercher un mot",
    "mcp-reel": "MCP : vrai serveur Microsoft",
}
THEMES = {
    "clair": dict(surface="#ffffff", ink="#191919", soft="#666666", grid="#e6e6e6", box="#cfcfcf", normal="#f47230", tool="#257de0", rest="#d5d5d5"),
    "sombre": dict(surface="#0d1117", ink="#efefef", soft="#a3a3a3", grid="#2b2f36", box="#3a3f47", normal="#e76624", tool="#338ced", rest="#474c55"),
}
FONT = "font-family=\"-apple-system,'Segoe UI',Inter,Helvetica,Arial,sans-serif\""


def number(value, digits=2):
    return f"{value:.{digits}f}".replace(".", ",")


def mean(values):
    return sum(values) / len(values)


def load():
    with open(HERE / "essais.csv", encoding="utf-8", newline="") as file:
        return [{**row, "credits": float(row["credits"])} for row in csv.DictReader(file)]


def costs(rows, demand, *settings):
    return [r["credits"] for r in rows if r["demande"] == demand and r["reglage"] in settings]


def summary(rows):
    out = {}
    for demand in NAMES:
        normal, tool = costs(rows, demand, "normal"), costs(rows, demand, "boite")
        out[demand] = dict(normal=normal, tool=tool, gain=1 - mean(tool) / mean(normal), worst=1 - max(tool) / min(normal))
    return out


def svg(width, height, theme, title, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" aria-label="{title}" {FONT}>\n'
            f'<rect width="{width}" height="{height}" rx="10" fill="{theme["surface"]}"/>\n' + "\n".join(body) + "\n</svg>\n")


def text(x, y, value, theme, size=14, soft=False, weight=400, anchor="start"):
    return f'<text x="{x:g}" y="{y:g}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}" fill="{theme["soft" if soft else "ink"]}">{value}</text>'


def bar(x, y, length, height, color):
    """Square at the start, rounded at the end that carries the value."""
    r = min(4, length)
    return f'<path d="M{x:g} {y:g}h{length - r:.1f}a{r:g} {r:g} 0 0 1 {r:g} {r:g}v{height - 2 * r:g}a{r:g} {r:g} 0 0 1 -{r:g} {r:g}h-{length - r:.1f}z" fill="{color}"/>'


def dot(x, y, theme):
    return f'<circle cx="{x:.1f}" cy="{y:g}" r="4" fill="{theme["ink"]}" stroke="{theme["surface"]}" stroke-width="2"/>'


def axis(x0, scale, top, bottom, theme, most):
    out, step = [], 0.25
    for i in range(int(most / step) + 1):
        x = x0 + i * step * scale
        out += [f'<line x1="{x:g}" x2="{x:g}" y1="{top}" y2="{bottom}" stroke="{theme["grid"]}"/>', text(x, bottom + 18, number(i * step), theme, 12, True, anchor="middle")]
    return out


def key(x, y, theme, items):
    out = []
    for label, color, width in items:
        out.append(f'<circle cx="{x + 5}" cy="{y - 4}" r="4" fill="{color}"/>' if color == theme["ink"] else f'<rect x="{x}" y="{y - 10}" width="12" height="12" rx="3" fill="{color}"/>')
        out.append(text(x + 18, y, label, theme, 13, True))
        x += width
    return out


def chart_compare(stats, theme):
    x0, scale, top = 250, 440, 92
    body = [text(24, 34, "Crédits par demande, avec et sans la boîte à outils", theme, 18, weight=600),
            *key(24, 62, theme, [("Copilot normal", theme["normal"], 140), ("Boîte à outils", theme["tool"], 130), ("un essai", theme["ink"], 0)])]
    bottom = top + 62 * len(stats)
    body += axis(x0, scale, top - 6, bottom - 8, theme, 1)
    for i, (demand, s) in enumerate(stats.items()):
        y = top + 62 * i
        body += [text(x0 - 14, y + 20, NAMES[demand], theme, 14, weight=500, anchor="end"), text(x0 - 14, y + 38, f"{round(100 * s['gain'])} % de moins", theme, 13, True, anchor="end")]
        for j, (values, color) in enumerate(((s["normal"], theme["normal"]), (s["tool"], theme["tool"]))):
            yy = y + 22 * j
            body.append(bar(x0, yy, mean(values) * scale, 20, color))
            body += [dot(x0 + v * scale, yy + 10, theme) for v in values]
            body.append(text(x0 + max(values) * scale + 12, yy + 15, number(mean(values)), theme, 13, weight=600))
    return svg(800, bottom + 26, theme, "Crédits par demande, avec et sans la boîte à outils", body)


def chart_progress(rows, theme):
    x0, scale, top = 250, 440, 74
    lines = [("Copilot normal", costs(rows, "complexe", "normal"), theme["normal"]), ("Eco, versions 6 à 8.2", costs(rows, "complexe", "boite-avant"), theme["rest"]), ("Eco, version 8.3", costs(rows, "complexe", "boite"), theme["tool"])]
    body = [text(24, 34, "La même demande complexe, version après version", theme, 18, weight=600), text(24, 56, "Moyenne en crédits. Chaque point est un essai réel.", theme, 13, True)]
    bottom = top + 42 * len(lines)
    body += axis(x0, scale, top - 4, bottom - 6, theme, 1)
    for i, (label, values, color) in enumerate(lines):
        y = top + 42 * i
        body += [text(x0 - 14, y + 16, label, theme, 14, weight=500, anchor="end"), bar(x0, y, mean(values) * scale, 22, color), *[dot(x0 + v * scale, y + 11, theme) for v in values],
                 text(x0 + max(values) * scale + 12, y + 16, number(mean(values)), theme, 13, weight=600)]
    return svg(800, bottom + 28, theme, "Crédits de la demande complexe selon la version", body)


SHARES = {"tools": 0.49, "conversations": 7}  # kit/diagnostic.py sur les 7 conversations « normal » encore disponibles


def chart_share(theme):
    share, width = SHARES["tools"], 752
    cut = width * share
    return svg(800, 132, theme, "Part des crédits qui paie la liste d'outils", [
        text(24, 34, "Où partent les crédits de Copilot normal", theme, 18, weight=600),
        f'<rect x="24" y="54" width="{cut - 1:.0f}" height="28" rx="4" fill="{theme["normal"]}"/>', f'<rect x="{24 + cut + 1:.0f}" y="54" width="{width - cut - 1:.0f}" height="28" rx="4" fill="{theme["rest"]}"/>',
        text(24, 108, f"{round(100 * share)} %", theme, 14, weight=600), text(66, 108, "liste d'outils renvoyée à chaque appel", theme, 14, True),
        text(26 + cut, 108, f"{round(100 * (1 - share))} %", theme, 14, weight=600), text(68 + cut, 108, "votre demande, le code lu, les réponses", theme, 14, True)])


def table(stats):
    out = ["| Demande | Copilot normal | Boîte à outils | Écart moyen | Pire cas |", "|---|---|---|---|---|"]
    for demand, s in stats.items():
        cell = lambda v: f"{number(mean(v))} ({len(v)}\u00a0essai{'s' if len(v) > 1 else ''})"
        out.append(f"| {NAMES[demand]} | {cell(s['normal'])} | {cell(s['tool'])} | **-{round(100 * s['gain'])}\u00a0%** | -{round(100 * s['worst'])}\u00a0% |")
    return "\n".join(out)


def page(rows, stats):
    checks = [r for r in rows if r["controles"]]
    now = [r for r in checks if r["reglage"] == "boite"]
    mcp = [r for r in rows if r["demande"].startswith("mcp") and r["reglage"] == "boite"]
    before = [r for r in rows if r["reglage"] == "boite-avant" and r["juste"] == "non"]
    every = ["| Date | Demande | Réglage | Version | Crédits | Contrôles | Juste | Remarque |", "|---|---|---|---|---|---|---|---|"]
    label = {"normal": "Copilot normal", "boite": "boîte à outils", "boite-avant": "boîte à outils, ancienne", "agent-python": "agent Python"}
    for r in rows:
        done = f"{r['controles_reussis']}/{r['controles']}" if r["controles"] else ""
        every.append(f"| {r['date']} | {NAMES[r['demande']]} | {label[r['reglage']]} | {r['version']} | {number(r['credits'], 3)} | {done} | {r['juste']} | {r['remarque']} |")
    return f"""# Statistiques des essais réels

Page écrite par `statistiques.py` à partir de `essais.csv`. Ne pas la modifier à la main.

**{len(rows)} conversations dans le vrai VS Code**, {number(sum(r['credits'] for r in rows))} crédits au total. 1 crédit = 0,01 $.

## Le résumé

{table(stats)}

- **Écart moyen** : moyenne avec la boîte à outils, comparée à la moyenne sans.
- **Pire cas** : l'essai le plus cher avec la boîte à outils, comparé au moins cher sans. Même là, elle coûte moins dans les {len(stats)} demandes.

## La qualité

- Version actuelle, code : **{sum(int(r['controles_reussis']) for r in now)} contrôles réussis sur {sum(int(r['controles']) for r in now)}**. Le seul raté date de la version 6.1.
- Version actuelle, MCP : **{sum(r['juste'] == 'oui' for r in mcp)} réponses justes sur {len(mcp)}**.
- Anciennes versions, MCP : {len(before)} réponses fausses, qui ont servi à corriger le filtre.

## Ce que ces chiffres ne prouvent pas

- **Peu d'essais** : un à trois par case. Une même demande peut coûter moitié plus d'une fois à l'autre.
- **Petit projet d'essai** et modèles rapides choisis par Copilot gratuit. Ni Haiku, ni Sonnet, ni un gros projet.
- L'erreur simple n'a pas été refaite depuis la version 6.1.
- Sur les anciennes versions, une réponse moins chère était parfois fausse. **Le prix seul ne dit rien : toujours vérifier la réponse.**

## Tous les essais

{chr(10).join(every)}
"""


def readme_part(stats, rows):
    return "\n" + table(stats) + "\n"


def outputs():
    rows = load()
    stats = summary(rows)
    files = {HERE / "STATISTIQUES.md": page(rows, stats)}
    for name, theme in THEMES.items():
        files[HERE / f"images/comparaison-{name}.svg"] = chart_compare(stats, theme)
        files[HERE / f"images/progres-{name}.svg"] = chart_progress(rows, theme)
        files[HERE / f"images/part-outils-{name}.svg"] = chart_share(theme)
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    files[ROOT / "README.md"] = re.sub(r"(<!-- chiffres -->).*?(<!-- fin -->)", lambda m: m[1] + readme_part(stats, rows) + m[2], readme, flags=re.S)
    return files


if __name__ == "__main__":
    late = []
    for path, content in outputs().items():
        if not path.exists() or path.read_text(encoding="utf-8") != content:
            late.append(path.name)
            if "--verifier" not in sys.argv:
                path.parent.mkdir(exist_ok=True)
                path.write_text(content, encoding="utf-8", newline="\n") if sys.version_info >= (3, 10) else open(path, "w", encoding="utf-8", newline="\n").write(content)
    print("Pas a jour : " + ", ".join(late) if late and "--verifier" in sys.argv else f"{len(late)} fichier(s) ecrit(s)." if late else "Tout est a jour.")
    sys.exit(bool(late) and "--verifier" in sys.argv)
