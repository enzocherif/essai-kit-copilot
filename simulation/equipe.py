"""Simule un mois d'equipe avec un budget de credits, a partir des mesures du vrai moteur Copilot (mesures.json).

  python simulation/equipe.py                                   7 personnes, 12 800 credits
  python simulation/equipe.py --personnes 12 --demandes 8 --fort 0.5 --pr 4
  python simulation/equipe.py --ecrire                          ecrit SIMULATION.md et les images

Ce qui est mesure : ce que Copilot envoie pour chaque demande. Ce qui est suppose : combien de demandes, de quelle taille, avec quel modele. Changer ces nombres.
"""
import argparse, functools, json, math, random, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "mesures"))
from statistiques import THEMES, axis, bar, number, svg, text

MODELS = {  # credits par million de tokens : nouveau (ecrit dans le cache), relu, ecrit. Prix GitHub du 10 decembre 2026.
    "rapide": (12.5, 1, 50),    # Haiku 5.5, GPT-6 Luna
    "fort": (250, 10, 1000),    # Sonnet 5.5
}
MIX = {"question": 25, "correction": 20, "fonction": 12, "dotnet": 13, "test_rate": 8, "documentation": 7, "journal": 5, "tickets": 5, "wiki": 3, "pipeline": 2}
NORMAL = ("normal25", "normal95", "normal_mcp")  # selon les outils charges sur le poste
REVIEW = {"equilibre": (150, 25, 500), "lite": (25, 5, 100)}  # moyenne, minimum, maximum annonces par GitHub
MEASURES = {(m["demande"], m["reglage"]): m["appels"] for m in json.loads((HERE / "mesures.json").read_text(encoding="utf-8"))["mesures"]}
REAL = [  # demande simulee, reglage, essais reels du meme type (mesures/essais.csv)
    ("fonction", "normal95", "complexe", "normal"), ("fonction", "boite", "complexe", "boite"), ("correction", "normal95", "simple", "normal"), ("correction", "boite", "simple", "boite"),
    ("tickets", "normal25", "mcp-chercher", "normal"), ("tickets", "boite", "mcp-chercher", "boite"), ("wiki", "normal25", "mcp-reel", "normal"), ("wiki", "boite", "mcp-reel", "boite")]


@functools.lru_cache(None)
def cost(task, setting, size, model):
    """Credits d'une demande. `size` : une vraie demande a plus d'etapes que l'essai ; on repete les etapes du milieu, le cache grossit."""
    new, cached, out = MODELS[model]
    calls = MEASURES[task, setting]
    calls = calls[:1] + calls[1:-1] * size + calls[-1:]
    total, before = 0, {}
    for c in calls:
        agent = c["outils"]  # le sous-agent a son propre contexte
        known = before.get(agent, 0)
        total += (known * cached + c["nouveau"] * new + c["ecrit"] * out) / 1e6
        before[agent] = known + c["nouveau"]
    return total


def month(p, rng):
    """Un mois : credits par jour et par cause."""
    days, causes = [], {"rapide": 0, "fort": 0, "relectures": 0}
    habits = [rng.choice(NORMAL) for _ in range(p.personnes)]
    activity = [rng.lognormvariate(-0.18, 0.6) for _ in range(p.personnes)]  # certains utilisent Copilot bien plus que d'autres
    for _ in range(p.jours):
        spent = 0
        for person in range(p.personnes):
            for _ in range(poisson(p.demandes * activity[person], rng)):
                task = rng.choices(list(MIX), MIX.values())[0]
                size = min(20, max(1, round(rng.lognormvariate(math.log(p.taille), 0.8))))
                model = "fort" if rng.random() < p.fort else "rapide"
                c = cost(task, "boite" if p.boite else habits[person], size, model)
                causes[model] += c
                spent += c
            for _ in range(poisson(p.pr / 5 * p.passages, rng)):
                mean, low, high = REVIEW[p.relecture]
                c = min(high, max(low, rng.lognormvariate(math.log(mean) - 0.245, 0.7)))
                causes["relectures"] += c
                spent += c
        days.append(spent)
    return days, causes


