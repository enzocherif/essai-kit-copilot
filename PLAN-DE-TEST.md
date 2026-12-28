# Plan de test

**La question : la boîte à outils coûte-t-elle moins, sans donner de moins bonnes réponses ?** Une économie avec une réponse fausse compte comme un échec.

```mermaid
flowchart LR
    A["<b>1. Tests</b><br>chaque programme"] --> B["<b>2. Installation</b><br>projet jetable"] --> C["<b>3. Faux modèle</b><br>le prix"] --> D["<b>4. Vrai modèle</b><br>la qualité"] --> E["<b>5. Votre travail</b><br>la décision"]
```

| Niveau | Ce qu'il prouve | Quand | Coût |
|---|---|---|---|
| 1. Tests automatiques | Chaque programme fait ce qu'il dit | À chaque envoi, sous Windows, Python 3.9 et 3.13 | rien |
| 2. Installation à blanc | Elle s'installe et se retire sans abîmer un projet | À chaque envoi | rien |
| 3. Faux modèle | Le prix baisse, à gestes égaux | À chaque changement des agents | rien |
| 4. Vrai modèle | Un vrai modèle s'en sert, et répond aussi bien | Avant de partager | rien avec un modèle local, environ 80 crédits par type de demande avec Copilot |
| **5. Au travail** | **Elle vous fait gagner, vous** | Avant de partager à l'équipe | votre usage normal |

