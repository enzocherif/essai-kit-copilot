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
| Haiku 5.5, GPT-6 Luna | 770 → **1 600** | 240 → **360** |
| Sonnet 5.5 | 44 → **88** | 16 → **24** |
| Opus 5.5 | 22 → **44** | 8 → **12** |
| Fable 5.2 | 12 → **23** | 5 → **7** |

**Le choix du modèle compte bien plus que tout le reste** : avec un modèle rapide, le plafond est presque hors d'atteinte.

## Usage courant

| Métier | Aujourd'hui (part du plafond) | Boîte à outils | Écart | Et modèle fort 2 fois moins | Écart |
|---|---|---|---|---|---|
| **Développeur C# / .NET** : logiciel de supervision | 2 200 (17 %) | 1 400 | -34 % | 810 | -62 % |
| **Développeur Python** : outils internes, Flask | 1 500 (12 %) | 960 | -38 % | 580 | -62 % |
| **Développeur web** : écrans et tableaux de bord | 1 200 (9 %) | 700 | -39 % | 430 | -62 % |
| **Développeur embarqué** : C, sur calculateur | 1 400 (11 %) | 850 | -38 % | 480 | -64 % |
| **Architecte logiciel** : choix techniques, relecture | 3 900 (30 %) | 2 700 | -30 % | 1 500 | -62 % |
| **Ingénieur DevOps** : déploiements, scripts | 1 100 (8 %) | 580 | -46 % | 350 | -67 % |
| **Ingénieur CI** : chaînes de construction | 840 (7 %) | 360 | -57 % | 220 | -74 % |
| **Ingénieur cloud Azure** : Bicep, réseaux, droits | 1 100 (8 %) | 560 | -47 % | 330 | -69 % |
| **Ingénieur configuration** : paramètres et versions par site | 620 (5 %) | 350 | -44 % | 230 | -63 % |
| **Ingénieur test** : essais et validation | 580 (5 %) | 280 | -51 % | 170 | -70 % |
| **Ingénieur exigences** : traçabilité, spécifications | 480 (4 %) | 260 | -45 % | 160 | -67 % |
| **Relecteur de documents** : manuels et spécifications | 690 (5 %) | 460 | -33 % | 280 | -59 % |
| **Analyste de données** : journaux d'exploitation | 640 (5 %) | 320 | -49 % | 190 | -70 % |
| **Support logiciel** : incidents du terrain | 420 (3 %) | 150 | -64 % | 100 | -75 % |
| **Chef de projet technique** : suivi, synthèses | 160 (1 %) | 60 | -65 % | 40 | -76 % |

**Personne n'approche son plafond.** Le gain ici, c'est de l'argent pour l'entreprise, ou de la place pour utiliser un modèle fort plus souvent.

## Usage intensif

Deux fois plus de demandes, deux fois plus longues, et le modèle fort (Sonnet) deux fois plus souvent.

<picture>
<source media="(prefers-color-scheme: dark)" srcset="../mesures/images/metiers-sombre.svg">
<img alt="Crédits par mois et par métier, en usage intensif" src="../mesures/images/metiers-clair.svg" width="100%">
</picture>

| Métier | Aujourd'hui | Boîte à outils | Et modèle fort 2 fois moins |
|---|---|---|---|
| Développeur C# / .NET | **12 800** (arrêt vers le jour 21) | 9 200 | 5 000 |
| Développeur Python | 8 600 | 6 000 | 3 300 |
| Développeur web | 6 400 | 4 400 | 2 500 |
| Développeur embarqué | 8 000 | 5 700 | 3 100 |
| Architecte logiciel | **16 200** (arrêt vers le jour 17) | **12 800** (arrêt vers le jour 21) | 6 900 |
| Ingénieur DevOps | 5 800 | 3 600 | 2 000 |
| Ingénieur CI | 4 100 | 2 100 | 1 200 |
| Ingénieur cloud Azure | 5 800 | 3 700 | 2 000 |
| Ingénieur configuration | 3 000 | 2 000 | 1 200 |
| Ingénieur test | 2 600 | 1 500 | 850 |
| Ingénieur exigences | 2 600 | 1 700 | 930 |
| Relecteur de documents | 4 200 | 3 200 | 1 800 |
| Analyste de données | 3 000 | 1 700 | 970 |
| Support logiciel | 1 500 | 620 | 380 |
| Chef de projet technique | 600 | 230 | 140 |

Métiers bloqués avant la fin du mois : **2 aujourd'hui, 1 avec la boîte à outils, 0 avec le modèle fort deux fois moins souvent.**

### Le même usage, avec Opus à la place de Sonnet

Seuls les métiers qui risquent de dépasser sont montrés.

