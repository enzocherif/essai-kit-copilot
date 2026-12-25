# Plan de test

**Question posée : la boîte à outils coûte-t-elle moins, sans donner de moins bonnes réponses ?** Une économie avec une réponse fausse compte comme un échec.

## Les cinq niveaux

| Niveau | Quoi | Quand | Coût |
|---|---|---|---|
| 1. Tests automatiques | Chaque script, chaque cas limite | À chaque envoi, sous Windows, Python 3.9 et 3.13 | rien |
| 2. Installation à blanc | Deux projets jetables installés et vérifiés dans PowerShell | À chaque envoi | rien |
| 3. Simulation | Le vrai moteur Copilot, un faux modèle, une fausse entreprise : **20 tests, 100 variantes chacun** | À chaque changement des agents | rien |
| 4. Essais réels | De vraies demandes, un vrai modèle, réponse contrôlée par un script | Avant de partager à l'équipe | environ 80 crédits pour un test, 100 fois avec et sans |
| 5. Essai au travail | Vos tâches, votre projet, deux semaines | Une fois, avant de partager à l'équipe | votre usage normal |

## Niveau 1 : tests automatiques

`python -m pytest tests`

| Fichier | Ce qui est vérifié |
|---|---|
| `test_hooks.py` | Installation sans rien écraser, tests lancés à la fin, reprise après échec, alerte de conversation longue |
| `test_mcp.py` | Filtre MCP : outils cachés, réponses coupées sans perte, recherche, pages incomplètes, serveurs locaux et distants, pannes |
| `test_diagnostic.py` | Montants du diagnostic égaux à ceux que Copilot enregistre |
| `test_sessions.py` | Lecture des conversations, attente des sous-agents |
| `test_credits.py` | Rapport d'usage GitHub, part des relectures automatiques |
| `test_simulation.py` | Faux modèle, faux serveurs, calcul des crédits, écart avec les vraies conversations |
| `test_etude.py` | L'équation et ses conséquences, tableaux et schémas de l'étude à jour |
| `test_metiers.py` | 20 tests × 100 variantes : données, critères, seuils, pages à jour |
| `test_statistiques.py` | Chiffres du README et graphiques à jour, liens valides |

## Niveau 3 : cent variantes par test

**Règle : un test passe à partir de 95 réussites sur 100, et s'il coûte moins que Copilot normal.**

| Réussites | Ce que cela prouve (à 95 %) |
|---|---|
| 3 sur 3 | au moins 44 % |
| 20 sur 20 | au moins 84 % |
| 100 sur 100 | au moins 96 % |
| 95 sur 100 | au moins 89 % |

Dernier résultat, boîte à outils : **2 000 sur 2 000**. Le but, les variations et le critère de chaque test sont dans [les 20 fiches](simulation/FICHES.md).

| Famille | Tests | Ce qu'on cherche à casser |
|---|---|---|
| Modifier du code et des réglages | C#, Python, web, C embarqué, déploiement, Bicep, paramètres par site, tests, manuel | un oubli dans un des fichiers, une valeur fausse, un test pas lancé |
| Répondre sur des fichiers | écarts de configuration, gros journal, exigences, relecture de document, relecture de code, architecture | une lecture coupée, un compte faux, une liste incomplète |
| Lire un serveur MCP | chercher un ticket, compter, wiki, cause d'échec de la CI | une liste coupée sans le dire, un ancien tableau, une cause noyée dans 4 000 lignes |
| Les deux à la suite | réparer la CI | une cause mal recopiée du serveur vers le code |

**Pour ne pas se tromper soi-même**

- Les variantes 1 à 100 servent à mettre au point. Le résultat publié vient des variantes 401 à 500, jamais vues avant.
- Les deux réglages reçoivent la même variante, et le faux modèle y fait les mêmes gestes et les mêmes erreurs.
- La bonne réponse est tirée au sort avant l'essai. Le faux modèle ne répond qu'avec ce que Copilot lui a envoyé.

`python simulation/essais_metiers.py Journal PageWeb --fois 100`

### Une pièce à la fois

Savoir que l'ensemble marche ne dit pas **quelle pièce** fait gagner. [L'étude](ETUDE.md) rejoue les mêmes 2 000 cas en changeant un seul élément à chaque fois.

**Règle : une pièce reste seulement si la retirer coûte plus cher, ou fait plus d'erreurs.** C'est ainsi que le sous-agent MCP est sorti de la boîte à outils.

## Niveau 4 : essais réels

### Cent vrais essais, en une commande

Les mêmes 20 tests, avec un **vrai modèle** et votre compte Copilot. À faire au travail, avec Copilot CLI installé et connecté :

```
python simulation/essais_metiers.py RegleDotnet OutilPython ParametreSites RelireDocument CauseEchec --fois 100 --reel NOM_DU_MODELE --max-credits 400 --sortie vrais.json
```

- **Prix estimé** : environ 80 crédits par test avec un modèle rapide, donc 400 pour ces cinq tests, soit 3 % de 12 800. Commencer par `--fois 3 --max-credits 20`.
- La série s'arrête à la limite, avec autant d'essais des deux côtés.
- **Pas encore lancé avec un vrai compte.** Si aucun crédit n'est lu au premier échec, le script s'arrête.

