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
| Haiku 5.5, GPT-6 Luna | 760 → **1 300** | 230 → **290** |
| Sonnet 5.5 | 44 → **72** | 16 → **19** |
| Opus 5.5 | 22 → **36** | 8 → **10** |
| Fable 5.2 | 12 → **19** | 5 → **6** |

**Le choix du modèle compte bien plus que tout le reste** : avec un modèle rapide, le plafond est presque hors d'atteinte.

## Usage courant

| Métier | Aujourd'hui (part du plafond) | Boîte à outils | Écart | Et modèle fort 2 fois moins | Écart |
|---|---|---|---|---|---|
| **Développeur C# / .NET** : logiciel de supervision | 2 200 (17 %) | 1 600 | -28 % | 930 | -58 % |
| **Développeur Python** : outils internes, Flask | 1 600 (12 %) | 1 100 | -31 % | 660 | -58 % |
| **Développeur web** : écrans et tableaux de bord | 1 100 (9 %) | 790 | -30 % | 500 | -56 % |
| **Développeur embarqué** : C, sur calculateur | 1 400 (11 %) | 940 | -31 % | 530 | -61 % |
| **Architecte logiciel** : choix techniques, relecture | 3 800 (30 %) | 2 900 | -24 % | 1 600 | -59 % |
| **Ingénieur DevOps** : déploiements, scripts | 1 100 (8 %) | 680 | -36 % | 420 | -61 % |
| **Ingénieur CI** : chaînes de construction | 850 (7 %) | 510 | -40 % | 310 | -63 % |
| **Ingénieur cloud Azure** : Bicep, réseaux, droits | 1 000 (8 %) | 630 | -39 % | 370 | -64 % |
| **Ingénieur configuration** : paramètres et versions par site | 630 (5 %) | 390 | -38 % | 260 | -59 % |
| **Ingénieur test** : essais et validation | 590 (5 %) | 360 | -39 % | 220 | -62 % |
| **Ingénieur exigences** : traçabilité, spécifications | 470 (4 %) | 290 | -38 % | 180 | -62 % |
| **Relecteur de documents** : manuels et spécifications | 670 (5 %) | 480 | -29 % | 300 | -56 % |
| **Analyste de données** : journaux d'exploitation | 640 (5 %) | 390 | -40 % | 230 | -65 % |
| **Support logiciel** : incidents du terrain | 420 (3 %) | 210 | -50 % | 140 | -66 % |
| **Chef de projet technique** : suivi, synthèses | 160 (1 %) | 80 | -49 % | 60 | -64 % |

**Personne n'approche son plafond.** Le gain ici, c'est de l'argent pour l'entreprise, ou de la place pour utiliser un modèle fort plus souvent.

## Usage intensif

Deux fois plus de demandes, deux fois plus longues, et le modèle fort (Sonnet) deux fois plus souvent.

<picture>
<source media="(prefers-color-scheme: dark)" srcset="../mesures/images/metiers-sombre.svg">
<img alt="Crédits par mois et par métier, en usage intensif" src="../mesures/images/metiers-clair.svg" width="100%">
</picture>

| Métier | Aujourd'hui | Boîte à outils | Et modèle fort 2 fois moins |
|---|---|---|---|
| Développeur C# / .NET | **13 300** (arrêt vers le jour 20) | 10 400 | 5 700 |
| Développeur Python | 8 700 | 6 700 | 3 700 |
| Développeur web | 6 200 | 4 900 | 2 800 |
| Développeur embarqué | 8 100 | 6 200 | 3 400 |
| Architecte logiciel | **16 200** (arrêt vers le jour 17) | **13 600** (arrêt vers le jour 20) | 7 300 |
| Ingénieur DevOps | 5 700 | 4 200 | 2 300 |
| Ingénieur CI | 4 100 | 3 000 | 1 700 |
| Ingénieur cloud Azure | 5 600 | 4 000 | 2 200 |
| Ingénieur configuration | 3 100 | 2 200 | 1 300 |
| Ingénieur test | 2 700 | 2 000 | 1 100 |
| Ingénieur exigences | 2 500 | 1 800 | 1 000 |
| Relecteur de documents | 4 000 | 3 200 | 1 800 |
| Analyste de données | 3 100 | 2 100 | 1 200 |
| Support logiciel | 1 500 | 920 | 560 |
| Chef de projet technique | 600 | 380 | 230 |

