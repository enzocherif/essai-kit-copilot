# Quinze métiers, 12 800 crédits chacun

Page écrite par `metiers.py --ecrire`. Ne pas la modifier à la main.

**4 000 conversations dans le vrai moteur de Copilot, avec un faux modèle : aucun crédit dépensé.** Vingt types de demandes, cent variantes chacun, avec et sans la boîte à outils. Le détail de chaque test est dans [les fiches](FICHES.md).

## Un mois par personne

<picture>
<source media="(prefers-color-scheme: dark)" srcset="../mesures/images/metiers-sombre.svg">
<img alt="Crédits par mois et par métier" src="../mesures/images/metiers-clair.svg" width="100%">
</picture>

Relecture automatique des pull requests **éteinte**.

| Métier | Aujourd'hui | Boîte à outils | Écart | Et modèle fort 2 fois moins | Écart | Demandes payées par 12 800 crédits |
|---|---|---|---|---|---|---|
| **Développeur C# / .NET** : logiciel de supervision | 2 200 | 1 600 | **-28 %** | 930 | -58 % | 1 400 → 3 500 |
| **Développeur Python** : outils internes, Flask | 1 600 | 1 100 | **-31 %** | 660 | -58 % | 2 100 → 4 900 |
| **Développeur web** : écrans et tableaux de bord | 1 100 | 790 | **-30 %** | 500 | -56 % | 2 400 → 5 400 |
| **Développeur embarqué** : C, sur calculateur | 1 400 | 940 | **-31 %** | 530 | -61 % | 1 400 → 3 500 |
| **Architecte logiciel** : choix techniques, relecture | 3 800 | 2 900 | **-24 %** | 1 600 | -59 % | 420 → 1 000 |
| **Ingénieur DevOps** : déploiements, scripts | 1 100 | 680 | **-36 %** | 420 | -61 % | 2 500 → 6 500 |
| **Ingénieur CI** : chaînes de construction | 850 | 510 | **-40 %** | 310 | -63 % | 3 200 → 8 700 |
| **Ingénieur cloud Azure** : Bicep, réseaux, droits | 1 000 | 630 | **-39 %** | 370 | -64 % | 2 100 → 5 800 |
| **Ingénieur configuration** : paramètres et versions par site | 630 | 390 | **-38 %** | 260 | -59 % | 3 800 → 9 400 |
| **Ingénieur test** : essais et validation | 590 | 360 | **-39 %** | 220 | -62 % | 4 100 → 10 800 |
| **Ingénieur exigences** : traçabilité, spécifications | 470 | 290 | **-38 %** | 180 | -62 % | 3 400 → 8 900 |
| **Relecteur de documents** : manuels et spécifications | 670 | 480 | **-29 %** | 300 | -56 % | 2 400 → 5 400 |
| **Analyste de données** : journaux d'exploitation | 640 | 390 | **-40 %** | 230 | -65 % | 3 400 → 9 500 |
| **Support logiciel** : incidents du terrain | 420 | 210 | **-50 %** | 140 | -66 % | 7 700 → 22 800 |
| **Chef de projet technique** : suivi, synthèses | 160 | 80 | **-49 %** | 60 | -64 % | 8 200 → 22 800 |
| **Les quinze ensemble** | **16 600** | **11 400** | **-32 %** | **6 700** | **-60 %** | |

- **Si chacun a 12 800 crédits**, personne ne vide son budget avec ces habitudes. Le gain sert alors à en faire plus : voir la dernière colonne.
- **Si les 12 800 crédits sont partagés entre les quinze**, il en faudrait 16 600 aujourd'hui, 11 400 avec la boîte à outils, et 6 700 avec le modèle fort deux fois moins souvent.

## Avec la relecture automatique des pull requests

| Métier | Pull requests par semaine | Aujourd'hui, niveau par défaut, 1,5 passage | Boîte à outils, modèle fort 2 fois moins, relecture Lite, 1 passage |
|---|---|---|---|
| Développeur C# / .NET | 4 | 5 900 | 1 300 |
| Développeur Python | 4 | 5 200 | 1 100 |
| Développeur web | 4 | 4 900 | 920 |
| Développeur embarqué | 2 | 3 200 | 730 |
| Architecte logiciel | 1 | 4 600 | 1 700 |
| Ingénieur DevOps | 4 | 4 800 | 820 |
| Ingénieur CI | 5 | 5 400 | 820 |
| Ingénieur cloud Azure | 3 | 3 900 | 700 |
| Ingénieur configuration | 3 | 3 400 | 570 |
| Ingénieur test | 3 | 3 300 | 530 |
| Analyste de données | 1 | 1 500 | 320 |
| **Les quinze ensemble** | | **47 800** | **10 200** |

**C'est le premier réglage à vérifier** : allumée au niveau par défaut, la relecture multiplie la dépense du groupe par 2,9.

## L'économie dépend du poste

Boîte à outils seule, comparée à trois façons dont Copilot est réglé aujourd'hui. Les vrais essais du dépôt ont été faits avec 95 outils.

