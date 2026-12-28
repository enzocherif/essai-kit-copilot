# Simulation d'une entreprise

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

Mêmes types de demandes, comparés aux vraies conversations dans VS Code. **Écart moyen : 15 %.**

| Demande | Réglage | Simulé | Réel |
|---|---|---|---|
| fonction | 95 outils | 0,88 | 1,06 |
| fonction | boîte à outils | 0,49 | 0,47 |
| correction | 95 outils | 0,70 | 0,75 |
| correction | boîte à outils | 0,34 | 0,42 |
| tickets | peu d'outils | 0,48 | 0,41 |
| tickets | boîte à outils | 0,25 | 0,21 |
| wiki | peu d'outils | 0,40 | 0,53 |
| wiki | boîte à outils | 0,26 | 0,29 |

## Chaque demande, en crédits, modèle rapide

| Demande | Peu d'outils | 95 outils | 3 serveurs MCP | Boîte à outils |
|---|---|---|---|---|
| question | 0,34 | 0,61 | 0,64 | 0,28 |
| correction | 0,39 | 0,70 | 0,74 | 0,34 |
| fonction | 0,56 | 0,88 | 0,93 | 0,49 |
| dotnet | 0,56 | 0,89 | 0,93 | 0,52 |
| test_rate | 0,41 | 0,73 | 0,77 | 0,32 |
| documentation | 0,40 | 0,69 | 0,72 | 0,34 |
| journal | 0,42 | 0,73 | 0,77 | 0,22 |
| tickets | 0,48 | 0,76 | 0,63 | 0,25 |
| wiki | 0,40 | 0,67 | 0,64 | 0,26 |
| pipeline | 0,38 | 0,67 | 0,63 | 0,26 |
| longue | 1,88 | 2,54 | 2,62 | 1,76 |

- **Un serveur MCP coûte même quand on ne s'en sert pas** : son catalogue part à chaque appel. L'agent Eco ne l'envoie jamais.
- **Quand VS Code charge peu d'outils, le gain sur le code est plus petit** que dans nos essais réels.
- **Cinq petites demandes à la suite dans une conversation coûtent moins que cinq conversations** : 1,76 contre 1,97. Chaque nouvelle conversation repaie le début au prix fort. En changer quand le sujet change, ou vers 50 000 tokens.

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
