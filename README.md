<h1 align="center">Boîte à outils Copilot économe</h1>

<p align="center"><b>Des demandes moins chères dans le chat de GitHub Copilot : −24 % sur du code, −66 % avec des tickets, un wiki ou un pipeline.</b><br>
Première mesure dans VS Code, sur 198 demandes posées deux fois, avec un compte gratuit et un modèle rapide. <b>Sur de longues tâches avec Haiku, le gain est plus petit : −15 %</b>, et il dépend beaucoup de la tâche. Vous changez une seule chose : l'agent choisi dans la liste du chat de VS Code.</p>

<p align="center">
<a href="https://github.com/enzocherif/essai-kit-copilot/actions/workflows/essai.yml"><img alt="Tests Windows" src="https://github.com/enzocherif/essai-kit-copilot/actions/workflows/essai.yml/badge.svg"></a>
<img alt="Python 3.9 ou plus" src="https://img.shields.io/badge/python-3.9%2B-257de0">
<img alt="Aucune dépendance" src="https://img.shields.io/badge/d%C3%A9pendances-aucune-257de0">
</p>

<p align="center"><a href="#essayer">Essayer</a> · <a href="#installer">Installer</a> · <a href="kit/LISEZMOI.md">Notice</a> · <a href="ETUDE.md">L'étude</a></p>

<picture>
<source media="(prefers-color-scheme: dark)" srcset="etude/images/vscode-sombre.svg">
<img alt="Réponses justes et crédits par demande dans VS Code, sans et avec la boîte à outils" src="etude/images/vscode-clair.svg" width="100%">
</picture>

## Les résultats

| | | Comment on le sait |
|---|---|---|
| **−24 %** | de crédits sur du code et des fichiers | 138 demandes dans le vrai VS Code, posées sans puis avec la boîte à outils |
| **−66 %** | quand Copilot lit des tickets, un wiki ou un pipeline | 50 demandes, même essai |
| **194 contre 187** | réponses justes sur 198, avec puis sans : pas de perte visible | les réponses sont contrôlées par un programme |
| **−15 %** | sur de longues tâches avec Haiku (entre −30 et −3 %) | 24 tâches en ligne de commande, faites sans puis avec. 22 réussies avec, 23 sans |