| Métier | Aujourd'hui | Boîte à outils | Et Opus 2 fois moins |
|---|---|---|---|
| Développeur C# / .NET | **25 200** (arrêt vers le jour 11) | **18 100** (arrêt vers le jour 16) | 9 500 |
| Développeur Python | **16 700** (arrêt vers le jour 16) | 11 700 (13 mois sur 100 dépassent) | 6 100 |
| Développeur web | 12 200 (49 mois sur 100 dépassent) | 8 300 | 4 500 |
| Développeur embarqué | **15 900** (arrêt vers le jour 17) | 11 200 (7 mois sur 100 dépassent) | 6 000 |
| Architecte logiciel | **32 300** (arrêt vers le jour 9) | **25 700** (arrêt vers le jour 11) | **13 300** (arrêt vers le jour 21) |
| Ingénieur DevOps | 11 200 (20 mois sur 100 dépassent) | 6 900 | 3 700 |
| Ingénieur cloud Azure | 11 400 (27 mois sur 100 dépassent) | 7 200 | 3 800 |

Métiers bloqués : **4 aujourd'hui, 2 avec la boîte à outils, 1 avec Opus deux fois moins souvent.**

## Les relectures automatiques de pull requests

Environ 150 crédits chacune au niveau par défaut, 25 en *Lite*. **Qui paie ?**

- **Jusqu'au 29 décembre 2026**, si l'administrateur n'a rien choisi : l'auteur de la pull request, sur son propre plafond.
- **À partir du 30 décembre 2026**, si rien n'est choisi : [l'organisation](https://github.blog/changelog/2026-11-25-copilot-code-review-billing-will-default-to-the-organization/). Le plafond de la personne n'est plus touché, mais l'entreprise paie toujours.

Usage courant, quand la personne paie :

| Métier | Pull requests par semaine | Sans relecture | Relecture par défaut, 1,5 passage | Boîte à outils, *Lite*, 1 passage |
|---|---|---|---|---|
| Développeur C# / .NET | 4 | 2 200 | 5 800 (46 %) | 1 800 (14 %) |
| Développeur Python | 4 | 1 500 | 5 200 (41 %) | 1 400 (11 %) |
| Développeur web | 4 | 1 200 | 4 900 (38 %) | 1 100 (9 %) |
| Développeur embarqué | 2 | 1 400 | 3 200 (25 %) | 1 000 (8 %) |
| Architecte logiciel | 1 | 3 900 | 4 700 (37 %) | 2 900 (22 %) |
| Ingénieur DevOps | 4 | 1 100 | 4 800 (38 %) | 990 (8 %) |
| Ingénieur CI | 5 | 840 | 5 400 (42 %) | 880 (7 %) |
| Ingénieur cloud Azure | 3 | 1 100 | 3 900 (30 %) | 900 (7 %) |
| Ingénieur configuration | 3 | 620 | 3 400 (27 %) | 650 (5 %) |
| Ingénieur test | 3 | 580 | 3 300 (26 %) | 590 (5 %) |
| Analyste de données | 1 | 640 | 1 500 (12 %) | 410 (3 %) |

## L'économie dépend du poste

Usage courant, boîte à outils seule, comparée à trois façons dont Copilot est réglé aujourd'hui.

**Pourquoi moins que dans [l'étude](../ETUDE.md) ?** L'étude mesure des demandes courtes. Ici, une demande est supposée une à quatre fois plus longue, pour se rapprocher d'une vraie journée. Le gain porte surtout sur le début de chaque demande : plus elle est longue, plus il se dilue.

| Métier | Peu d'outils | 95 outils | 3 serveurs MCP |
|---|---|---|---|
| Développeur C# / .NET | -16 % | -41 % | -42 % |
| Développeur Python | -18 % | -44 % | -46 % |
| Développeur web | -20 % | -45 % | -46 % |
| Développeur embarqué | -16 % | -42 % | -44 % |
| Architecte logiciel | -14 % | -33 % | -34 % |
| Ingénieur DevOps | -27 % | -53 % | -53 % |
| Ingénieur CI | -39 % | -61 % | -59 % |
| Ingénieur cloud Azure | -24 % | -51 % | -52 % |
| Ingénieur configuration | -21 % | -49 % | -50 % |
| Ingénieur test | -30 % | -57 % | -57 % |
| Ingénieur exigences | -24 % | -49 % | -50 % |
| Relecteur de documents | -15 % | -38 % | -39 % |
| Analyste de données | -28 % | -56 % | -57 % |
| Support logiciel | -49 % | -69 % | -66 % |
| Chef de projet technique | -54 % | -72 % | -68 % |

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
