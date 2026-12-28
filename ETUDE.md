# L'étude : pourquoi la boîte à outils coûte moins cher

*Décembre 2026. Les parties 1 à 3 se lisent en cinq minutes, sans rien savoir de technique. Ensuite, chaque partie va plus loin.*

| Partie | Pour qui |
|---|---|
| [1. Le résultat](#1-le-résultat) · [2. Pourquoi ça coûte](#2-pourquoi-copilot-coûte) · [3. Ce qui est prouvé](#3-ce-qui-est-prouvé-et-ce-qui-ne-lest-pas) | tout le monde |
| [4. La pièce qui compte](#4-la-pièce-qui-compte) · [5. La qualité](#5-la-qualité) · [6. Quand le gain baisse](#6-quand-le-gain-baisse) | qui veut l'utiliser |
| [7. L'équation](#7-léquation) · [8. La méthode](#8-la-méthode) · [9. Les travaux des autres](#9-ce-que-dautres-ont-essayé) · [10. Nos erreurs](#10-nos-erreurs) · [11. Limites](#11-limites) | qui veut vérifier |

## 1. Le résultat

### Dans le vrai VS Code, avec un vrai compte

Pendant une nuit, un programme a posé les mêmes demandes à Copilot dans VS Code : une fois dans un projet normal, une fois dans un projet avec la boîte à outils. Il relève ensuite les crédits facturés et contrôle la réponse.

<picture>
<source media="(prefers-color-scheme: dark)" srcset="mesures/images/etude-vscode-sombre.svg">
<img alt="Réponses justes et crédits par demande dans VS Code, sans et avec la boîte à outils" src="mesures/images/etude-vscode-clair.svg" width="100%">
</picture>

**−47 % de crédits en moyenne, et 194 réponses justes contre 187, sur 198 cas.** Sur du code seul, compter plutôt **−24 %** : les serveurs et la relecture de documents tirent la moyenne vers le haut.

<sub>**Crédit** : l'unité de facturation de Copilot, 0,01 $. **Serveur MCP** : un programme qui relie Copilot à vos tickets, votre wiki, vos pipelines. **CI** : la machine qui lance les tests à chaque changement.</sub>

<!-- vscode -->
| Demandes | Cas | Crédits par demande | Écart (intervalle à 95 %) | Réponses justes | Cas moins chers |
|---|---|---|---|---|---|
| Code et fichiers | 138 | 0,33 → **0,25** | -24 % (16 à 33) | 136 → 136 | 111 sur 138 |
| Relire un document | 10 | 0,84 → **0,07** | -92 % (90 à 93) | 10 → 10 | 10 sur 10 |
| Serveur MCP | 50 | 0,66 → **0,22** | -66 % (49 à 80) | 41 → 48 | 50 sur 50 |
| **Tout** | 198 | 0,44 → **0,23** | -47 % (31 à 60) | 187 → 194 | 171 sur 198 |
<!-- fin -->

- **« Intervalle à 95 % »** : si l'on refaisait toute la série avec d'autres demandes du même genre, l'économie **moyenne** tomberait presque toujours dans cette fourchette. Une demande isolée peut s'en écarter beaucoup, et même coûter plus cher. Pour les serveurs, il n'y a que cinq types de demandes : la vraie fourchette est sans doute un peu plus large.
- **« Sans la boîte à outils »** : tous les outils de VS Code et de ses extensions GitHub et Python (25 à 168 selon le modèle), plus le serveur utile à la demande. L'agent est neutre, avec une seule consigne : faire le travail demandé. **Avec** : 10 outils.
- **« Réponses justes »** : le contrôle est automatique et strict. Relues à la main, deux erreurs sans la boîte à outils et trois avec n'en sont pas : un accent ajouté (« énergie » pour « energie »), ou une ligne fautive désignée par son numéro plutôt que par son nom. Le compte réel serait donc de 189 contre 197. Les chiffres publiés gardent le contrôle strict. L'écart reste trop petit pour affirmer que la boîte à outils rend les réponses meilleures.
- **Le modèle est choisi par Copilot**, car le compte est gratuit : MAI Code 2 Flash ou GPT-6 Luna. Ce sont des modèles rapides. Copilot a presque toujours pris le même des deux côtés (189 cas sur 198).

<details>
<summary>Le détail, demande par demande</summary>

<!-- vscodedetail -->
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
<!-- fin -->

9 cas par ligne : assez pour voir une tendance, pas pour conclure sur une seule demande.

</details>

<details>
<summary>Ce résultat tient-il si on regarde autrement ?</summary>

<!-- vscoderobuste -->
| On garde | Cas | Écart (intervalle à 95 %) | Réponses justes |
|---|---|---|---|
| Tous les cas | 198 | -47 % (31 à 60) | 187 → 194 |
| Si le début n'était jamais déjà dans le cache | 198 | -45 % (34 à 56) | 187 → 194 |
| Sans la relecture de document | 188 | -42 % (28 à 55) | 177 → 184 |
| Code et fichiers, sans la relecture de document | 138 | -24 % (16 à 33) | 136 → 136 |
| Seulement quand Copilot a pris GPT-6 Luna des deux côtés | 55 | -32 % (15 à 49) | 50 → 55 |
| Seulement quand Copilot a pris MAI Code 2 Flash des deux côtés | 134 | -54 % (33 à 69) | 128 → 132 |
<!-- fin -->

</details>

### Avec Haiku et Sonnet

L'offre gratuite ne donne pas accès à ces modèles. Nous avons donc pris une offre payante, et lancé les mêmes demandes dans Copilot en ligne de commande, sur des cas neufs.

<!-- reel -->
| Modèle et demandes | Cas | Crédits par demande | Écart (intervalle à 95 %) | Réponses justes |
|---|---|---|---|---|
| **Haiku 5.5** : code et fichiers | 42 | 0,46 → **0,40** | -12 % (-1 à 25) | 42 → 42 |
| **Haiku 5.5** : Serveur MCP | 15 | 0,53 → **0,28** | -48 % (38 à 53) | 15 → 14 |
| **Haiku 5.5** : tout | 60 | 0,50 → **0,36** | -27 % (11 à 42) | 60 → 59 |
| **Sonnet 5.5** : code et fichiers | 28 | 5,38 → **4,44** | -18 % (6 à 27) | 28 → 28 |
| **Sonnet 5.5** : Serveur MCP | 10 | 5,90 → **3,70** | -37 % (23 à 52) | 9 → 8 |
| **Sonnet 5.5** : tout | 40 | 5,56 → **4,17** | -25 % (15 à 34) | 39 → 38 |
<!-- fin -->

- **Le gain est réel, mais plus petit que dans VS Code**, surtout sur du code avec Haiku : la fourchette touche zéro. Deux raisons. Copilot en ligne de commande charge moins d'outils que VS Code. Et nos essais se suivent de près : la liste d'outils est souvent déjà dans le cache, où elle ne coûte presque rien.
- **Première tentative ratée** : avec la version 11, Haiku ne gagnait que 3 % sur du code. Il faisait plus d'allers-retours qu'avec Copilot seul. La version 12 lui demande de les grouper. Ce tableau vient de cas que nous n'avions pas utilisés pour cette correction.
- **Les réponses « fausses »** sont toutes des réparations de CI, où le modèle a choisi une autre version que celle attendue. Un choix parfois défendable, compté faux des deux côtés.

Un réglage de plus, sans rien installer : un **effort de réflexion bas**. Il se choisit à côté du modèle.

<!-- reeleffort -->
| Haiku, sur les mêmes cas | Cas | Crédits par demande | Écart (intervalle à 95 %) | Réponses justes |
|---|---|---|---|---|
| Réflexion basse, sans la boîte à outils | 60 | 0,50 → **0,46** | -7 % (-2 à 14) | 60 → 58 |
| La boîte à outils | 60 | 0,50 → **0,36** | -27 % (11 à 42) | 60 → 59 |
| La boîte à outils et réflexion basse | 60 | 0,50 → **0,31** | -38 % (27 à 49) | 60 → 59 |
<!-- fin -->

### En laboratoire, face à un Copilot déjà bien réglé

<picture>
<source media="(prefers-color-scheme: dark)" srcset="mesures/images/etude-avant-apres-sombre.svg">
<img alt="La même demande, avec Copilot bien réglé puis avec la boîte à outils" src="mesures/images/etude-avant-apres-clair.svg" width="100%">
</picture>

Ici, 2 000 cas simulés et un adversaire plus sévère : seulement les outils de base et le seul serveur utile. Peu de gens ont ce réglage. **La même demande coûte encore 32 % de moins.** Pour le même budget, on en fait 1,5 fois plus.

<!-- resultat -->
| Demandes | Copilot bien réglé | Boîte à outils | Écart (intervalle à 95 %) | Demandes pour 1 $ | Cas moins chers |
|---|---|---|---|---|---|
| Code et fichiers | 0,43 | 0,32 | -25 % (23 à 27) | 235 → **313** | 1 500 sur 1 500 |
| Serveur MCP | 0,43 | 0,20 | -54 % (48 à 58) | 231 → **500** | 500 sur 500 |
| **Tout** | 0,43 | 0,29 | -32 % (27 à 38) | 234 → **345** | 2 000 sur 2 000 |
<!-- fin -->

Face à un Copilot où tout est branché (185 outils), l'écart est de 72 %.

## 2. Pourquoi Copilot coûte

Un modèle d'IA n'a pas de mémoire. Pour une seule demande, Copilot fait environ cinq allers-retours avec lui : lire un fichier, chercher, modifier, tester, répondre. **À chaque fois, il renvoie tout depuis le début.**

<picture>
<source media="(prefers-color-scheme: dark)" srcset="mesures/images/etude-mots-sombre.svg">
<img alt="Un aller-retour contient la liste d'outils, les consignes et la conversation" src="mesures/images/etude-mots-clair.svg" width="100%">
</picture>

La liste d'outils est la plus lourde, et elle repart même quand aucun de ces outils ne sert :

<picture>
<source media="(prefers-color-scheme: dark)" srcset="mesures/images/etude-appels-sombre.svg">
<img alt="La taille de ce qui est envoyé à chaque aller-retour" src="mesures/images/etude-appels-clair.svg" width="100%">
</picture>

<!-- argent -->
| Où va l'argent | Copilot, tout branché | Copilot bien réglé | Boîte à outils |
|---|---|---|---|
| Liste d'outils | 77 % | 44 % | 18 % |
| Consignes, surtout celles de Copilot | 10 % | 24 % | 36 % |
| Ce que Copilot a lu : code, tickets, journaux | 5 % | 12 % | 16 % |
| Ce que le modèle a écrit | 8 % | 20 % | 30 % |
<!-- fin -->

**La boîte à outils raccourcit cette liste.** Les serveurs (tickets, wiki…) n'y sont plus : le modèle les appelle par une commande, et un filtre ne garde que l'utile de leurs réponses.

## 3. Ce qui est prouvé, et ce qui ne l'est pas

<picture>
<source media="(prefers-color-scheme: dark)" srcset="mesures/images/etude-preuves-sombre.svg">
<img alt="Quatre niveaux de preuve, avec ce que chacun prouve et ne prouve pas" src="mesures/images/etude-preuves-clair.svg" width="100%">
</picture>

Un **faux modèle** est un programme qui joue le rôle de l'IA, à l'intérieur du vrai Copilot. Il fait toujours les mêmes gestes : on mesure donc le prix sans le hasard, et sans dépenser de crédits. En échange, il ne dit rien sur l'intelligence d'un vrai modèle. C'est pour cela qu'il y a deux autres niveaux, avec de vrais modèles.

---

## 4. La pièce qui compte

Les mêmes 2 000 cas, en ajoutant une pièce à la fois.

<picture>
<source media="(prefers-color-scheme: dark)" srcset="mesures/images/etude-cascade-sombre.svg">
<img alt="Le prix d'une demande en ajoutant une pièce à la fois" src="mesures/images/etude-cascade-clair.svg" width="100%">
</picture>

- **La liste d'outils courte aide partout.** C'est la pièce principale.
- **Le filtre aide les serveurs.** Il divise presque par deux ce qu'il reste à payer.
- **Les règles et le contrôle final coûtent un peu.** Sur du code, la boîte à outils complète est 7 % plus chère que la seule liste courte. C'est le prix de ses consignes et de la relance des tests à la fin.

Que se passe-t-il si on retire ces deux pièces ?

<!-- retirer -->
| On retire | Effet sur le prix | Réponses justes |
|---|---|---|
| Les règles générales | -2,3 % | 2 000 sur 2 000 → 2 000 sur 2 000 |
| Le contrôle final | -1,2 % | 2 000 sur 2 000 → 1 894 sur 2 000 |
<!-- fin -->

- **Le contrôle final est gardé.** Il coûte 1,2 % et rattrape 106 réponses fausses sur 2 000.
- **Les règles sont gardées, mais cet essai ne prouve pas leur utilité.** Un faux modèle ne lit pas les consignes : on voit seulement qu'elles coûtent 2,3 %. Elles viennent de défauts vus avec de vrais modèles, comme un journal des changements oublié.

<details>
<summary>Les vingt types de demandes, un par un</summary>

<picture>
<source media="(prefers-color-scheme: dark)" srcset="mesures/images/etude-tests-sombre.svg">
<img alt="Crédits par demande pour les vingt types de demandes" src="mesures/images/etude-tests-clair.svg" width="100%">
</picture>

</details>

<details>
<summary>Tous les réglages, en crédits par demande</summary>

<!-- reglages -->
| Réglage | Code et fichiers | Serveur MCP | Réponses justes |
|---|---|---|---|
| Copilot, tout branché | 1,094 | 0,926 | 1 886 sur 2 000 |
| Copilot bien réglé | 0,426 | 0,432 | 1 886 sur 2 000 |
| + liste d'outils courte | 0,298 | 0,316 | 1 886 sur 2 000 |
| + filtre MCP | comme la ligne du dessus | 0,190 | 495 sur 500 |
| Boîte à outils | 0,319 | 0,200 | 2 000 sur 2 000 |
| Boîte à outils sans les règles | 0,312 | 0,194 | 2 000 sur 2 000 |
| Boîte à outils sans le contrôle final | 0,315 | 0,200 | 1 894 sur 2 000 |
<!-- fin -->

Les réponses fausses viennent d'erreurs glissées exprès, à un rythme que nous avons choisi (3 fois sur 10). Elles testent le contrôle final. Elles ne disent rien de la réussite d'un vrai modèle.

</details>

## 5. La qualité

Une économie avec une réponse fausse n'en est pas une. Dans VS Code, aucune perte visible (partie 1) : 194 réponses justes sur 198 avec la boîte à outils, 187 sans.

Mais ces modèles réussissent presque tout. Pour voir une baisse, il faut un modèle plus fragile. Nous avons donc aussi fait tourner un **vrai petit modèle**, Qwen3.5-4B, gratuit et ouvert, dans le même Copilot. Vingt types de demandes, des cas jamais vus pendant la mise au point, et la boîte à outils figée avant l'essai. C'était la version 10 ; la 11 a les mêmes pièces, avec des règles un peu plus longues.

<picture>
<source media="(prefers-color-scheme: dark)" srcset="mesures/images/etude-vrai-sombre.svg">
<img alt="Réponses justes et prix avec un vrai petit modèle" src="mesures/images/etude-vrai-clair.svg" width="100%">
</picture>

<!-- vrai -->
| Demandes | Cas | Réponses justes | Crédits par demande | Écart | Crédits par réponse juste |
|---|---|---|---|---|---|
| Code et fichiers | 128 | 79 → 91 | 0,50 → 0,36 | -28 % | 0,81 → **0,50** |
| Serveur MCP | 58 | 40 → 46 | 0,48 → 0,20 | -59 % | 0,69 → **0,25** |
| **Tout** | 186 | 119 → 137 | 0,49 → 0,31 | -37 % | 0,77 → **0,42** |
<!-- fin -->

**Le prix baisse : −37 %.** C'est vrai pour chacun des vingt types de demandes.

**La qualité ne baisse pas : 137 réponses justes contre 119, sur 186 cas.** L'écart est de +10 points, et la vraie valeur se trouve sans doute entre +1 et +18.

**Ne pas en conclure que la boîte à outils rend tous les modèles meilleurs.** Un petit modèle se perd facilement dans une longue liste d'outils. Un modèle plus fort s'y perd moins : il a donc moins à y gagner. Ce que l'on retient, c'est l'absence de perte.

**Un point faible : l'infrastructure Azure, aucune réponse juste sur treize, contre trois sans la boîte à outils.** Avec trois serveurs branchés, ce petit modèle est allé chercher dans les tickets et le wiki au lieu d'ouvrir les fichiers du projet. À retenir : ne brancher que les serveurs utiles au projet.

**Non comptés** : 30 cas où la limite de 30 minutes a coupé l'un des deux essais (26 fois sans la boîte à outils, 4 fois avec). Un essai s'arrête aussi après vingt allers-retours : on juge alors le travail tel qu'il est.

### Un second modèle, pour vérifier

Même essai avec gpt-oss-20b, un modèle ouvert plus gros. Sur ces machines gratuites, il est très lent : près de la moitié des cas ont été coupés.

<!-- vraideux -->
| Modèle | Cas | Cas coupés, non comptés | Réponses justes | Écart en points | Écart de prix | Crédits par réponse juste |
|---|---|---|---|---|---|---|
| Qwen3.5-4B | 186 | 30 | 119 → 137 | +10 (+1 à +18) | -37 % (27 à 48) | 0,77 → **0,42** |
| gpt-oss-20b | 63 | 54 | 38 → 43 | +8 (−3 à +20) | -16 % (0 à 27) | 0,52 → **0,39** |
<!-- fin -->

**Même sens, mais pas une preuve à lui seul.** L'économie est plus petite, et la fourchette touche zéro. Ce modèle abandonne parfois après trois appels sans la boîte à outils : c'est moins cher, mais faux. Rapporté aux réponses justes, l'écart est plus net.

<details>
<summary>Le détail, demande par demande</summary>

<!-- vraidetail -->
| Demande | Cas | Réponses justes | Crédits par demande | Écart |
|---|---|---|---|---|
| Règle métier en C# | 6 | 3 → 4 | 0,61 → 0,46 | -24 % |
| Corriger un outil Python | 5 | 1 → 2 | 0,63 → 0,42 | -32 % |
| Modifier une page web | 10 | 7 → 10 | 0,47 → 0,34 | -28 % |
| Corriger du C embarqué | 7 | 4 → 5 | 0,54 → 0,35 | -35 % |
| Changer un déploiement | 2 | 0 → 2 | 0,62 → 0,32 | -49 % |
| Changer l'infrastructure Azure | 13 | 3 → 0 | 0,61 → 0,54 | -12 % |
| Changer un paramètre sur plusieurs sites | 5 | 2 → 5 | 0,59 → 0,34 | -42 % |
| Écrire des tests depuis une spécification | 6 | 5 → 6 | 0,48 → 0,41 | -16 % |
| Mettre à jour un document | 15 | 12 → 15 | 0,39 → 0,26 | -34 % |
| Comparer deux configurations | 9 | 8 → 7 | 0,47 → 0,36 | -22 % |
| Compter dans un gros journal | 15 | 15 → 12 | 0,29 → 0,24 | -16 % |
| Traçabilité des exigences | 5 | 5 → 5 | 0,48 → 0,32 | -34 % |
| Relire un document | 11 | 0 → 0 | 0,62 → 0,46 | -26 % |
| Relire un changement | 15 | 10 → 14 | 0,45 → 0,22 | -51 % |
| Question d'architecture | 4 | 4 → 4 | 0,72 → 0,65 | -10 % |
| Trouver un ticket par un mot | 10 | 8 → 8 | 0,44 → 0,16 | -62 % |
| Compter des tickets | 15 | 11 → 12 | 0,57 → 0,14 | -76 % |
| Lire une valeur dans un wiki | 14 | 9 → 11 | 0,39 → 0,25 | -35 % |
| Trouver pourquoi la CI a échoué | 15 | 12 → 15 | 0,43 → 0,16 | -64 % |
| Réparer la CI | 4 | 0 → 0 | 0,74 → 0,45 | -39 % |
<!-- fin -->

Trop peu de cas par ligne pour conclure sur une seule demande.

</details>

## 6. Quand le gain baisse

### Dans une longue conversation, avec Haiku

Haiku a deux tarifs. **Au-delà de 100 000 tokens, tout coûte cinq fois plus cher.** Copilot en ligne de commande accepte jusqu'à 872 000 tokens avec Haiku, et ne prévient pas. Voici de vraies conversations de 28 demandes, avec un vrai compte :

<picture>
<source media="(prefers-color-scheme: dark)" srcset="mesures/images/etude-conversations-sombre.svg">
<img alt="Crédits dépensés dans une conversation de 28 demandes avec Haiku" src="mesures/images/etude-conversations-clair.svg" width="100%">
</picture>

<!-- reellongues -->
| Haiku, une seule conversation | Conversations | Crédits après 7 demandes | après 14 | après 28 | Réponses justes | dont questions de mémoire |
|---|---|---|---|---|---|---|
| Copilot, tel quel | 6 | 3,2 | 8,7 | **40,6** | 165 sur 168 | 23 sur 24 |
| Copilot, fenêtre au tarif normal | 5 | 3,4 | 6,0 | **10,1** | 135 sur 140 | 19 sur 20 |
| Boîte à outils | 5 | 2,3 | 4,1 | **7,6** | 131 sur 140 | 16 sur 20 |
| Boîte à outils, résumé plus tôt | 5 | 2,0 | 3,3 | **5,9** | 136 sur 140 | 17 sur 20 |
<!-- fin -->

- **Comment lire ce tableau** : la première ligne vient d'autres conversations que les trois suivantes, tirées au sort de la même façon. L'écart est si grand que cela ne change pas la conclusion.
- **Le réglage qui compte s'appelle `contextTier: default`.** Copilot résume alors la conversation avant la limite. L'installateur le pose, mais n'importe qui peut le faire : à lui seul, il divise le prix par quatre. La boîte à outils enlève encore un quart, et un résumé plus tôt un cinquième de plus.
- **Résumer fait parfois oublier.** Sur les questions de mémoire (« rappelle-moi ta réponse à… »), il y a un peu plus d'erreurs une fois la conversation résumée. Trop peu de questions pour donner un chiffre sûr. Pour un sujet nouveau, un nouveau chat reste le meilleur choix.
- **Dans VS Code**, la taille se choisit dans la liste des modèles. Prendre 100K. Nous n'avons pas mesuré ces longues conversations dans VS Code même. La première ligne du tableau ne vaut donc que pour la ligne de commande.
- **Avec Sonnet**, pas de saut de prix. Une conversation de 28 demandes : 83 crédits sans la boîte à outils, 60 avec, soit −28 %. Une seule conversation de chaque côté : c'est une indication.

### Dans une longue conversation, en simulation

<picture>
<source media="(prefers-color-scheme: dark)" srcset="mesures/images/etude-longueur-sombre.svg">
<img alt="Économie selon le nombre de demandes dans la même conversation" src="mesures/images/etude-longueur-clair.svg" width="100%">
</picture>

Soixante conversations, avec dix demandes différentes à la suite. Les trois serveurs y restent branchés, parce que certaines demandes en ont besoin : le gain de départ est donc plus grand que dans la partie 1.

**Après une demande : −52 %. Après dix : −27 %.** La boîte à outils raccourcit le début de chaque envoi. L'historique, lui, est le même des deux côtés, et il finit par peser plus lourd que la liste d'outils.

**En pratique** : nouvelle conversation quand le sujet change, ou vers 50 000 tokens. Une alerte le rappelle une fois.

### Si nos hypothèses étaient fausses

<!-- solidite -->
| Hypothèse changée | Écart (intervalle à 95 %) | Cas moins chers |
|---|---|---|
| Mesure de base : modèle rapide | -32 % (27 à 38) | 2 000 sur 2 000 |
| Prix de Sonnet | -31 % (26 à 38) | 2 000 sur 2 000 |
| Prix d'Opus | -31 % (26 à 38) | 2 000 sur 2 000 |
| Demandes trois fois plus longues | -24 % (19 à 31) | 1 899 sur 2 000 |
| Demandes dix fois plus longues | -15 % (10 à 22) | 1 860 sur 2 000 |
| Début déjà dans le cache | -18 % (14 à 24) | 1 897 sur 2 000 |
| Cache jamais utilisé | -38 % (33 à 44) | 1 976 sur 2 000 |
<!-- fin -->

### Quand la facture vient d'ailleurs

La boîte à outils n'agit que sur vos conversations dans VS Code. Pour un développeur, les relectures automatiques de pull requests peuvent coûter bien plus :

<picture>
<source media="(prefers-color-scheme: dark)" srcset="mesures/images/etude-leviers-sombre.svg">
<img alt="La consommation mensuelle d'un développeur, en changeant une chose à la fois" src="mesures/images/etude-leviers-clair.svg" width="100%">
</picture>

Comment régler tout cela : [réduire la facture](kit/FACTURE.md).

---

## 7. L'équation

Pour une conversation de *n* allers-retours, on additionne à chaque fois :

> **prix = déjà envoyé × tarif du cache + nouveau × plein tarif + écrit × tarif de sortie**

Trois conséquences, vraies sans aucun essai :

**A. Retirer un outil inutile fait toujours gagner.** Un texte de *F* tokens présent dès le début coûte *F × (plein tarif + (n − 1) × tarif du cache)*. C'est positif quel que soit *n*.

**B. Une réponse coûte plus que sa taille.** Reçue tôt, elle est relue à tous les allers-retours suivants.

**C. On ne peut pas économiser plus que la part que l'on touche.** Si les textes lus font 12 % de la facture, un outil qui les réduit de 60 % rapporte au mieux 7 %, même s'il annonce « 60 % de tokens en moins ».

### Est-elle juste ?

Nous l'avons appliquée aux tokens que Copilot a relevés dans 25 vraies conversations, puis comparée aux crédits facturés.

<picture>
<source media="(prefers-color-scheme: dark)" srcset="mesures/images/etude-factures-sombre.svg">
<img alt="Crédits calculés et crédits facturés pour 25 vraies conversations" src="mesures/images/etude-factures-clair.svg" width="100%">
</picture>

- **Au total, c'est juste** : 11,41 crédits calculés, 11,38 facturés. Une partie des erreurs se compense.
- **Conversation par conversation, moins** : 22 % d'erreur en moyenne, même si une sur deux est juste à 7 % près. L'équation suppose un cache vide au départ, alors qu'il est parfois déjà rempli.
- Elle valide donc le **tarif et le rôle du cache**, pas une prédiction de ce que fera Copilot.

## 8. La méthode

<picture>
<source media="(prefers-color-scheme: dark)" srcset="mesures/images/etude-methode-sombre.svg">
<img alt="Un cas passe dans chaque réglage, dans le vrai Copilot, puis la réponse et le prix sont contrôlés" src="mesures/images/etude-methode-clair.svg" width="100%">
</picture>

- **Vingt types de demandes** : C#, Python, web, C embarqué, Azure, CI, documents, journaux, tickets, wiki… Le but et le critère de chacun sont dans [les fiches](simulation/FICHES.md).
- **Cent cas par type**, tirés au sort : fichiers, valeurs, bonne réponse et erreurs changent.
- **Les mêmes cas pour chaque réglage** : on compare cas par cas.
- **Des cas neufs** : 1 à 500 ont servi à la mise au point et aux versions précédentes, 601 à 700 à ces résultats. Ils étaient neufs pour la version 10. La version 11 a été passée sur les mêmes cas, après avoir été réglée sur d'autres.
- **Des intervalles prudents.** Cent variantes d'une même demande se ressemblent. On tire donc au sort des *types* de demandes, pas des cas : la fourchette est plus large, et plus honnête.
- **Dans VS Code**, un programme ouvre le projet, pose la demande, attend la fin, lit les crédits facturés dans le journal de Copilot et contrôle la réponse. Chaque cas passe des deux côtés à une minute d'intervalle, dans un ordre qui alterne. La mise au point s'est faite sur d'autres cas, non publiés (graines 101 à 105 et 701), et les règles et les agents étaient figés avant ceux-ci (graines 721 et suivantes : le numéro qui fixe le tirage au sort d'un cas). Ensuite, seul le programme de relecture a changé, pour éviter de fausses alertes ; sur cent documents d'essai, il trouve exactement les mêmes défauts. Un essai en panne est refait (0 sans, 1 avec la boîte à outils). Un essai bloqué plus de quinze minutes est retiré des deux côtés (2 sans, 0 avec) : une recherche de VS Code ne répondait plus, ce qui ne dit rien de la boîte à outils. Il a choisi l'agent Données pour les demandes sur un journal, un tableau ou une liste, comme le demande la notice, et Eco pour le reste.
- **Avec le petit modèle**, un essai coupé par la limite de temps (30 minutes) est retiré des deux côtés. Sinon, on mesurerait la lenteur de la machine. Ces essais tournent sous Linux, les autres sous Windows. Les demandes lentes ont moins de cas.

### Refaire l'étude

```
npm install -g @github/copilot
python simulation/etude.py --bras normal peu court filtre terminal sansconsigne sanscontrole --debut 601 --sortie etude.json
python simulation/etude.py --bras peu court terminal --suite 10 --debut 601 --fois 60 --sortie etude-suite.json
python simulation/analyse.py
```

Dans votre VS Code, avec votre compte (de vrais crédits sont dépensés) : [`essais/nuit.py`](essais/nuit.py).

Avec un vrai modèle servi sur votre PC : ajouter `--vrai http://127.0.0.1:8080/v1`. Avec votre compte Copilot : [plan de test](PLAN-DE-TEST.md#niveau-4--essais-réels). Toutes les données : [`simulation`](simulation).

## 9. Ce que d'autres ont essayé

| Idée | Ce qui a été mesuré ailleurs | Pourquoi | Notre décision |
|---|---|---|---|
| **Montrer moins d'outils** | De 23 à 49 % de coût en moins en retirant des groupes d'outils inutiles, pour une réussite comparable [1] | Conséquence A (partie 7) | **Gardé** : c'est la base |
| **Chercher les outils à la demande** (« tool search ») | 9 à 18 % de tokens en moins dans VS Code [2]. Une autre étude trouve la liste réduite 10 % moins chère, mais un peu moins souvent juste [1] | Bon pour le catalogue, mais chaque recherche ajoute un appel | **Laissé à VS Code**, qui le fait seul |
| **Compresser les sorties** (RTK, Headroom…) | 2 908 essais : 38 % de sorties en moins, mais une facture **7 % plus chère** [3]. RTK : aucune économie fiable sur 1 740 essais [4] | Conséquence C, et le modèle relance ce qu'on lui a coupé | **Non.** Seulement les réponses MCP, en gardant tout à portée de recherche |
| **Effacer l'historique au fil de l'eau** | Jusqu'à **116 % plus cher** quand le cache coûte 10 fois moins que le plein tarif [5] | Toucher au début du texte fait perdre le cache | **Non** |
| **Un style télégraphique** (Caveman) | 65 % annoncés, 8,5 % de texte écrit en moins mesurés [6]. Et le style ajoute 1 000 à 1 500 tokens de consignes [7] | Le code et les commandes, qui font l'essentiel du texte, ne sont pas raccourcis | **Non** |
| **Un gros fichier de consignes** (AGENTS.md) | Plus de 20 % de coût en plus, sans mieux réussir [8]. Jusqu'à 58 % en plus chez ServiceNow [13] | Il est renvoyé à chaque appel | **Court**, et seulement ce que le code ne dit pas |
| **Des sous-agents** | 1,4 à 3,3 fois plus de tokens sur 354 tâches, pour −12 à +2 points de réussite [9] | Chaque sous-agent repaie un départ complet | **Retirés** (partie 10) |
| **Un index du code** (CodeGraph, Serena) | 35 % annoncés par l'auteur. Un tiers, sur un autre projet : moins d'étapes, mais pas moins cher [10] | L'index évite des recherches, mais ajoute ses propres outils | **Pas maintenant** : à essayer sur un très gros dépôt |
| **Appeler les serveurs MCP depuis le terminal** | Résultats partagés : jusqu'à 6 fois moins cher ici [11], réussite plus basse là (83 % contre 92 %) [12] | Rien au catalogue, mais le modèle doit savoir écrire la commande | **Repris**, avec une commande qui comprend ce qu'un modèle écrit |

**La leçon commune** : beaucoup d'outils annoncent des *tokens* en moins, pas une *facture* en moins. Dans la plus grande de ces études, les deux sont presque sans rapport (corrélation de 0,15) [3].

### Ces idées, passées dans l'équation

Chaque idée, appliquée **par le calcul** à nos 2 000 conversations, dans le cas qui lui est le plus favorable :

<!-- idees -->
| Idée | Ce que l'on suppose | Sur Copilot bien réglé | Sur la boîte à outils |
|---|---|---|---|
| Compresser ce que le terminal et les fichiers renvoient (RTK, squeez, Headroom) | 60 % de texte lu en moins, sans aucune perte | -5,3 % | -7,2 % |
| … si le modèle relance une commande une fois sur deux | même chose, plus un demi-appel | -1,9 % | -3,7 % |
| … s'il la relance à chaque fois | même chose, plus un appel | +1,5 % | -0,2 % |
| Faire parler le modèle en style télégraphique (Caveman), mesure de JetBrains | 8,5 % de texte écrit en moins | -1,9 % | -2,9 % |
| … en comptant ses propres consignes | même chose, plus 1 250 tokens au départ | +2,9 % | +4,2 % |
| Fichier de consignes deux fois plus long | 1 200 tokens de plus au départ | +4,6 % | +6,8 % |
| Brancher un serveur MCP de plus, brut | 9 700 tokens de catalogue en plus | +37,4 % | +55,2 % |
| Un appel de moins par demande | gestes groupés dans une commande | -7,1 % | -7,5 % |
<!-- fin -->

Une compression parfaite rapporte donc peu, et un aller-retour de plus suffit à l'annuler. **Un seul serveur MCP de trop coûte plus que tout ce que ces outils peuvent rendre.**

La liste des dépôts étudiés, avec leur licence : [dépôts comparés](historique/DEPOTS.md).

## 10. Nos erreurs

**Le sous-agent.** Jusqu'à la version 8, un second agent lisait les longues réponses des serveurs et n'en rendait que trois lignes. L'idée semblait bonne. Elle coûtait plus cher qu'elle ne rapportait :

<!-- sousagent -->
| Le seul changement | Effet sur le prix | Cas moins chers |
|---|---|---|
| Ajouter un sous-agent, sans filtre | +27 % (24 à 31) | 7 sur 500 |
| Ajouter un sous-agent au filtre | +46 % (41 à 52) | 4 sur 500 |
| Retirer l'outil « sous-agent », demandes de code | -11 % (10 à 12) | 1 500 sur 1 500 |
<!-- fin -->

Il repaie un départ, et l'outil qui sert à l'appeler alourdit **chaque** demande. Depuis que le filtre raccourcit les réponses, il ne restait presque rien à économiser :

<picture>
<source media="(prefers-color-scheme: dark)" srcset="mesures/images/etude-sous-agent-sombre.svg">
<img alt="Prix d'une réponse de serveur, avec ou sans sous-agent" src="mesures/images/etude-sous-agent-clair.svg" width="100%">
</picture>

**Une commande trop stricte.** Le faux modèle écrivait toujours la bonne commande. Un vrai modèle écrit `--query mot`, invente un filtre, ou cherche dans la mauvaise réponse. La première version au terminal lisait donc mal le wiki. La commande comprend maintenant tout cela.

**Un gain de qualité annoncé trop vite.** La version 9 de cette étude disait « 75 réponses justes contre 64 ». Un relecteur extérieur a montré que l'écart venait surtout de conversations coupées par une limite de temps. Sans elles : 67 contre 63, donc rien de démontré. D'où le nouvel essai de la partie 5.

**Des réponses perdues en silence.** Un autre relecteur a cherché à casser l'outil. Certaines réponses de serveur, rares, s'affichaient vides ou coupées sans le dire. C'est corrigé en version 10, avec un test pour chaque cas.

**Un agent qui vérifiait trop.** Dans le vrai VS Code, l'agent Données de la version 10 coûtait plus cher que Copilot seul pendant la mise au point : il comptait, puis recomptait par une autre méthode, puis créait un fichier pour vérifier. Aucun faux modèle ne pouvait le montrer. La version 11 lui demande un seul script, puis la réponse. De même, relire un document prenait douze allers-retours : un petit programme sans IA trouve maintenant les mots en double et les liens cassés.

## 11. Limites

- **Haiku et Sonnet ont été essayés en ligne de commande, pas dans VS Code.** Même moteur, mais moins d'outils au départ. Opus n'a pas été essayé.
- **Trois versions dans cette étude.** Le petit modèle gratuit a tourné avec la version 10, VS Code et la simulation avec la 11, Haiku et Sonnet avec la 12. D'une version à l'autre, les pièces sont les mêmes et les règles changent de quelques lignes.
- **Des demandes courtes**, d'environ cinq allers-retours. Plus elles sont longues, plus le gain baisse (partie 6).
- **Vingt types de demandes, écrits par l'auteur de l'outil.** Les vôtres sont différentes.
- **Des essais à la chaîne.** D'un essai à l'autre, une partie du début est déjà dans le cache. Quelqu'un qui pose une question toutes les heures part plus souvent de zéro : son prix est plus élevé des deux côtés, et l'économie est à peu près la même (partie 1, « Ce résultat tient-il »).
- **Un seul ordinateur, un seul compte, une seule nuit.** Les projets d'essai sont petits à côté d'un vrai dépôt.
- **La relecture de documents est très favorisée.** Un script y remplace le modèle, et nous l'avons écrit en connaissant ce type de demande. Le tableau de la partie 1 donne aussi le résultat sans elle.

**Rien ne remplace un essai sur vos vraies tâches** : [plan de test, niveau 5](PLAN-DE-TEST.md#niveau-5--essai-au-travail).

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