| Métier | Peu d'outils | 95 outils | 3 serveurs MCP |
|---|---|---|---|
| Développeur C# / .NET | -6 % | -34 % | -35 % |
| Développeur Python | -9 % | -38 % | -40 % |
| Développeur web | -6 % | -36 % | -37 % |
| Développeur embarqué | -7 % | -37 % | -38 % |
| Architecte logiciel | -7 % | -28 % | -29 % |
| Ingénieur DevOps | -12 % | -43 % | -44 % |
| Ingénieur CI | -15 % | -46 % | -43 % |
| Ingénieur cloud Azure | -13 % | -43 % | -44 % |
| Ingénieur configuration | -11 % | -43 % | -45 % |
| Ingénieur test | -12 % | -46 % | -46 % |
| Ingénieur exigences | -13 % | -42 % | -43 % |
| Relecteur de documents | -9 % | -33 % | -35 % |
| Analyste de données | -14 % | -48 % | -49 % |
| Support logiciel | -30 % | -57 % | -53 % |
| Chef de projet technique | -32 % | -58 % | -52 % |

## Ce que fait chaque métier

| Métier | Demandes par jour | Modèle fort | Longueur | Demandes |
|---|---|---|---|---|
| Développeur C# / .NET | 12 | 35 % | ×3 | regle metier en c# (35 %), question d'architecture (15 %), ecrire des tests depuis une specification (15 %), relire un changement (15 %), trouver un ticket par un mot (10 %), trouver pourquoi la ci a echoue (10 %) |
| Développeur Python | 12 | 25 % | ×3 | corriger un outil python (40 %), ecrire des tests depuis une specification (20 %), modifier une page web (10 %), compter dans un gros journal (10 %), relire un changement (10 %), lire une valeur dans un wiki (10 %) |
| Développeur web | 10 | 20 % | ×3 | modifier une page web (50 %), corriger un outil python (10 %), relire un changement (15 %), trouver un ticket par un mot (15 %), lire une valeur dans un wiki (10 %) |
| Développeur embarqué | 7 | 40 % | ×3 | corriger du c embarque (45 %), question d'architecture (10 %), relire un changement (20 %), compter dans un gros journal (10 %), tracabilite des exigences (5 %), trouver un ticket par un mot (10 %) |
| Architecte logiciel | 6 | 80 % | ×4 | question d'architecture (50 %), relire un changement (20 %), relire un document (15 %), lire une valeur dans un wiki (15 %) |
| Ingénieur DevOps | 10 | 25 % | ×2 | changer un deploiement (35 %), changer l'infrastructure azure (15 %), trouver pourquoi la ci a echoue (20 %), reparer la ci (15 %), lire une valeur dans un wiki (5 %), compter dans un gros journal (10 %) |
| Ingénieur CI | 10 | 20 % | ×2 | reparer la ci (40 %), trouver pourquoi la ci a echoue (35 %), changer un deploiement (10 %), relire un changement (5 %), trouver un ticket par un mot (10 %) |
| Ingénieur cloud Azure | 8 | 30 % | ×2 | changer l'infrastructure azure (50 %), changer un deploiement (20 %), trouver pourquoi la ci a echoue (15 %), lire une valeur dans un wiki (15 %) |
| Ingénieur configuration | 9 | 15 % | ×2 | changer un parametre sur plusieurs sites (40 %), comparer deux configurations (35 %), mettre a jour un document (10 %), trouver un ticket par un mot (10 %), lire une valeur dans un wiki (5 %) |
| Ingénieur test | 9 | 20 % | ×2 | ecrire des tests depuis une specification (35 %), tracabilite des exigences (20 %), trouver pourquoi la ci a echoue (15 %), compter dans un gros journal (15 %), compter des tickets (15 %) |
| Ingénieur exigences | 6 | 20 % | ×2 | tracabilite des exigences (40 %), relire un document (25 %), mettre a jour un document (15 %), lire une valeur dans un wiki (10 %), compter des tickets (10 %) |
| Relecteur de documents | 6 | 20 % | ×2 | relire un document (60 %), mettre a jour un document (30 %), lire une valeur dans un wiki (10 %) |
| Analyste de données | 8 | 25 % | ×2 | compter dans un gros journal (50 %), comparer deux configurations (10 %), corriger un outil python (25 %), compter des tickets (15 %) |
| Support logiciel | 12 | 10 % | ×1 | trouver un ticket par un mot (35 %), compter dans un gros journal (25 %), lire une valeur dans un wiki (20 %), compter des tickets (15 %), regle metier en c# (5 %) |
| Chef de projet technique | 5 | 10 % | ×1 | compter des tickets (45 %), lire une valeur dans un wiki (25 %), trouver un ticket par un mot (20 %), mettre a jour un document (10 %) |

## Limites

- **Les habitudes sont des suppositions** : nombre de demandes, longueur, part du modèle fort. Elles se changent en haut de `metiers.py`.
- Le faux modèle fait les mêmes gestes des deux côtés. Un vrai modèle peut se tromper autrement.
- **Longueur** : une vraie demande est supposée une à quatre fois plus longue que l'essai. Plus elle est longue, plus le gain de la boîte à outils baisse.
- Le contrôle des fichiers C#, C et Bicep est un script qui les lit : rien n'est compilé.
