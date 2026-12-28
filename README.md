<h1 align="center">Boîte à outils Copilot économe</h1>

<p align="center"><b>Des demandes moins chères dans le chat de GitHub Copilot : −24 % sur du code, −66 % avec des tickets, un wiki ou un pipeline.</b><br>
Mesuré dans le vrai VS Code, sur 198 demandes posées deux fois. Vous changez une seule chose : l'agent choisi dans la liste du chat de VS Code.</p>

<p align="center">
<a href="https://github.com/enzocherif/essai-kit-copilot/actions/workflows/essai.yml"><img alt="Tests Windows" src="https://github.com/enzocherif/essai-kit-copilot/actions/workflows/essai.yml/badge.svg"></a>
<img alt="Python 3.9 ou plus" src="https://img.shields.io/badge/python-3.9%2B-257de0">
<img alt="Aucune dépendance" src="https://img.shields.io/badge/d%C3%A9pendances-aucune-257de0">
</p>

<p align="center"><a href="#essayer">Essayer</a> · <a href="#installer">Installer</a> · <a href="kit/LISEZMOI.md">Notice</a> · <a href="ETUDE.md">L'étude</a></p>

<picture>
<source media="(prefers-color-scheme: dark)" srcset="mesures/images/etude-vscode-sombre.svg">
<img alt="Réponses justes et crédits par demande dans VS Code, sans et avec la boîte à outils" src="mesures/images/etude-vscode-clair.svg" width="100%">
</picture>

## Les résultats

| | | Comment on le sait |
|---|---|---|
| **−24 %** | de crédits sur du code et des fichiers | 138 demandes dans le vrai VS Code, posées sans puis avec la boîte à outils |
| **−66 %** | quand Copilot lit des tickets, un wiki ou un pipeline | 50 demandes, même essai |
| **194 contre 187** | réponses justes sur 198, avec puis sans : pas de perte visible | les réponses sont contrôlées par un programme |