Métiers bloqués avant la fin du mois : **2 aujourd'hui, 1 avec la boîte à outils, 0 avec le modèle fort deux fois moins souvent.**

### Le même usage, avec Opus à la place de Sonnet

Seuls les métiers qui risquent de dépasser sont montrés.

| Métier | Aujourd'hui | Boîte à outils | Et Opus 2 fois moins |
|---|---|---|---|
| Développeur C# / .NET | **26 200** (arrêt vers le jour 11) | **20 600** (arrêt vers le jour 14) | 10 700 |
| Développeur Python | **16 800** (arrêt vers le jour 16) | **13 000** (arrêt vers le jour 21) | 6 900 |
| Développeur web | 11 800 (39 mois sur 100 dépassent) | 9 400 | 5 000 |
| Développeur embarqué | **16 100** (arrêt vers le jour 17) | 12 300 (35 mois sur 100 dépassent) | 6 500 |
| Architecte logiciel | **32 300** (arrêt vers le jour 9) | **27 200** (arrêt vers le jour 11) | **14 100** (arrêt vers le jour 20) |
| Ingénieur DevOps | 11 100 (19 mois sur 100 dépassent) | 8 100 | 4 300 |
| Ingénieur cloud Azure | 11 000 (20 mois sur 100 dépassent) | 7 900 | 4 200 |

Métiers bloqués : **4 aujourd'hui, 3 avec la boîte à outils, 1 avec Opus deux fois moins souvent.**

## Les relectures automatiques de pull requests

Environ 150 crédits chacune au niveau par défaut, 25 en *Lite*. **Qui paie ?**

- **Jusqu'au 29 décembre 2026**, si l'administrateur n'a rien choisi : l'auteur de la pull request, sur son propre plafond.
- **À partir du 30 décembre 2026**, si rien n'est choisi : [l'organisation](https://github.blog/changelog/2026-11-25-copilot-code-review-billing-will-default-to-the-organization/). Le plafond de la personne n'est plus touché, mais l'entreprise paie toujours.

Usage courant, quand la personne paie :

| Métier | Pull requests par semaine | Sans relecture | Relecture par défaut, 1,5 passage | Boîte à outils, *Lite*, 1 passage |
|---|---|---|---|---|
| Développeur C# / .NET | 4 | 2 200 | 5 900 (46 %) | 2 000 (15 %) |
| Développeur Python | 4 | 1 600 | 5 200 (41 %) | 1 500 (12 %) |
| Développeur web | 4 | 1 100 | 4 900 (38 %) | 1 200 (9 %) |
| Développeur embarqué | 2 | 1 400 | 3 200 (25 %) | 1 100 (9 %) |
| Architecte logiciel | 1 | 3 800 | 4 600 (36 %) | 3 000 (24 %) |
| Ingénieur DevOps | 4 | 1 100 | 4 800 (38 %) | 1 100 (8 %) |
| Ingénieur CI | 5 | 850 | 5 400 (42 %) | 1 000 (8 %) |
| Ingénieur cloud Azure | 3 | 1 000 | 3 900 (30 %) | 970 (8 %) |
| Ingénieur configuration | 3 | 630 | 3 400 (27 %) | 700 (5 %) |
| Ingénieur test | 3 | 590 | 3 300 (26 %) | 680 (5 %) |
| Analyste de données | 1 | 640 | 1 500 (12 %) | 470 (4 %) |

## L'économie dépend du poste

Usage courant, boîte à outils seule, comparée à trois façons dont Copilot est réglé aujourd'hui.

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