def poisson(mean, rng):
    limit, k, x = math.exp(-mean), 0, rng.random()
    while x > limit:
        k += 1
        x *= rng.random()
    return k


def simulate(p, **changes):
    q = argparse.Namespace(**{**vars(p), **changes})
    rng = random.Random(7)
    totals, ends, causes = [], [], {}
    for _ in range(q.essais):
        days, why = month(q, rng)
        totals.append(sum(days))
        left, end = q.credits, None
        for i, d in enumerate(days):
            left -= d
            if left < 0 and end is None:
                end = i + 1
        ends.append(end)
        for k, v in why.items():
            causes[k] = causes.get(k, 0) + v / q.essais
    totals.sort()
    late = sorted(e or q.jours + 1 for e in ends)[len(ends) // 2]
    return {"moyenne": sum(totals) / len(totals), "bas": totals[len(totals) // 10], "haut": totals[len(totals) * 9 // 10], "depasse": sum(e is not None for e in ends) / len(ends), "jour": late if late <= q.jours else None, "causes": causes}


TODAY = dict(boite=False, relecture="equilibre")


def levers(p):
    """Chaque changement tout seul, puis tous ensemble."""
    half = dict(fort=p.fort / 2)
    base = simulate(p, **TODAY)
    alone = [("Relectures en Lite, une par PR", dict(relecture="lite", passages=1.0)), ("Boîte à outils", dict(boite=True)), ("Modèle fort deux fois moins souvent", half)]
    out = [(name, simulate(p, **{**TODAY, **change})) for name, change in alone]
    every = simulate(p, **{**TODAY, "boite": True, "relecture": "lite", "passages": 1.0, **half})
    return base, out, every


def validation():
    from statistiques import load
    rows = load()
    out = []
    for task, setting, demand, kind in REAL:
        real = [r["credits"] for r in rows if r["demande"] == demand and r["reglage"] == kind]
        out.append((task, setting, sum(c["credits"] for c in MEASURES[task, setting]), sum(real) / len(real)))
    return out


def thousands(n):
    return f"{round(n, -2):,.0f}".replace(",", "\u00a0")


def chart(p, base, alone, every, theme):
    lines = [("Aujourd'hui", base, theme["normal"]), *[(n + ", seul", r, theme["rest"]) for n, r in alone], ("Les trois ensemble", every, theme["tool"])]
    top, x0 = 96, 300
    most = max(r["moyenne"] for _, r, _ in lines) * 1.12
    scale = 420 / most
    body = [text(24, 34, "Crédits de l'équipe en un mois", theme, 18, weight=600), text(24, 56, f"Simulation : {p.personnes} personnes, {number(p.demandes, 0)} demandes par jour chacune, {round(100 * p.fort)} % avec un modèle fort", theme, 13, True)]
    bottom = top + 42 * len(lines)
    limit = x0 + p.credits * scale
    for i, (name, r, color) in enumerate(lines):
        y = top + 42 * i
        body += [text(x0 - 14, y + 16, name, theme, 13, weight=500, anchor="end"), bar(x0, y, r["moyenne"] * scale, 22, color), text(x0 + r["moyenne"] * scale + 10, y + 16, thousands(r["moyenne"]), theme, 13, weight=600)]
    body += [f'<line x1="{limit:.0f}" x2="{limit:.0f}" y1="{top - 8}" y2="{bottom - 8}" stroke="{theme["soft"]}" stroke-width="1.5" stroke-dasharray="6 4"/>', text(limit, top - 14, f"budget : {thousands(p.credits)}", theme, 12, True, anchor="middle")]
    return svg(800, bottom + 6, theme, "Crédits de l'équipe en un mois, selon les réglages", body)


def report(p):
    base, alone, every = levers(p)
    say = lambda r: f"{thousands(r['moyenne'])} | {thousands(r['bas'])} à {thousands(r['haut'])} | " + (f"jour {r['jour']} sur {p.jours}" if r["jour"] else "tient le mois") + f" | {round(100 * r['depasse'])} %"
    causes = sum(base["causes"].values())
    checks = validation()
    gap = sum(abs(a / b - 1) for *_, a, b in checks) / len(checks)
    names = {"normal25": "peu d'outils", "normal95": "95 outils", "normal_mcp": "3 serveurs MCP", "boite": "boîte à outils"}
    off = argparse.Namespace(**{**vars(p), "pr": 0})
    calm, tool = simulate(off, **TODAY), simulate(off, **{**TODAY, "boite": True})
    calm_both = simulate(off, **{**TODAY, "boite": True, "fort": p.fort / 2})
    grid = []
    for few in (0.1, 0.3, 0.6):
        cells = []
        for size in (2, 5, 10):
            a, b = (simulate(off, boite=on, fort=few, taille=size) for on in (False, True))
            cells.append(f"{thousands(a['moyenne'])} → **{thousands(b['moyenne'])}**")
        grid.append(f"| {round(100 * few)} % | " + " | ".join(cells) + " |")
    single = "\n".join(f"| {t} | " + " | ".join(number(sum(c['credits'] for c in MEASURES[t, s]), 2) for s in (*NORMAL, 'boite')) + " |" for t in [*MIX, "longue"])
    apart = sum(sum(c["credits"] for c in MEASURES[t, "boite"]) for t in ("question", "correction", "fonction", "dotnet", "documentation"))
    together = sum(c["credits"] for c in MEASURES["longue", "boite"])
    text_ = f"""# Simulation d'une entreprise

Page écrite par `equipe.py --ecrire`. Ne pas la modifier à la main.

**Le vrai moteur de Copilot travaille dans une fausse entreprise, avec un faux modèle. Aucun crédit dépensé.**

| Vrai | Faux |
|---|---|
| Copilot CLI, sous Windows : consignes, outils, sous-agents, réponses trop longues, contrôle final | Le modèle : il suit un scénario écrit d'avance |
| L'application : [dotnet/eShop](https://github.com/dotnet/eShop), de Microsoft | Les serveurs MCP : tickets (46 outils), wiki (22), pipelines (22) |
| La boîte à outils, installée comme chez vous | Les outils que VS Code ajoute (76, même poids que les vrais) |
| Les prix de GitHub | L'équipe et ses habitudes |

Elle dit ce que **coûte** une façon de travailler. Elle ne dit pas si un vrai modèle aurait trouvé la bonne réponse.

## Est-ce fidèle ?

Mêmes types de demandes, comparés aux vraies conversations dans VS Code. **Écart moyen : {round(100 * gap)} %.**

| Demande | Réglage | Simulé | Réel |
|---|---|---|---|
{chr(10).join(f"| {t} | {names[s]} | {number(a)} | {number(b)} |" for t, s, a, b in checks)}

## Le budget de {thousands(p.credits)} crédits

Équipe supposée : **{p.personnes} personnes, {number(p.demandes, 0)} demandes par jour chacune, {round(100 * p.fort)} % avec un modèle fort (Sonnet).** Tout dépend d'une question : la relecture automatique des pull requests est-elle allumée ?

### Si elle est allumée, au niveau par défaut (Balanced)

{number(p.pr, 0)} pull requests par semaine et par personne, relues {number(p.passages, 1)} fois.

| Réglage | Crédits par mois | 8 mois sur 10 | Budget vide | Risque de dépasser |
|---|---|---|---|---|
| Aujourd'hui | {say(base)} |
{chr(10).join(f"| {n}, seul | {say(r)} |" for n, r in alone)}
| **Les trois ensemble** | {say(every)} |

Aujourd'hui, le budget part dans : **relectures {round(100 * base['causes']['relectures'] / causes)} %, modèle fort {round(100 * base['causes']['fort'] / causes)} %, modèle rapide {round(100 * base['causes']['rapide'] / causes)} %.**

### Si elle est éteinte

| Réglage | Crédits par mois | 8 mois sur 10 | Budget vide | Risque de dépasser |
|---|---|---|---|---|
| Aujourd'hui | {say(calm)} |
| Boîte à outils | {say(tool)} |
| **Boîte à outils, et modèle fort deux fois moins souvent** | {say(calm_both)} |

## Et avec de plus grosses tâches ?

Relectures éteintes. Crédits par mois, aujourd'hui → avec la boîte à outils.

| Part du modèle fort | Tâches courtes | Moyennes (×2,5) | Longues (×5) |
|---|---|---|---|
{chr(10).join(grid)}

Avec vos vrais chiffres : `python simulation/equipe.py --personnes 12 --demandes 8 --fort 0.5 --pr 4`.

## Chaque demande, en crédits, modèle rapide

| Demande | Peu d'outils | 95 outils | 3 serveurs MCP | Boîte à outils |
|---|---|---|---|---|
{single}

- **Un serveur MCP coûte même quand on ne s'en sert pas** : son catalogue part à chaque appel. L'agent Eco ne l'envoie jamais.
- **Quand VS Code charge peu d'outils, le gain sur le code est plus petit** que dans nos essais réels.
- **Cinq petites demandes à la suite dans une conversation coûtent moins que cinq conversations** : {number(together)} contre {number(apart)}. Chaque nouvelle conversation repaie le début au prix fort. En changer quand le sujet change, ou vers 50 000 tokens.

## Limites

- Le faux modèle fait les mêmes étapes avec et sans boîte à outils, sauf pour les serveurs MCP, le gros journal et le test en échec. Pour ces cas, chaque chemin suit ce qui a été vu ou conseillé.
- Le nombre de demandes, leur taille, la part du modèle fort et les pull requests sont des **suppositions**. Le résultat en dépend beaucoup : voir le tableau ci-dessus.
- Les vraies demandes sont supposées {number(p.taille, 0)} fois plus longues que les essais, en médiane. Sur un gros projet, elles peuvent l'être bien plus : une [estimation publique](https://www.beri.net/article/ai-coding-agent-pricing-claude-code-vs-codex-vs-github-copilot-cost-per-developer-2026) donne environ 65 crédits par tâche avec un modèle moyen.
- Relectures : moyenne et limites annoncées par GitHub (150 crédits, ou 25 en Lite).
- Copilot CLI est le même moteur que le mode Copilot de VS Code, sans l'éditeur autour.

## Refaire les mesures

```
npm install -g @github/copilot
python simulation/moteur.py
python simulation/equipe.py --ecrire
```

Rien n'est à payer et aucun compte n'est nécessaire : le mode hors ligne de Copilot CLI est prévu par GitHub.
"""
    return text_, {name: chart(p, base, alone, every, theme) for name, theme in THEMES.items()}


def options(args=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name, kind, value, words in (("personnes", int, 7, "taille de l'equipe"), ("credits", int, 12800, "budget du mois"), ("jours", int, 21, "jours de travail"), ("demandes", float, 6, "demandes a l'agent, par personne et par jour"),
                                     ("fort", float, 0.3, "part des demandes avec un modele fort"), ("taille", float, 2, "longueur mediane d'une vraie demande, en nombre de fois l'essai"), ("pr", float, 3, "pull requests par personne et par semaine"),
                                     ("passages", float, 1.5, "relectures automatiques par pull request"), ("essais", int, 300, "mois simules")):
        parser.add_argument("--" + name, type=kind, default=value, help=f"{words} ({value})")
    parser.add_argument("--ecrire", action="store_true")
    return parser.parse_args(args)


if __name__ == "__main__":
    p = options()
    page, images = report(p)
    if p.ecrire:
        with open(HERE / "SIMULATION.md", "w", encoding="utf-8", newline="\n") as f:
            f.write(page)
        for name, image in images.items():
            with open(HERE.parent / f"mesures/images/equipe-{name}.svg", "w", encoding="utf-8", newline="\n") as f:
                f.write(image)
        print("SIMULATION.md et les images sont ecrits.")
    else:
        sys.stdout.reconfigure(encoding="utf-8")
        print(page[page.index("## Le budget"):page.index("## Chaque demande")])
