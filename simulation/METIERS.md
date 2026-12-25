# Quinze métiers, 12 800 crédits par personne

Page écrite par `metiers.py --ecrire`. Ne pas la modifier à la main.

**4 000 conversations dans le vrai moteur de Copilot, avec un faux modèle : aucun crédit dépensé.** Le détail de chaque test est dans [les fiches](FICHES.md).

## Ce que veulent dire 12 800 crédits

| | Crédits par personne et par mois | En dollars |
|---|---|---|
| Inclus dans Copilot Business | 1 900 | 19 $ |
| Inclus dans Copilot Enterprise | 3 900 | 39 $ |
| **Votre chiffre** | **12 800** | **128 $** |

- **Un crédit vaut 0,01 $.** 12 800 crédits, c'est environ 610 par jour de travail, soit 6,10 $.
- **Ce n'est pas le montant inclus dans une licence.** Les crédits inclus sont mis en commun par l'entreprise. 12 800 par personne ressemble donc à un [budget par utilisateur](https://docs.github.com/en/copilot/concepts/billing-and-usage/organizations-and-enterprises/budgets), réglé par un administrateur. À lui faire confirmer.
- **C'est un arrêt net.** Ce budget compte tout ce que la personne consomme, crédits inclus compris. Une fois vide, Copilot s'arrête pour elle jusqu'au 1er du mois suivant (minuit UTC). Rien ne se reporte.
- **Le budget d'un collègue ne change pas le vôtre**, mais l'entreprise peut avoir une limite globale en plus.
- **Les suggestions pendant la frappe restent gratuites et illimitées**, même budget vide.

Sources : [facturation](https://docs.github.com/en/copilot/concepts/billing-and-usage/organizations-and-enterprises/billing), [prix des modèles](https://docs.github.com/en/copilot/reference/copilot-billing/models-and-pricing).

### Combien de demandes par jour ?

Avec 12 800 crédits pour 21 jours, si tout va au même modèle. Aujourd'hui → avec la boîte à outils.

| Modèle | Demandes courtes | Longues (×5) |
|---|---|---|
| Haiku 5.5, GPT-6 Luna | 760 → **1 600** | 230 → **350** |
| Sonnet 5.5 | 44 → **87** | 16 → **23** |
| Opus 5.5 | 22 → **44** | 8 → **12** |
| Fable 5.2 | 12 → **23** | 5 → **7** |

**Le choix du modèle compte bien plus que tout le reste** : avec un modèle rapide, le plafond est presque hors d'atteinte.

## Usage courant

| Métier | Aujourd'hui (part du plafond) | Boîte à outils | Écart | Et modèle fort 2 fois moins | Écart |
|---|---|---|---|---|---|
| **Développeur C# / .NET** : logiciel de supervision | 2 300 (18 %) | 1 500 | -35 % | 850 | -62 % |
| **Développeur Python** : outils internes, Flask | 1 600 (12 %) | 970 | -38 % | 590 | -62 % |
| **Développeur web** : écrans et tableaux de bord | 1 200 (9 %) | 690 | -41 % | 430 | -63 % |
| **Développeur embarqué** : C, sur calculateur | 1 400 (11 %) | 860 | -38 % | 490 | -64 % |
| **Architecte logiciel** : choix techniques, relecture | 4 000 (31 %) | 2 900 | -29 % | 1 500 | -62 % |
| **Ingénieur DevOps** : déploiements, scripts | 1 100 (8 %) | 560 | -47 % | 340 | -68 % |
| **Ingénieur CI** : chaînes de construction | 850 (7 %) | 360 | -57 % | 220 | -74 % |
| **Ingénieur cloud Azure** : Bicep, réseaux, droits | 1 000 (8 %) | 540 | -48 % | 320 | -69 % |
| **Ingénieur configuration** : paramètres et versions par site | 640 (5 %) | 340 | -46 % | 220 | -65 % |
| **Ingénieur test** : essais et validation | 580 (5 %) | 290 | -51 % | 180 | -70 % |
| **Ingénieur exigences** : traçabilité, spécifications | 490 (4 %) | 270 | -45 % | 160 | -67 % |
| **Relecteur de documents** : manuels et spécifications | 710 (6 %) | 480 | -33 % | 290 | -59 % |
| **Analyste de données** : journaux d'exploitation | 640 (5 %) | 320 | -50 % | 190 | -70 % |
| **Support logiciel** : incidents du terrain | 420 (3 %) | 150 | -64 % | 100 | -76 % |
| **Chef de projet technique** : suivi, synthèses | 170 (1 %) | 60 | -66 % | 40 | -76 % |

**Personne n'approche son plafond.** Le gain ici, c'est de l'argent pour l'entreprise, ou de la place pour utiliser un modèle fort plus souvent.

## Usage intensif

Deux fois plus de demandes, deux fois plus longues, et le modèle fort (Sonnet) deux fois plus souvent.

<picture>
<source media="(prefers-color-scheme: dark)" srcset="../mesures/images/metiers-sombre.svg">
<img alt="Crédits par mois et par métier, en usage intensif" src="../mesures/images/metiers-clair.svg" width="100%">
</picture>

| Métier | Aujourd'hui | Boîte à outils | Et modèle fort 2 fois moins |
|---|---|---|---|
| Développeur C# / .NET | **13 400** (arrêt vers le jour 20) | 9 600 | 5 200 |
| Développeur Python | 8 800 | 6 100 | 3 400 |
| Développeur web | 6 400 | 4 300 | 2 500 |
| Développeur embarqué | 8 100 | 5 700 | 3 200 |
| Architecte logiciel | **17 200** (arrêt vers le jour 16) | **13 700** (arrêt vers le jour 20) | 7 400 |
| Ingénieur DevOps | 5 700 | 3 400 | 1 900 |
| Ingénieur CI | 4 100 | 2 100 | 1 200 |
| Ingénieur cloud Azure | 5 700 | 3 500 | 1 900 |
| Ingénieur configuration | 3 100 | 2 000 | 1 200 |
| Ingénieur test | 2 700 | 1 600 | 880 |
| Ingénieur exigences | 2 600 | 1 700 | 960 |
| Relecteur de documents | 4 200 | 3 200 | 1 800 |
| Analyste de données | 3 100 | 1 700 | 970 |
| Support logiciel | 1 500 | 620 | 380 |
| Chef de projet technique | 610 | 230 | 140 |

Métiers bloqués avant la fin du mois : **2 aujourd'hui, 1 avec la boîte à outils, 0 avec le modèle fort deux fois moins souvent.**

### Le même usage, avec Opus à la place de Sonnet

Seuls les métiers qui risquent de dépasser sont montrés.

| Métier | Aujourd'hui | Boîte à outils | Et Opus 2 fois moins |
|---|---|---|---|
| Développeur C# / .NET | **26 500** (arrêt vers le jour 11) | **18 900** (arrêt vers le jour 15) | 9 800 |
| Développeur Python | **17 000** (arrêt vers le jour 16) | 11 800 (15 mois sur 100 dépassent) | 6 200 |
| Développeur web | 12 200 (45 mois sur 100 dépassent) | 8 300 | 4 400 |
| Développeur embarqué | **16 100** (arrêt vers le jour 17) | 11 400 (12 mois sur 100 dépassent) | 6 100 |
| Architecte logiciel | **34 400** (arrêt vers le jour 8) | **27 500** (arrêt vers le jour 10) | **14 200** (arrêt vers le jour 20) |
| Ingénieur DevOps | 11 000 (20 mois sur 100 dépassent) | 6 600 | 3 500 |
| Ingénieur cloud Azure | 11 100 (22 mois sur 100 dépassent) | 6 800 | 3 600 |

Métiers bloqués : **4 aujourd'hui, 2 avec la boîte à outils, 1 avec Opus deux fois moins souvent.**

## Les relectures automatiques de pull requests

Environ 150 crédits chacune au niveau par défaut, 25 en *Lite*. **Qui paie ?**

- **Jusqu'au 29 décembre 2026**, si l'administrateur n'a rien choisi : l'auteur de la pull request, sur son propre plafond.
- **À partir du 30 décembre 2026**, si rien n'est choisi : [l'organisation](https://github.blog/changelog/2026-11-25-copilot-code-review-billing-will-default-to-the-organization/). Le plafond de la personne n'est plus touché, mais l'entreprise paie toujours.

Usage courant, quand la personne paie :

| Métier | Pull requests par semaine | Sans relecture | Relecture par défaut, 1,5 passage | Boîte à outils, *Lite*, 1 passage |
|---|---|---|---|---|
| Développeur C# / .NET | 4 | 2 300 | 5 900 (46 %) | 1 800 (14 %) |
| Développeur Python | 4 | 1 600 | 5 200 (41 %) | 1 400 (11 %) |
| Développeur web | 4 | 1 200 | 4 900 (38 %) | 1 100 (9 %) |
| Développeur embarqué | 2 | 1 400 | 3 200 (25 %) | 1 000 (8 %) |
| Architecte logiciel | 1 | 4 000 | 4 900 (38 %) | 3 000 (23 %) |
| Ingénieur DevOps | 4 | 1 100 | 4 800 (38 %) | 970 (8 %) |
| Ingénieur CI | 5 | 850 | 5 400 (42 %) | 880 (7 %) |
| Ingénieur cloud Azure | 3 | 1 000 | 3 900 (30 %) | 880 (7 %) |
| Ingénieur configuration | 3 | 640 | 3 400 (27 %) | 650 (5 %) |
| Ingénieur test | 3 | 580 | 3 300 (26 %) | 600 (5 %) |
| Analyste de données | 1 | 640 | 1 500 (12 %) | 410 (3 %) |

## L'économie dépend du poste

Usage courant, boîte à outils seule, comparée à trois façons dont Copilot est réglé aujourd'hui.

| Métier | Peu d'outils | 95 outils | 3 serveurs MCP |
|---|---|---|---|
| Développeur C# / .NET | -17 % | -41 % | -42 % |
| Développeur Python | -18 % | -44 % | -46 % |
| Développeur web | -21 % | -45 % | -46 % |
| Développeur embarqué | -16 % | -42 % | -44 % |
| Architecte logiciel | -14 % | -32 % | -34 % |
| Ingénieur DevOps | -28 % | -54 % | -54 % |
| Ingénieur CI | -39 % | -61 % | -59 % |
| Ingénieur cloud Azure | -26 % | -52 % | -53 % |
| Ingénieur configuration | -23 % | -51 % | -52 % |
| Ingénieur test | -30 % | -57 % | -57 % |
| Ingénieur exigences | -24 % | -49 % | -50 % |
| Relecteur de documents | -15 % | -37 % | -39 % |
| Analyste de données | -28 % | -57 % | -58 % |
| Support logiciel | -49 % | -69 % | -66 % |
| Chef de projet technique | -55 % | -72 % | -68 % |

## Ce que fait chaque métier

| Métier | Demandes par jour | Modèle fort | Longueur | Demandes |
|---|---|---|---|---|
| Développeur C# / .NET | 12 | 35 % | ×3 | règle métier en c# (35 %), question d'architecture (15 %), écrire des tests depuis une spécification (15 %), relire un changement (15 %), trouver un ticket par un mot (10 %), trouver pourquoi la ci a échoué (10 %) |
| Développeur Python | 12 | 25 % | ×3 | corriger un outil python (40 %), écrire des tests depuis une spécification (20 %), modifier une page web (10 %), compter dans un gros journal (10 %), relire un changement (10 %), lire une valeur dans un wiki (10 %) |
| Développeur web | 10 | 20 % | ×3 | modifier une page web (50 %), corriger un outil python (10 %), relire un changement (15 %), trouver un ticket par un mot (15 %), lire une valeur dans un wiki (10 %) |
| Développeur embarqué | 7 | 40 % | ×3 | corriger du c embarqué (45 %), question d'architecture (10 %), relire un changement (20 %), compter dans un gros journal (10 %), traçabilité des exigences (5 %), trouver un ticket par un mot (10 %) |
| Architecte logiciel | 6 | 80 % | ×4 | question d'architecture (50 %), relire un changement (20 %), relire un document (15 %), lire une valeur dans un wiki (15 %) |
| Ingénieur DevOps | 10 | 25 % | ×2 | changer un déploiement (35 %), changer l'infrastructure azure (15 %), trouver pourquoi la ci a échoué (20 %), réparer la ci (15 %), lire une valeur dans un wiki (5 %), compter dans un gros journal (10 %) |
| Ingénieur CI | 10 | 20 % | ×2 | réparer la ci (40 %), trouver pourquoi la ci a échoué (35 %), changer un déploiement (10 %), relire un changement (5 %), trouver un ticket par un mot (10 %) |
| Ingénieur cloud Azure | 8 | 30 % | ×2 | changer l'infrastructure azure (50 %), changer un déploiement (20 %), trouver pourquoi la ci a échoué (15 %), lire une valeur dans un wiki (15 %) |
| Ingénieur configuration | 9 | 15 % | ×2 | changer un paramètre sur plusieurs sites (40 %), comparer deux configurations (35 %), mettre à jour un document (10 %), trouver un ticket par un mot (10 %), lire une valeur dans un wiki (5 %) |
| Ingénieur test | 9 | 20 % | ×2 | écrire des tests depuis une spécification (35 %), traçabilité des exigences (20 %), trouver pourquoi la ci a échoué (15 %), compter dans un gros journal (15 %), compter des tickets (15 %) |
| Ingénieur exigences | 6 | 20 % | ×2 | traçabilité des exigences (40 %), relire un document (25 %), mettre à jour un document (15 %), lire une valeur dans un wiki (10 %), compter des tickets (10 %) |
| Relecteur de documents | 6 | 20 % | ×2 | relire un document (60 %), mettre à jour un document (30 %), lire une valeur dans un wiki (10 %) |
| Analyste de données | 8 | 25 % | ×2 | compter dans un gros journal (50 %), comparer deux configurations (10 %), corriger un outil python (25 %), compter des tickets (15 %) |
| Support logiciel | 12 | 10 % | ×1 | trouver un ticket par un mot (35 %), compter dans un gros journal (25 %), lire une valeur dans un wiki (20 %), compter des tickets (15 %), règle métier en c# (5 %) |
| Chef de projet technique | 5 | 10 % | ×1 | compter des tickets (45 %), lire une valeur dans un wiki (25 %), trouver un ticket par un mot (20 %), mettre à jour un document (10 %) |

## Limites

- **Les habitudes sont des suppositions** : nombre de demandes, longueur, part du modèle fort. Elles se changent en haut de `metiers.py`. « Intensif » aussi.
- Le faux modèle fait les mêmes gestes des deux côtés. Un vrai modèle peut se tromper autrement, et un modèle fort écrit souvent plus.
- **Longueur** : une vraie demande est supposée une à quatre fois plus longue que l'essai. Plus elle est longue, plus le gain de la boîte à outils baisse.
- Le contrôle des fichiers C#, C et Bicep est un script qui les lit : rien n'est compilé.
