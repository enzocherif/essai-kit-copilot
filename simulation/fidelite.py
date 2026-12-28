"""Compare la simulation aux vraies conversations, et donne le cout de chaque demande de base (mesures.json).

  python simulation/fidelite.py --ecrire      ecrit SIMULATION.md

Le budget de chaque personne est dans metiers.py.
"""
import functools, json, math, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "mesures"))
from statistiques import number

MODELS = {  # credits par million de tokens : nouveau (ecrit dans le cache), relu, ecrit. Prix GitHub du 10 decembre 2026.
    "rapide": (12.5, 1, 50),    # Haiku 5.5, GPT-6 Luna
    "fort": (250, 10, 1000),    # Sonnet 5.5
    "opus": (500, 20, 2000),    # Opus 5.5
    "fable": (1000, 20, 4000),  # Fable 5.2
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


def poisson(mean, rng):
    limit, k, x = math.exp(-mean), 0, rng.random()
    while x > limit:
        k += 1
        x *= rng.random()
    return k


def validation():
    from statistiques import load
    rows = load()
    out = []
    for task, setting, demand, kind in REAL:
        real = [r["credits"] for r in rows if r["demande"] == demand and r["reglage"] == kind]
        out.append((task, setting, sum(c["credits"] for c in MEASURES[task, setting]), sum(real) / len(real)))
    return out


def report():
    checks = validation()
    gap = sum(abs(a / b - 1) for *_, a, b in checks) / len(checks)
    names = {"normal25": "peu d'outils", "normal95": "95 outils", "normal_mcp": "3 serveurs MCP", "boite": "boîte à outils"}
    single = "\n".join(f"| {t} | " + " | ".join(number(sum(c['credits'] for c in MEASURES[t, s]), 2) for s in (*NORMAL, 'boite')) + " |" for t in [*MIX, "longue"])
    apart = sum(sum(c["credits"] for c in MEASURES[t, "boite"]) for t in ("question", "correction", "fonction", "dotnet", "documentation"))
    together = sum(c["credits"] for c in MEASURES["longue", "boite"])
    return f"""# Simulation d'une entreprise

Page écrite par `fidelite.py --ecrire`. Ne pas la modifier à la main.

**Page de la version 8**, gardée pour une raison : elle montre que le simulateur donne des prix proches des vraies conversations. Les chiffres de la version 11 sont dans [l'étude](../ETUDE.md).

**Le vrai moteur de Copilot travaille dans une fausse entreprise, avec un faux modèle. Aucun crédit dépensé.**

| Vrai | Faux |
|---|---|
| Copilot CLI, sous Windows : consignes, outils, sous-agents, réponses trop longues, contrôle final | Le modèle : il suit un scénario écrit d'avance |
| L'application : [dotnet/eShop](https://github.com/dotnet/eShop), de Microsoft | Les serveurs MCP : tickets (46 outils), wiki (22), pipelines (22) |
| La boîte à outils, installée comme chez vous | Les outils que VS Code ajoute (76, même poids que les vrais) |
| Les prix de GitHub | Les habitudes de chacun |

Elle dit ce que **coûte** une façon de travailler. Elle ne dit pas si un vrai modèle aurait trouvé la bonne réponse. Le budget de chaque personne est dans [les quinze métiers](METIERS.md).

## Est-ce fidèle ?

Mêmes types de demandes, comparés aux vraies conversations dans VS Code. **Écart moyen : {round(100 * gap)} %.**

| Demande | Réglage | Simulé | Réel |
|---|---|---|---|
{chr(10).join(f"| {t} | {names[s]} | {number(a)} | {number(b)} |" for t, s, a, b in checks)}

## Chaque demande, en crédits, modèle rapide

| Demande | Peu d'outils | 95 outils | 3 serveurs MCP | Boîte à outils |
|---|---|---|---|---|
{single}

- **Un serveur MCP coûte même quand on ne s'en sert pas** : son catalogue part à chaque appel. L'agent Eco ne l'envoie jamais.
- **Quand VS Code charge peu d'outils, le gain sur le code est plus petit** que dans nos essais réels.
- **Cinq petites demandes à la suite dans une conversation coûtent moins que cinq conversations** : {number(together)} contre {number(apart)}. Chaque nouvelle conversation repaie le début au prix fort. En changer quand le sujet change, ou vers 50 000 tokens.

## Limites

- Le faux modèle fait les mêmes étapes avec et sans boîte à outils, sauf pour les serveurs MCP, le gros journal et le test en échec. Pour ces cas, chaque chemin suit ce qui a été vu ou conseillé.
- Copilot CLI est le même moteur que le mode Copilot de VS Code, sans l'éditeur autour.

## Refaire les mesures

```
npm install -g @github/copilot
python simulation/moteur.py
python simulation/fidelite.py --ecrire
```

Rien n'est à payer et aucun compte n'est nécessaire : le mode hors ligne de Copilot CLI est prévu par GitHub.
"""


if __name__ == "__main__":
    if "--ecrire" in sys.argv:
        with open(HERE / "SIMULATION.md", "w", encoding="utf-8", newline="\n") as f:
            f.write(report())
        print("SIMULATION.md est ecrit.")
    else:
        sys.stdout.reconfigure(encoding="utf-8")
        print(report())