**Pressé ? Allez directement au [niveau 5](#niveau-5--essai-au-travail).** C'est le seul qui compte pour vous.

## Niveaux 1 et 2 : les programmes

`python -m pip install pytest`, puis `python -m pytest tests`

| Fichier | Ce qui est vérifié |
|---|---|
| `test_hooks.py` | Installation, mise à jour et retrait sans rien écraser ; tests lancés à la fin ; reprise après échec |
| `test_mcp.py` | Filtre : réponses coupées sans perte, recherche, pages incomplètes, serveurs mal élevés, pannes |
| `test_diagnostic.py`, `test_sessions.py`, `test_credits.py` | Les montants sont ceux que Copilot enregistre |
| `test_simulation.py` | Faux modèle, faux serveurs, écart avec les vraies conversations |
| `test_etude.py`, `test_metiers.py`, `test_statistiques.py`, `test_demo.py` | Les chiffres et les schémas des pages sont recalculés et identiques |

## Niveau 3 : le prix, avec un faux modèle

**Vingt types de demandes, cent variantes chacun. Un test passe à partir de 95 réussites sur 100, et s'il coûte moins que Copilot bien réglé.**

| Famille | Tests | Ce qu'on cherche à casser |
|---|---|---|
| Modifier du code et des réglages | C#, Python, web, C embarqué, déploiement, Bicep, paramètres par site, tests, manuel | un oubli dans un fichier, une valeur fausse, un test pas lancé |
| Répondre sur des fichiers | écarts de configuration, gros journal, exigences, relectures, architecture | une lecture coupée, un compte faux, une liste incomplète |
| Lire un serveur MCP | chercher un ticket, compter, wiki, cause d'échec | une liste coupée sans le dire, une cause noyée dans 4 000 lignes |
| Les deux à la suite | réparer la CI | une cause mal recopiée du serveur vers le code |

Trois règles pour ne pas se tromper soi-même :

- **Des cas neufs.** Les variantes 1 à 500 ont servi à la mise au point et aux versions précédentes. Les résultats viennent de 601 à 700.
- **Les mêmes cas des deux côtés**, et la bonne réponse est tirée au sort avant l'essai.
- **Une pièce reste seulement si la retirer coûte plus cher, ou fait plus d'erreurs.** C'est ainsi que le sous-agent est sorti de la boîte à outils. Une exception assumée : les règles générales, qu'un faux modèle ne lit pas et ne peut donc pas juger.

Le but et le critère de chaque test : [les vingt fiches](simulation/FICHES.md). Les résultats : [l'étude](ETUDE.md).

`python simulation/essais_metiers.py Journal PageWeb --fois 100`

<details>
<summary>Pourquoi cent ?</summary>

| Réussites | Ce que cela prouve (à 95 %) |
|---|---|
| 3 sur 3 | au moins 44 % |
| 20 sur 20 | au moins 84 % |
| 100 sur 100 | au moins 96 % |
| 95 sur 100 | au moins 89 % |

</details>

## Niveau 4 : essais réels

**Avec un modèle gratuit, sur votre PC ou un serveur de tests.** C'est ce que fait la [partie 5 de l'étude](ETUDE.md#5-la-qualité).

**Dans votre VS Code, avec votre compte** (Windows). C'est ce que fait la [partie 1 de l'étude](ETUDE.md#1-le-résultat). Un programme pose les demandes à votre place, contrôle les réponses et relève les crédits :

1. Créer `essais/ordres.json` : `{"limite": 20, "fin": "18:00", "series": [{"modele": "auto", "de": 801, "a": 802, "bras": ["sans", "avec"]}]}`. Avec une licence payante, remplacer `auto` par `haiku` ou `sonnet`. `limite` est en crédits : une fois dépassée, plus aucun essai n'est lancé.
2. Lancer `python essais/nuit.py` et rester devant l'écran au début : VS Code demande d'approuver chaque projet et chaque serveur. Cinq petits essais de vérification passent d'abord (environ 2 crédits).
3. Lancer `python essais/bilan.py` : crédits et réponses justes, demande par demande. Un fichier nommé `STOP` dans le dossier `essais` arrête tout.

Pour laisser tourner sans rien confirmer, il faut autoriser VS Code à tout exécuter (`"chat.tools.global.autoApprove": true`). **À remettre à `false` juste après** : ce réglage vaut pour tous vos projets.

**De longues conversations, avec le modèle de votre choix** (Copilot en ligne de commande, connecté) :

```
python essais/conversations.py --modele claude-haiku-5.5 --fois 2 --max-credits 60
```

28 demandes à la suite, sans et avec la boîte à outils, dont quatre questions de mémoire. `--seules` lance des demandes isolées. Sans PC allumé : `reel.yml` fait la même chose sur les serveurs de GitHub, avec un jeton limité à « Copilot Requests ».

**Avec votre compte Copilot, sans VS Code**, en une commande (Copilot CLI installé et connecté) :

```
python simulation/essais_metiers.py RegleDotnet OutilPython ParametreSites RelireDocument CauseEchec --fois 100 --reel NOM_DU_MODELE --max-credits 400 --sortie vrais.json
```

- **Commencer petit** : `--fois 3 --max-credits 20`. La série s'arrête à la limite, avec autant d'essais des deux côtés.
- **Prix estimé** : environ 80 crédits par test avec un modèle rapide, donc 400 pour ces cinq tests, soit 3 % de 12 800.
- Si aucun crédit n'est lu au premier essai, le script s'arrête.

<details>
<summary>Essais déjà faits dans VS Code, versions 6 à 8</summary>

Un à trois essais par case : utile pour trouver des défauts, trop peu pour un pourcentage. Résultats : [statistiques](mesures/STATISTIQUES.md).

| N° | Demande | Réussi si | État |
|---|---|---|---|
| R1 | Corriger une erreur présente à trois endroits | 6 contrôles sur 6 | ✅ |
| R2 | Ajouter une remise par client, avec arrondi, export et journal | 6 contrôles sur 6 | ✅ |
| R3 | MCP : compter des tickets et trouver le plus ancien | 12 tickets, n° 77 | ✅ |
| R4 | MCP : trouver un mot dans 120 longs tickets | n° 94, bon auteur, citation exacte | ✅ |
| R5 | MCP : vrai serveur distant (Microsoft Learn) | les quatre durées, avec le lien | ✅ |
| R6 | R2 avec l'agent Python | 6 sur 6 | ✅ pas mieux qu'Eco |
| R7 | R1 et R2 avec **Haiku** | 6 sur 6, et Haiku affiché sous la réponse | ⬜ |
| R8 | Un problème difficile avec **Expert** | correction juste, un seul essai | ⬜ |
| R9 | Agents DotNet, Web et Azure sur de vraies tâches | aussi bien qu'Eco, ou mieux | ⬜ |
| R10 | Un serveur MCP de l'entreprise | même réponse que sans filtre | ⬜ |

**Pour les lancer**, dans le dossier `essais` (Windows, VS Code, Copilot) : `ESSAYER.cmd` crée les projets jetables et pose les demandes, `ESSAYER-MCP.cmd` lance R4, `python essai_suite.py learn-normal learn python eco` lance R5, R6 et R2. Ajouter une ligne par essai dans `mesures/essais.csv`, **y compris les échecs**, puis lancer `python mesures/statistiques.py`.

</details>

## Niveau 5 : essai au travail

| Étape | Quoi faire | Mesure |
|---|---|---|
| Jour 0 | Regarder où partent vos crédits, avant d'installer | `python kit/diagnostic.py --jours 30` |
| Semaine 1 | Travailler **sans** la boîte à outils, noter 10 tâches | `python kit/sessions.py --jours 7` |
| Semaine 2 | L'installer, faire 10 tâches **comparables** | même commande |
| Fin | Comparer | crédits par tâche, tâches réussies du premier coup |

- **On garde si** : au moins 20 % de crédits en moins, **et** pas plus de tâches à reprendre qu'avant.
- **On arrête si** : les réponses sont moins bonnes, même si c'est moins cher.
- **Attention** : même modèle les deux semaines, et le nom du modèle affiché sous la réponse. Copilot peut le remplacer sans prévenir.
- Une même tâche varie facilement de moitié : dix tâches montrent une tendance, pas un pourcentage.
