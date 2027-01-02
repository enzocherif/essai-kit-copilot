# L'étude

> **Cette page porte sur des demandes courtes.** Sur 24 longues tâches avec Haiku, le gain est plus petit : −15 %, et aucun sur la seule tâche écrite sans connaître la boîte à outils. [Résultats avec Haiku](etude/RESULTATS-HAIKU.md), [premier essai avec Sonnet](etude/RESULTATS-SONNET.md), et leur [protocole](PROTOCOLE.md).

Tous les chiffres viennent de vrais modèles, dans le vrai Copilot, avec de vrais crédits. Les versions précédentes de cette page utilisaient surtout un faux modèle : ces essais ont été retirés.

**Sommaire** : [1. Premières mesures](#1-premières-mesures) · [2. Pourquoi Copilot coûte](#2-pourquoi-copilot-coûte) · [3. L'équation](#3-léquation) · [4. Ce que d'autres ont essayé](#4-ce-que-dautres-ont-essayé) · [5. Nos erreurs](#5-nos-erreurs) · [6. Limites](#6-limites) · [7. L'essayer sur votre travail](#7-lessayer-sur-votre-travail)

## 1. Premières mesures

### Dans VS Code

Un programme a posé les mêmes demandes à Copilot : une fois dans un projet normal, une fois dans un projet avec la boîte à outils. Il a relevé les crédits facturés et contrôlé la réponse.

<picture>
<source media="(prefers-color-scheme: dark)" srcset="etude/images/vscode-sombre.svg">
<img alt="Réponses justes et crédits par demande dans VS Code, sans et avec la boîte à outils" src="etude/images/vscode-clair.svg" width="100%">
</picture>

**−24 % de crédits sur du code, −66 % avec un serveur, sans perte de justesse visible.**

<sub>**Crédit** : l'unité de facturation de Copilot, 0,01 $. **Serveur MCP** : un programme qui relie Copilot à vos tickets, votre wiki, vos pipelines. **CI** : la machine qui lance les tests à chaque changement.</sub>

| Demandes | Cas | Crédits par demande | Écart (intervalle à 95 %) | Réponses justes | Cas moins chers |
|---|---|---|---|---|---|
| Code et fichiers | 138 | 0,33 → **0,25** | -24 % (16 à 33) | 136 → 136 | 111 sur 138 |
| Relire un document | 10 | 0,84 → **0,07** | -92 % (90 à 93) | 10 → 10 | 10 sur 10 |
| Serveur MCP | 50 | 0,66 → **0,22** | -66 % (49 à 80) | 41 → 48 | 50 sur 50 |
| **Tout** | 198 | 0,44 → **0,23** | -47 % (31 à 60) | 187 → 194 | 171 sur 198 |

- **« Intervalle à 95 % »** : avec d'autres demandes du même genre, l'économie moyenne tomberait presque toujours dans cette fourchette. Une demande isolée peut s'en écarter, et même coûter plus cher.
- **Le modèle est choisi par Copilot**, car le compte était gratuit : MAI Code 2 Flash ou GPT-6 Luna, deux modèles rapides.
- **La relecture de documents tire la moyenne vers le haut** : un petit programme sans IA y remplace le modèle.

<details>
<summary>Le détail, demande par demande</summary>

| Demande | Cas | Crédits par demande | Écart | Réponses justes |
|---|---|---|---|---|
| Règle métier en C# | 10 | 0,29 → 0,24 | -15 % | 10 → 10 |
| Corriger un outil Python | 10 | 0,42 → 0,31 | -25 % | 10 → 10 |
| Modifier une page web | 10 | 0,33 → 0,25 | -25 % | 10 → 10 |
| Corriger du C embarqué | 10 | 0,30 → 0,28 | -6 % | 10 → 10 |
| Changer un déploiement | 10 | 0,25 → 0,19 | -25 % | 10 → 10 |
| Changer l'infrastructure Azure | 10 | 0,30 → 0,25 | -14 % | 10 → 10 |
| Changer un paramètre sur plusieurs sites | 10 | 0,32 → 0,30 | -7 % | 10 → 10 |
| Écrire des tests depuis une spécification | 10 | 0,35 → 0,23 | -32 % | 10 → 10 |
| Mettre à jour un document | 10 | 0,27 → 0,22 | -16 % | 10 → 10 |
| Comparer deux configurations | 10 | 0,26 → 0,19 | -27 % | 10 → 10 |
| Compter dans un gros journal | 10 | 0,16 → 0,14 | -16 % | 8 → 10 |
| Traçabilité des exigences | 10 | 0,31 → 0,17 | -45 % | 10 → 10 |
| Relire un document | 10 | 0,84 → 0,07 | -92 % | 10 → 10 |
| Relire un changement | 10 | 0,51 → 0,26 | -48 % | 10 → 8 |
| Question d'architecture | 8 | 0,64 → 0,51 | -20 % | 8 → 8 |
| Trouver un ticket par un mot | 10 | 0,83 → 0,21 | -74 % | 10 → 9 |
| Compter des tickets | 10 | 0,40 → 0,11 | -73 % | 9 → 10 |
| Lire une valeur dans un wiki | 10 | 0,74 → 0,13 | -83 % | 7 → 9 |
| Trouver pourquoi la CI a échoué | 10 | 0,60 → 0,19 | -69 % | 9 → 10 |
| Réparer la CI | 10 | 0,73 → 0,47 | -35 % | 6 → 10 |

Dix cas par ligne : assez pour voir une tendance, pas pour conclure sur une seule demande.

</details>

<details>
<summary>Ce résultat tient-il si on regarde autrement ?</summary>

| On garde | Cas | Écart (intervalle à 95 %) | Réponses justes |
|---|---|---|---|
| Tous les cas | 198 | -47 % (31 à 60) | 187 → 194 |
| Si le début n'était jamais déjà dans le cache | 198 | -45 % (34 à 56) | 187 → 194 |
| Sans la relecture de document | 188 | -42 % (28 à 55) | 177 → 184 |
| Code et fichiers, sans la relecture de document | 138 | -24 % (16 à 33) | 136 → 136 |
| Seulement quand Copilot a pris GPT-6 Luna des deux côtés | 55 | -32 % (15 à 49) | 50 → 55 |
| Seulement quand Copilot a pris MAI Code 2 Flash des deux côtés | 134 | -54 % (33 à 69) | 128 → 132 |

</details>

### Avec Haiku et Sonnet, en ligne de commande

| Modèle et demandes | Cas | Crédits par demande | Écart (intervalle à 95 %) | Réponses justes |
|---|---|---|---|---|
| **Haiku 5.5** : code et fichiers | 42 | 0,46 → **0,40** | -12 % (-1 à 25) | 42 → 42 |
| **Haiku 5.5** : Serveur MCP | 15 | 0,53 → **0,28** | -48 % (38 à 53) | 15 → 14 |
| **Haiku 5.5** : tout | 60 | 0,50 → **0,36** | -27 % (11 à 42) | 60 → 59 |
| **Sonnet 5.5** : code et fichiers | 28 | 5,38 → **4,44** | -18 % (6 à 27) | 28 → 28 |
| **Sonnet 5.5** : Serveur MCP | 10 | 5,90 → **3,70** | -37 % (23 à 52) | 9 → 8 |
| **Sonnet 5.5** : tout | 40 | 5,56 → **4,17** | -25 % (15 à 34) | 39 → 38 |

- **Le gain est plus petit que dans VS Code**, surtout sur du code avec Haiku : la fourchette touche zéro, donc rien n'est prouvé pour ce cas. Copilot en ligne de commande charge moins d'outils au départ.
- **Un effort de réflexion bas** semble faire gagner un peu plus. Il se choisit à côté du modèle, sans rien installer :

| Haiku, sur les mêmes cas | Cas | Crédits par demande | Écart (intervalle à 95 %) | Réponses justes |
|---|---|---|---|---|
| Réflexion basse, sans la boîte à outils | 60 | 0,50 → **0,46** | -7 % (-2 à 14) | 60 → 58 |
| La boîte à outils | 60 | 0,50 → **0,36** | -27 % (11 à 42) | 60 → 59 |
| La boîte à outils et réflexion basse | 60 | 0,50 → **0,31** | -38 % (27 à 49) | 60 → 59 |

### Dans une longue conversation

Avec Haiku, **tout coûte cinq fois plus cher au-delà de 100 000 tokens**. Copilot en ligne de commande dépasse cette limite sans prévenir.

<picture>
<source media="(prefers-color-scheme: dark)" srcset="etude/images/conversations-sombre.svg">
<img alt="Crédits dépensés dans une conversation de 28 demandes avec Haiku" src="etude/images/conversations-clair.svg" width="100%">
</picture>

| Haiku, une seule conversation | Conversations | Crédits après 7 demandes | après 14 | après 28 | Réponses justes | dont questions de mémoire |
|---|---|---|---|---|---|---|
| Copilot, tel quel | 6 | 3,2 | 8,7 | **40,6** | 165 sur 168 | 23 sur 24 |
| Copilot, fenêtre au tarif normal | 5 | 3,4 | 6,0 | **10,1** | 135 sur 140 | 19 sur 20 |
| Boîte à outils | 5 | 2,3 | 4,1 | **7,6** | 131 sur 140 | 16 sur 20 |
| Boîte à outils, résumé plus tôt | 5 | 2,0 | 3,3 | **5,9** | 136 sur 140 | 17 sur 20 |

- **Le réglage qui compte s'appelle `contextTier: default`.** Copilot résume alors la conversation avant la limite. L'installateur le pose, mais n'importe qui peut le faire. À lui seul, il divise le prix par quatre.
- **La première ligne vient d'autres conversations que les trois suivantes.** La nouvelle étude compare les mêmes.
- **Résumer fait parfois oublier.** Pour un sujet nouveau, ouvrir un nouveau chat.
- **Avec Sonnet**, pas de saut de prix : 83 crédits sans, 60 avec, pour une seule conversation de chaque côté.

Les données brutes : [`etude/premieres-mesures`](etude/premieres-mesures).

## 2. Pourquoi Copilot coûte

Un modèle d'IA n'a pas de mémoire. Pour une seule demande, Copilot fait environ cinq allers-retours avec lui : lire un fichier, chercher, modifier, tester, répondre. **À chaque fois, il renvoie tout depuis le début.**

```mermaid
flowchart LR
    A["<b>1.</b> Lire"] --> B["<b>2.</b> Chercher"] --> C["<b>3.</b> Modifier"] --> D["<b>4.</b> Tester"] --> E["<b>5.</b> Répondre"]
    T["Liste d'outils<br>+ consignes<br>+ toute la conversation"] -.->|renvoyés à chaque étape| A & B & C & D & E
```

La liste d'outils repart même quand aucun de ces outils ne sert. **La boîte à outils la raccourcit.** Les serveurs n'y sont plus : le modèle les appelle par une commande, et un filtre ne garde que l'utile de leurs réponses.

## 3. L'équation

Pour une conversation de *n* allers-retours, on additionne à chaque fois :

> **prix = déjà envoyé × tarif du cache + nouveau × plein tarif + écrit × tarif de sortie**

Trois conséquences, vraies sans aucun essai :

**A. Retirer un outil inutile fait toujours gagner.** Un texte de *F* tokens présent dès le début coûte *F × (plein tarif + (n − 1) × tarif du cache)*. C'est positif quel que soit *n*.

**B. Une réponse coûte plus que sa taille.** Reçue tôt, elle est relue à tous les allers-retours suivants.

**C. On ne peut pas économiser plus que la part que l'on touche.** Si les textes lus font 10 % de la facture, un outil qui les réduit de 60 % rapporte au mieux 6 %, même s'il annonce « 60 % de tokens en moins ».

## 4. Ce que d'autres ont essayé

| Idée | Ce qui a été mesuré ailleurs | Pourquoi | Notre décision |
|---|---|---|---|
| **Montrer moins d'outils** | De 23 à 49 % de coût en moins en retirant des groupes d'outils inutiles, pour une réussite comparable [1] | Conséquence A (partie 3) | **Gardé** : c'est la base |
| **Chercher les outils à la demande** (« tool search ») | 9 à 18 % de tokens en moins dans VS Code [2]. Une autre étude trouve la liste réduite 10 % moins chère, mais un peu moins souvent juste [1] | Bon pour le catalogue, mais chaque recherche ajoute un appel | **Laissé à VS Code**, qui le fait seul |
| **Compresser les sorties** (RTK, Headroom…) | 2 908 essais : 38 % de sorties en moins, mais une facture **7 % plus chère** [3]. RTK : aucune économie fiable sur 1 740 essais [4] | Conséquence C, et le modèle relance ce qu'on lui a coupé | **Non.** Seulement les réponses MCP, en gardant tout à portée de recherche |
| **Effacer l'historique au fil de l'eau** | Jusqu'à **116 % plus cher** quand le cache coûte 10 fois moins que le plein tarif [5] | Toucher au début du texte fait perdre le cache | **Non** |
| **Un style télégraphique** (Caveman) | 65 % annoncés, 8,5 % de texte écrit en moins mesurés [6]. Et le style ajoute 1 000 à 1 500 tokens de consignes [7] | Le code et les commandes, qui font l'essentiel du texte, ne sont pas raccourcis | **Non** |
| **Un gros fichier de consignes** (AGENTS.md) | Plus de 20 % de coût en plus, sans mieux réussir [8]. Jusqu'à 58 % en plus chez ServiceNow [13] | Il est renvoyé à chaque appel | **Court**, et seulement ce que le code ne dit pas |
| **Des sous-agents** | 1,4 à 3,3 fois plus de tokens sur 354 tâches, pour −12 à +2 points de réussite [9] | Chaque sous-agent repaie un départ complet | **Retirés** |
| **Un index du code** (CodeGraph, Serena) | 35 % annoncés par l'auteur. Un tiers, sur un autre projet : moins d'étapes, mais pas moins cher [10] | L'index évite des recherches, mais ajoute ses propres outils | **Pas maintenant** : à essayer sur un très gros dépôt |
| **Appeler les serveurs MCP depuis le terminal** | Résultats partagés : jusqu'à 6 fois moins cher ici [11], réussite plus basse là (83 % contre 92 %) [12] | Rien au catalogue, mais le modèle doit savoir écrire la commande | **Repris**, avec une commande qui comprend ce qu'un modèle écrit |

**La leçon commune** : beaucoup d'outils annoncent des *tokens* en moins, pas une *facture* en moins. Dans la plus grande de ces études, les deux sont presque sans rapport (corrélation de 0,15) [3].

La liste des dépôts étudiés, avec leur licence : [dépôts comparés](etude/DEPOTS.md).

## 5. Nos erreurs

**Un faux modèle.** Les premières études remplaçaient l'IA par un programme aux gestes fixes. Il mesurait bien le prix d'une conversation, mais ne pouvait pas montrer ce qu'un vrai modèle fait de travers. Tous ces essais ont été retirés.

**Des consignes qui coûtaient.** Avec la version 11, Haiku ne gagnait que 3 % sur du code : il faisait plus d'allers-retours qu'avec Copilot seul. La version 12 lui demande de les grouper.

**Un agent qui vérifiait trop.** Dans VS Code, l'agent Données comptait, recomptait autrement, puis créait un fichier pour vérifier. La version 11 lui demande un seul script, puis la réponse.

**Une commande trop stricte.** Un vrai modèle écrit `--query mot`, invente un filtre, ou cherche dans la mauvaise réponse. La commande comprend maintenant tout cela.

**Un contrôle trop strict.** En préparant la nouvelle étude, notre programme a compté fausse une bonne réponse : des tests qui lisaient directement le tableau de la spécification. Il vérifie maintenant que les tests échouent quand la fonction se trompe.

## 6. Limites

- **Haiku et Sonnet n'ont pas été essayés dans VS Code**, et Opus pas du tout.
- **Un contrôle amélioré depuis** : les réponses de cette page ont été jugées par l'ancien programme de contrôle, un peu moins strict. Leur texte n'a pas été gardé, donc on ne peut pas les juger à nouveau. La nouvelle étude garde tout.
- **Deux versions** : VS Code avec la 11, Haiku et Sonnet avec la 12.
- **Des demandes courtes** : le gain est [plus petit sur de longues tâches](etude/RESULTATS-HAIKU.md). Elles sont écrites par l'auteur de l'outil. Les vôtres sont différentes.
- **Des essais à la chaîne** : une partie du début est souvent déjà en mémoire chez le fournisseur.

## 7. L'essayer sur votre travail

Rien ne remplace un essai sur vos vraies tâches.

| Étape | Quoi faire | Mesure |
|---|---|---|
| Avant | Regarder où partent vos crédits | `python kit/diagnostic.py --jours 30` |
| Semaine 1 | Travailler **sans** la boîte à outils, noter 10 tâches | `python kit/sessions.py --jours 7` |
| Semaine 2 | L'installer, faire 10 tâches **comparables**, avec le même modèle | même commande |
| Fin | Comparer | crédits par tâche, tâches réussies du premier coup |

- **On garde si** : au moins 20 % de crédits en moins, **et** pas plus de tâches à reprendre.
- **On arrête si** : les réponses sont moins bonnes, même si c'est moins cher.
- **Attention** : Copilot peut remplacer le modèle sans prévenir. Son nom s'affiche sous la réponse.

## Sources

1. [Specialize by Subtraction](https://arxiv.org/abs/2612.08852), 2026.
2. [Improving token efficiency in GitHub Copilot](https://code.visualstudio.com/blogs/2026/06/17/improving-token-efficiency-in-github-copilot), VS Code, juin 2026.
3. [Token Reduction Is Not Cost Reduction](https://arxiv.org/abs/2607.12161), 2026.
4. [RTK reports huge token savings, but our cost benchmarks disagree](https://quesma.com/blog/does-rtk-make-ai-coding-cheaper/), Quesma. JetBrains arrive [au même résultat](https://blog.jetbrains.com/ai/2026/07/rtk-claude-code-token-savings/).
5. [Context Has a Price](https://arxiv.org/abs/2611.22238), 2026.
6. [Test de Caveman](https://blog.jetbrains.com/ai/2026/07/speak-to-ai-agents-like-cavemen-tosave-tokens/), JetBrains, juillet 2026.
7. [Résumé des tests de Caveman et RTK](https://magica.com/news/jetbrains-tests-caveman-and-rtk-token-claims), Magica.
8. [Étude des fichiers de contexte](https://arxiv.org/abs/2602.11988), 2026.
9. [Li et al.](https://arxiv.org/abs/2610.10263), 2026.
10. [I tested CodeGraph on Hono](https://dev.to/harrisonsec/i-tested-codegraph-on-hono-the-tool-call-savings-reproduce-the-cost-savings-dont-389p), test indépendant.
11. [MCP vs. CLI Skills for agents](https://arize.com/blog/mcp-vs-cli-skills-for-agents-what-our-eval-found-and-which-you-should-use/), Arize, 500 essais. Écart mesuré sur les demandes les plus difficiles.
12. [Essais de Smithery](https://nordicapis.com/mcp-vs-cli-which-is-better-for-agentic-ai/), 756 essais, résumés par Nordic APIs.
13. [Benchmarking coding agents](https://www.servicenow.com/community/developer-blog/benchmarking-coding-agents-on-the-now-platform-codebase/ba-p/3617861), ServiceNow. Avec Opus 5.5.