- **Crédit** : l'unité de facturation de Copilot, 0,01 $.
- **En moyenne, −47 %** sur nos vingt types de demandes. Cette moyenne est tirée vers le haut par les serveurs, et par la relecture de documents qu'un petit programme fait maintenant sans IA (−92 %). Une demande isolée peut s'en écarter, et parfois coûter plus cher.
- **Avec Haiku et Sonnet** aussi : −27 % avec Haiku, −25 % avec Sonnet, sur 100 demandes dans Copilot en ligne de commande. Sur du code seul, −12 % et −18 %.
- **Sur les longues tâches, tout dépend du travail.** Site web : −66 %. Tableau de bord : −31 %. Application .NET et merge request : environ −20 %. Parseur à partir de spécifications : −3 %. **Sur la seule tâche écrite par quelqu'un qui n'avait pas vu la boîte à outils : +2 %, donc aucun gain.** [Les résultats](etude/RESULTATS-HAIKU.md).
- **Longues tâches avec Sonnet** : −10 % sur cinq tâches, trop peu pour conclure. Même tendance, et toujours aucun gain sur cette dernière tâche. [Les résultats](etude/RESULTATS-SONNET.md).
- **Pas encore prouvé** : Haiku et Sonnet dans VS Code même, et Opus. L'essai dans VS Code utilisait l'offre gratuite, où Copilot choisit un modèle rapide (MAI Code 2 Flash ou GPT-6 Luna). [Les limites](ETUDE.md#6-limites).

- **Nouveau, version 15** : sur une tâche, Copilot Fusion Standard a coûté **4,5 fois** le prix de Haiku. Choisir l'agent Eco fait passer VS Code sur Haiku tout seul. Et Copilot respecte un choix fait dans un ancien chat **8 fois sur 12, contre 1 sans** la boîte à outils. Sur huit tâches de code ordinaires, à modèle égal, elle ne fait rien économiser. [Les résultats](etude/RESULTATS-15.md).

## Le problème

Un modèle d'IA n'a pas de mémoire. Pour changer une ligne, Copilot fait environ cinq allers-retours avec lui, et **renvoie tout à chaque fois**, à commencer par le mode d'emploi de tous ses outils.

```mermaid
flowchart LR
    A["<b>1.</b> Lire"] --> B["<b>2.</b> Chercher"] --> C["<b>3.</b> Modifier"] --> D["<b>4.</b> Tester"] --> E["<b>5.</b> Répondre"]
    T["Liste d'outils<br>+ consignes<br>+ toute la conversation"] -.->|renvoyés à chaque étape| A & B & C & D & E
```

<sub>Un token est un morceau de mot : 1 000 tokens font environ 750 mots.</sub>

## La solution

```mermaid
flowchart LR
    V([Votre demande]) --> E["<b>Agent Eco</b><br>une dizaine d'outils<br>au lieu de 25 à 168"]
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
| **Commandes prêtes** | Relire vingt spécifications pour trouver un bit changé, ouvrir un journal de 50 Mo, ou regarder la CI toutes les minutes. Gain très variable d'une tâche à l'autre : [les mesures](etude/RESULTATS-HAIKU.md) |
| **Contrôle final** | Découvrir plus tard que les tests ne passent plus |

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

L'installation s'adapte au projet et au PC. Elle reconnaît les tests de 12 langages (C#, Python, JavaScript, Java, Kotlin, C++, Go, Rust, PHP, Ruby, Swift, Dart) et les pipelines de GitLab, GitHub, Azure DevOps et Jenkins. Elle dit aussi ce qui manque sur ce PC.

La suite, et quoi faire si ça ne marche pas : [la notice](kit/LISEZMOI.md).

## La facture ne vient pas que de là

Pour un développeur, les relectures automatiques de pull requests peuvent coûter plus que tout le reste. Elles se règlent sur GitHub, sans rien installer. Où cliquer, avec un message prêt pour l'administrateur : [réduire la facture](kit/FACTURE.md).

## Les longues conversations

Avec Haiku, tout change au-delà de 100 000 tokens : **le prix est multiplié par cinq**, et Copilot en ligne de commande dépasse sans prévenir.

<picture>
<source media="(prefers-color-scheme: dark)" srcset="etude/images/conversations-sombre.svg">
<img alt="Crédits dépensés dans une conversation de 28 demandes avec Haiku" src="etude/images/conversations-clair.svg" width="100%">
</picture>

La boîte à outils règle Copilot pour rester sous cette limite. Ce réglage seul fait l'essentiel : vous pouvez aussi le faire sans elle ([le détail](ETUDE.md#dans-une-longue-conversation)).

## Quand elle aide moins

- **Sur du petit code avec Haiku, en ligne de commande** : −12 % seulement, et l'essai ne suffit pas à le prouver.
- **Sur une grosse fonction à écrire**, dans un projet de cent fichiers : aucun gain, ni avec Haiku ni avec Sonnet.
- **Elle ne rend pas Copilot plus fiable** sur les longues tâches : 22 réussies sur 24, contre 23 sans elle.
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
| Longues tâches : [Haiku](etude/RESULTATS-HAIKU.md), [Sonnet](etude/RESULTATS-SONNET.md) | Les résultats et les échecs |
| [Protocole](PROTOCOLE.md) | Comment cette étude est menée, et comment la refaire |

Et aussi : [dépôts comparés](etude/DEPOTS.md), [changements par version](kit/VERSIONS.md).

<sub>Projet personnel, sans lien avec GitHub ni Microsoft.</sub>