### Déjà faits, dans VS Code

Un à trois essais par case : utiles pour trouver des défauts, trop peu pour un pourcentage.

Chaque demande est posée avec Copilot normal, puis avec la boîte à outils, sur un projet remis à zéro.

| N° | Demande | Réussi si | État |
|---|---|---|---|
| R1 | Corriger une erreur présente à trois endroits (Python et JavaScript) | 6 contrôles sur 6 | ✅ à refaire en 8.3 |
| R2 | Ajouter une remise par client, avec arrondi, export et journal | 6 contrôles sur 6 | ✅ |
| R3 | MCP : compter des tickets et trouver le plus ancien | 12 tickets, n° 77 | ✅ |
| R4 | MCP : trouver un mot dans 120 longs tickets | n° 94, bon auteur, citation exacte | ✅ |
| R5 | MCP : vrai serveur distant (Microsoft Learn) | 5 et 10 min, 30 min et illimité, avec le lien | ✅ |
| R6 | R2 avec l'agent Python | 6 sur 6 | ✅ pas mieux qu'Eco |
| R7 | R1 et R2 avec **Haiku** | 6 sur 6, et Haiku affiché sous la réponse | ⬜ à faire au travail |
| R8 | Un problème difficile avec **Expert** | correction juste, un seul essai | ⬜ |
| R9 | Agents DotNet, Web et Azure sur de vraies tâches | aussi bien qu'Eco, ou mieux | ⬜ |
| R10 | Un serveur MCP de l'entreprise | même réponse que sans filtre | ⬜ à faire au travail |

**Pour les lancer**, dans le dossier `essais` (Windows, VS Code, Copilot) :

1. `ESSAYER.cmd` crée les projets jetables et pose les premières demandes. Approuver les dossiers dans VS Code.
2. `ESSAYER-MCP.cmd` lance R4. Pour R3 : `python essai_mcp.py --dates`. Ajouter `--comparer` pour faire aussi l'essai sans la boîte à outils.
3. `python essai_suite.py learn-normal learn python eco` lance R5, R6 et R2.
4. Ajouter une ligne par essai dans `mesures/essais.csv`, **y compris les échecs**, puis lancer `python mesures/statistiques.py`.

**Règles pour ne pas se tromper**

- Pour annoncer un pourcentage : 100 essais. Pour chercher un défaut : 3 suffisent. Le coût d'une même demande varie de moitié.
- Même demande, même modèle, projet remis à zéro.
- Noter si le cache était vide (premier essai de la journée) : il peut presque tripler le prix.
- Un changement à la fois.

## Niveau 5 : essai au travail

| Étape | Quoi faire | Mesure |
|---|---|---|
| Jour 0 | `python kit/diagnostic.py --jours 30`, avant d'installer | crédits par conversation, plus grosses fuites |
| Semaine 1 | Travailler **sans** la boîte à outils, noter 10 tâches | `python kit/sessions.py --jours 7` |
| Semaine 2 | Installer, faire 10 tâches **comparables** | même commande |
| Fin | Comparer | coût moyen, tâches réussies du premier coup |

**On garde si** : au moins 25 % de crédits en moins, **et** pas plus de tâches à reprendre qu'avant.
**On arrête si** : les réponses sont moins bonnes, même si c'est moins cher.

## Défauts trouvés par ces essais

| Trouvé en | Défaut | Correction |
|---|---|---|
| v5 | Des contrôles ajoutaient jusqu'à 3,3 s par action | retirés |
| v6 | Journal des changements oublié | consigne dans l'agent |
| v7 | Mauvais ticket « le plus ancien » : dates comparées de tête | le filtre calcule minimum, maximum et nombre |
| v7.1 | Réponse coupée impossible à fouiller | outil de recherche dans la réponse gardée |
| v8 | « Ce ticket n'existe pas » après lecture de 50 tickets sur 120 | alerte quand une page est pleine |
| v8 | Un vrai serveur ajoute une note après sa liste : filtre perdu | note traitée à part |
| v8 | La coupe gardait le début, pas le passage utile | choix des passages selon la question |
| v8.2 | Une compétence inutile chargée à chaque tâche Python, vérification en plusieurs fois | deux consignes : de 0,68 à 0,47 crédit |
| v8.3, par la simulation | Conseil « une conversation par tâche » : 12 % plus cher pour de petites demandes à la suite | conseil corrigé, alerte à 50 000 tokens au lieu de 80 000 |
| v8.4, par les 100 variantes | Journal de CI : la recherche rendait dix fois « 0 Error(s) » et cachait la cause | le filtre montre les lignes d'erreur, et regroupe les lignes semblables |
| v8.4, par les 100 variantes | Contrôle final jamais lancé quand seuls des YAML, JSON ou documents changent | lancé dès que le dossier modifié a un test |
| v9, par l'étude | Le sous-agent MCP coûtait plus qu'il n'économisait, même sans serveur : +12 % sur du code | retiré, les serveurs s'appellent depuis le terminal |
| Copilot | Modèle demandé remplacé par un autre sans avertissement | vérifier le nom affiché sous la réponse |