- **Crédit** : l'unité de facturation de Copilot, 0,01 $.
- **En moyenne, −47 %** sur nos vingt types de demandes. Cette moyenne est tirée vers le haut par les serveurs, et par la relecture de documents qu'un petit programme fait maintenant sans IA (−92 %). Une demande isolée peut s'en écarter, et parfois coûter plus cher.
- **Face à un Copilot déjà bien réglé**, avec très peu d'outils : −32 %, sur 2 000 cas simulés.
- **Avec Haiku et Sonnet** aussi : −27 % avec Haiku, −25 % avec Sonnet, sur 100 demandes dans Copilot en ligne de commande. Sur du code seul, −12 % et −18 %.
- **Pas encore prouvé** : Haiku et Sonnet dans VS Code même, et Opus. L'essai dans VS Code utilisait l'offre gratuite, où Copilot choisit un modèle rapide (MAI Code 2 Flash ou GPT-6 Luna). [Ce qui est prouvé, et ce qui ne l'est pas](ETUDE.md#3-ce-qui-est-prouvé-et-ce-qui-ne-lest-pas).

## Le problème

Un modèle d'IA n'a pas de mémoire. Pour changer une ligne, Copilot fait environ cinq allers-retours avec lui, et **renvoie tout à chaque fois**, à commencer par le mode d'emploi de tous ses outils.

<picture>
<source media="(prefers-color-scheme: dark)" srcset="mesures/images/etude-appels-sombre.svg">
<img alt="La taille de ce qui est envoyé à chaque aller-retour" src="mesures/images/etude-appels-clair.svg" width="100%">
</picture>

<sub>Un token est un morceau de mot : 1 000 tokens font environ 750 mots.</sub>

## La solution

```mermaid
flowchart LR
    V([Votre demande]) --> E["<b>Agent Eco</b><br>une dizaine d'outils<br>au lieu de 19 à 185"]
    E <-->|une commande| F["<b>Filtre</b><br>ne garde que l'utile"]
    F <--> M[("Tickets, wiki,<br>pipelines")]
    E -->|j'ai fini| T["<b>Vos tests</b><br>réussis : réponse"]
    T -->|échec : il corrige| E
```

| Pièce | Le gaspillage qu'elle évite |
|---|---|
| **Liste d'outils courte** | Renvoyer des dizaines d'outils qui ne servent pas |
| **Serveurs au terminal** | Charger le catalogue de chaque serveur MCP (un programme qui relie Copilot à vos tickets, votre wiki…) |
| **Filtre** | Faire lire 200 tickets au modèle pour en trouver un |
| **Relecture sans IA** | Faire relire un document entier par le modèle pour trouver un lien cassé |
| **Contrôle final** | Découvrir plus tard que les tests ne passent plus |

<picture>
<source media="(prefers-color-scheme: dark)" srcset="mesures/images/etude-avant-apres-sombre.svg">
<img alt="La même demande, avec Copilot bien réglé puis avec la boîte à outils" src="mesures/images/etude-avant-apres-clair.svg" width="100%">
</picture>

<sub>Moyenne de 2 000 cas simulés, face à un Copilot déjà bien réglé.</sub>

## Essayer

En 20 secondes, sans Copilot et sans dépenser un crédit :

```
git clone https://github.com/enzocherif/essai-kit-copilot
cd essai-kit-copilot
python demo.py
```

```
Un projet branche a trois serveurs : tickets, wiki, pipelines.

1. Ce que Copilot envoie a chaque etape, meme pour changer une ligne
--------------------------------------------------------------------
  Sans : le mode d'emploi complet   ############################  18 430 tokens
  Avec : une commande a taper       #                                343 tokens

2. « Quel ticket parle du module D73 ? »
----------------------------------------
  Sans : 200 tickets a lire         ############################  40 603 tokens
  Avec : le ticket cherche          #                                129 tokens

  La reponse recue par le modele :

    [1 of 200 items match, 1 shown from 0]
    ticket 13012 : « Le module D73 est debranche depuis le 15 septembre. »

3. L'agent dit « j'ai fini », mais il a casse un test
-----------------------------------------------------
  Remise passee a 20 % par erreur   -> RENVOYE AU TRAVAIL, avec le message du test
  Remise corrigee                   -> accepte, sans depenser un token

Et dans votre projet ?   python kit/diagnostic.py --jours 30
```

## Installer

Il faut Git, Python 3.9 ou plus, et VS Code avec Copilot. Votre projet doit être un dépôt Git.

```
cd kit
python diagnostic.py --jours 30
python installer.py CHEMIN_DU_PROJET
```

1. **`diagnostic.py`** montre où partent vos crédits aujourd'hui. Gratuit, et rien n'est envoyé.
2. **`installer.py`** ajoute la boîte à outils au projet, sans écraser vos fichiers. S'il affiche « Tests automatiques : DESACTIVES », suivre [la notice](kit/LISEZMOI.md). Pour tout retirer : `--desinstaller`.
3. **Dans VS Code** : ouvrir la racine du projet et l'approuver. Nouveau chat, cible **Copilot** (pas Local), agent **Eco**, modèle **Haiku**.
4. **Une seule fois** : taper `/carte-projet`, pour que Copilot n'ait plus à chercher dans tout le projet.

La suite, et quoi faire si ça ne marche pas : [la notice](kit/LISEZMOI.md).

## La facture ne vient pas que de là

Pour un développeur, les relectures automatiques de pull requests peuvent coûter plus que tout le reste. Elles se règlent sur GitHub, sans rien installer. Dans l'exemple ci-dessous, la boîte à outils seule n'enlève que 15 % : elle n'agit pas sur ces relectures.

<picture>
<source media="(prefers-color-scheme: dark)" srcset="mesures/images/etude-leviers-sombre.svg">
<img alt="La consommation mensuelle d'un développeur, en changeant une chose à la fois" src="mesures/images/etude-leviers-clair.svg" width="100%">
</picture>

Où cliquer, avec un message prêt pour l'administrateur : [réduire la facture](kit/FACTURE.md).

## Les longues conversations

Avec Haiku, tout change au-delà de 100 000 tokens : **le prix est multiplié par cinq**, et Copilot en ligne de commande dépasse sans prévenir.

<picture>
<source media="(prefers-color-scheme: dark)" srcset="mesures/images/etude-conversations-sombre.svg">
<img alt="Crédits dépensés dans une conversation de 28 demandes avec Haiku" src="mesures/images/etude-conversations-clair.svg" width="100%">
</picture>

La boîte à outils règle Copilot pour rester sous cette limite. Ce réglage seul fait l'essentiel : vous pouvez aussi le faire sans elle ([le détail](ETUDE.md#6-quand-le-gain-baisse)).

## Quand elle aide moins

- **Beaucoup de serveurs branchés, longue conversation** : le gain se dilue. En simulation, il passe de 52 % après une demande à 27 % après dix.
- **Un gain qui reste sous le forfait de votre licence ne baisse pas la facture.** Il laisse de la place pour un modèle plus fort.
- **En mode Local ou Ask**, le contrôle final ne tourne pas.
- **Elle ne bloque aucune commande** : faire un commit avant chaque tâche.

## Aller plus loin

| Document | Pour |
|---|---|
| [Notice](kit/LISEZMOI.md) | Utiliser, régler, dépanner |
| [Réduire la facture](kit/FACTURE.md) | Tout ce qui coûte, du plus rentable au moins rentable |
| [Serveurs MCP](kit/MCP.md) | Brancher tickets, wiki, pipelines |
| **[L'étude](ETUDE.md)** | Les essais, et pourquoi ça marche, du plus simple au plus technique |
| [Quinze métiers](simulation/METIERS.md) | Un mois simulé pour chacun, avec 12 800 crédits par personne |
| [Plan de test](PLAN-DE-TEST.md) | Refaire les essais, ou les lancer sur vos tâches |

<details>
<summary>Annexes : fiches des essais, statistiques, historique</summary>

- [Les vingt tests](simulation/FICHES.md), chacun lancé sur cent cas
- [Anciens essais dans VS Code](mesures/STATISTIQUES.md), versions 6 à 8
- [Fidélité du simulateur](simulation/SIMULATION.md)
- [Dépôts comparés](historique/DEPOTS.md)
- [Versions](kit/VERSIONS.md) et [journal complet](historique/JOURNAL.md), échecs compris

</details>

<sub>Projet personnel, sans lien avec GitHub ni Microsoft.</sub>
