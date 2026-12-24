# Simulation d'une entreprise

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

## Le budget de 12 800 crédits

Équipe supposée : **7 personnes, 6 demandes par jour chacune, 30 % avec un modèle fort (Sonnet).** Tout dépend d'une question : la relecture automatique des pull requests est-elle allumée ?

### Si elle est allumée, au niveau par défaut (Balanced)

3 pull requests par semaine et par personne, relues 1,5 fois.

| Réglage | Crédits par mois | 8 mois sur 10 | Budget vide | Risque de dépasser |
|---|---|---|---|---|
| Aujourd'hui | 24 400 | 21 300 à 27 900 | jour 12 sur 21 | 100 % |
| Relectures en Lite, une par PR, seul | 7 400 | 5 700 à 9 300 | tient le mois | 0 % |
| Boîte à outils, seul | 22 800 | 19 900 à 26 200 | jour 12 sur 21 | 100 % |
| Modèle fort deux fois moins souvent, seul | 22 300 | 19 400 à 25 700 | jour 13 sur 21 | 100 % |
| **Les trois ensemble** | 4 200 | 3 500 à 5 000 | tient le mois | 0 % |

Aujourd'hui, le budget part dans : **relectures 79 %, modèle fort 18 %, modèle rapide 3 %.**

### Si elle est éteinte

| Réglage | Crédits par mois | 8 mois sur 10 | Budget vide | Risque de dépasser |
|---|---|---|---|---|
| Aujourd'hui | 5 100 | 3 500 à 7 000 | tient le mois | 0 % |
| Boîte à outils | 3 400 | 2 400 à 4 600 | tient le mois | 0 % |
| **Boîte à outils, et modèle fort deux fois moins souvent** | 2 000 | 1 400 à 2 700 | tient le mois | 0 % |

## Et avec de plus grosses tâches ?

Relectures éteintes. Crédits par mois, aujourd'hui → avec la boîte à outils.

| Part du modèle fort | Tâches courtes | Moyennes (×2,5) | Longues (×5) |
|---|---|---|---|
| 10 % | 2 300 → **1 500** | 4 100 → **3 100** | 6 400 → **5 400** |
| 30 % | 5 100 → **3 400** | 8 900 → **6 900** | 14 000 → **11 700** |
| 60 % | 9 300 → **6 300** | 16 100 → **12 600** | 25 200 → **21 200** |

Avec vos vrais chiffres : `python simulation/equipe.py --personnes 12 --demandes 8 --fort 0.5 --pr 4`.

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
- Le nombre de demandes, leur taille, la part du modèle fort et les pull requests sont des **suppositions**. Le résultat en dépend beaucoup : voir le tableau ci-dessus.
- Les vraies demandes sont supposées 2 fois plus longues que les essais, en médiane. Sur un gros projet, elles peuvent l'être bien plus : une [estimation publique](https://www.beri.net/article/ai-coding-agent-pricing-claude-code-vs-codex-vs-github-copilot-cost-per-developer-2026) donne environ 65 crédits par tâche avec un modèle moyen.
- Relectures : moyenne et limites annoncées par GitHub (150 crédits, ou 25 en Lite).
- Copilot CLI est le même moteur que le mode Copilot de VS Code, sans l'éditeur autour.

## Refaire les mesures

```
npm install -g @github/copilot
python simulation/moteur.py
python simulation/equipe.py --ecrire
```

Rien n'est à payer et aucun compte n'est nécessaire : le mode hors ligne de Copilot CLI est prévu par GitHub.
