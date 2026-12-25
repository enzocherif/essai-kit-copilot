# Pourquoi la boîte à outils coûte moins cher : l'étude

*Décembre 2026. Tout est refaisable avec les scripts de ce dépôt, sans dépenser de crédits.*

## En bref

**Question.** Peut-on payer moins de crédits Copilot pour le même travail, et sait-on dire **pourquoi** ?

**Méthode.** 2 000 cas tirés au sort, dont on connaît la bonne réponse. Chaque cas est rejoué avec 6 à 8 réglages, dans le vrai moteur de Copilot. Un seul élément change entre deux réglages.

**Résultats.**

1. **Le coût suit une équation simple.** Sur 25 vraies conversations, elle calcule 11,41 crédits au total, pour 11,38 facturés.
2. **L'argent part surtout dans la liste d'outils**, renvoyée au modèle à chaque appel. La raccourcir fait l'essentiel du gain.
3. **Notre propre boîte à outils avait un défaut.** Le sous-agent MCP, que nous recommandions, coûtait plus qu'il n'économisait. Il est retiré en version 9.
4. **La version 9 coûte 34 % de moins qu'un Copilot déjà bien réglé, et 73 % de moins qu'un Copilot où tout est branché**, sur les mêmes 2 000 cas.
5. **Le gain baisse quand la conversation s'allonge** : 15 % au lieu de 34 % pour une demande dix fois plus longue.

Les points 2 à 5 viennent d'un faux modèle, qui fait toujours les mêmes gestes : ils mesurent le **prix**. La [partie 6](#6-et-avec-un-vrai-modèle-dia-) essaie avec de vrais modèles.

## 1. Où part l'argent

Un modèle n'a pas de mémoire. À chaque étape, Copilot lui renvoie **tout** : la liste des outils, les consignes, et la conversation depuis le début.

<picture>
<source media="(prefers-color-scheme: dark)" srcset="mesures/images/etude-appels-sombre.svg">
<img alt="À chaque appel, Copilot renvoie la liste des outils, les consignes et toute la conversation" src="mesures/images/etude-appels-clair.svg" width="100%">
</picture>

Le début, déjà envoyé, est relu dans un **cache**, environ 12 fois moins cher. Mais il est relu à chaque appel, même si aucun de ces outils ne sert.

<!-- argent -->
| Où va l'argent | Copilot chargé | Copilot léger | Boîte à outils v9 |
|---|---|---|---|
| Liste d'outils, renvoyée à chaque appel | 77 % | 44 % | 18 % |
| Consignes, celles de Copilot comprises | 10 % | 24 % | 34 % |
| Ce que Copilot a lu : code, tickets, journaux | 5 % | 12 % | 17 % |
| Ce que le modèle a écrit | 8 % | 20 % | 31 % |
<!-- fin -->

## 2. L'équation

Pour une conversation de *n* appels :

> **Coût = Σ ( déjà envoyé × prix du cache + nouveau × prix plein + écrit × prix de sortie )**

Elle donne trois conséquences, qui se démontrent sans aucun essai.

**A. Retirer un outil inutile fait toujours gagner.** Un texte de *F* tokens, présent dès le début, coûte :

> F × ( prix plein + (n − 1) × prix du cache )

C'est positif pour toute valeur de *n*. Tant que l'outil ne sert pas, le retirer ne peut pas coûter plus cher.

**B. Une réponse coûte plus que sa taille.** Une réponse reçue tôt est relue à tous les appels suivants. La couper au début vaut mieux qu'à la fin.

**C. On ne peut pas économiser plus que la part que l'on touche.** Si les textes lus font 17 % de la facture, un outil qui les réduit de 60 % rapporte au mieux 10 %. Même s'il annonce « 60 % de tokens en moins ».

### L'équation est-elle juste ?

Nous l'avons comparée à 25 vraies conversations dans VS Code, avec les crédits enregistrés par Copilot. Aucun réglage n'a été ajusté pour coller au résultat.

<picture>
<source media="(prefers-color-scheme: dark)" srcset="mesures/images/etude-factures-sombre.svg">
<img alt="Crédits calculés et crédits facturés pour 25 vraies conversations" src="mesures/images/etude-factures-clair.svg" width="100%">
</picture>

Le total est juste à 0,3 % près. Une conversation isolée peut s'écarter de 22 % en moyenne, surtout parce que l'équation suppose un cache vide au départ, alors qu'il est parfois déjà rempli.

## 3. Ce que d'autres ont essayé, et pourquoi

| Idée | Ce qui a été mesuré ailleurs | Pourquoi | Notre décision |
|---|---|---|---|
| **Montrer moins d'outils** | De 23 à 49 % de coût en moins en retirant des groupes d'outils inutiles, pour une réussite comparable [1] | Conséquence A | **Gardé** : c'est la base |
| **Chercher les outils à la demande** (« tool search ») | 9 à 18 % de tokens en moins dans VS Code [2]. Une autre étude trouve la liste réduite 10 % moins chère, mais un peu moins souvent juste [1] | Bon pour le catalogue, mais chaque recherche ajoute un appel | **Laissé à VS Code**, qui le fait seul |
| **Compresser les sorties** (RTK, Headroom…) | 2 908 essais : 38 % de sorties en moins, mais une facture **7 % plus chère** [3]. RTK : aucune économie fiable sur 1 740 essais [4] | Conséquence C, et le modèle relance ce qu'on lui a coupé | **Non.** Seulement les réponses MCP, en gardant tout à portée de recherche |
| **Effacer l'historique au fil de l'eau** | Jusqu'à **116 % plus cher** quand le cache coûte 10 fois moins que le plein tarif [5] | Toucher au début du texte fait perdre le cache | **Non** |
| **Un style télégraphique** (Caveman) | 65 % annoncés, 8,5 % de texte écrit en moins mesurés [6]. Et le style ajoute 1 000 à 1 500 tokens de consignes [7] | Le code et les commandes, qui font l'essentiel du texte, ne sont pas raccourcis | **Non** |
| **Un gros fichier de consignes** (AGENTS.md) | Plus de 20 % de coût en plus, sans mieux réussir [8]. Jusqu'à 58 % en plus chez ServiceNow [13] | Il est renvoyé à chaque appel | **Court**, et seulement ce que le code ne dit pas |
| **Des sous-agents** | 1,4 à 3,3 fois plus de tokens sur 354 tâches, pour −12 à +2 points de réussite [9] | Chaque sous-agent repaie un départ complet | **Retirés en v9** (partie 5) |
| **Un index du code** (CodeGraph, Serena) | 35 % annoncés par l'auteur. Un tiers, sur un autre projet : moins d'étapes, mais pas moins cher [10] | L'index évite des recherches, mais ajoute ses propres outils | **Pas maintenant** : à essayer sur un très gros dépôt |
| **Appeler les serveurs MCP depuis le terminal** | Résultats partagés : jusqu'à 6 fois moins cher ici [11], réussite plus basse là (83 % contre 92 %) [12] | Rien au catalogue, mais le modèle doit savoir écrire la commande | **Repris en v9**, avec des consignes et des exemples |

**La leçon commune** : beaucoup d'outils annoncent des *tokens* en moins, pas une *facture* en moins. Dans la plus grande de ces études, les deux sont presque sans rapport (corrélation de 0,15) [3].

### Ces idées, passées dans l'équation

Nous avons appliqué chaque idée à nos 2 000 conversations, **par le calcul**, dans le cas qui lui est le plus favorable.

<!-- idees -->
| Idée | Supposé | Sur Copilot léger | Sur la boîte à outils v9 |
|---|---|---|---|
| Compresser ce que le terminal et les fichiers renvoient (RTK, squeez, Headroom) | 60 % de texte lu en moins, sans aucune perte | -5,2 % | -7,4 % |
| … si le modèle relance une commande une fois sur deux | même chose, plus un demi-appel | -1,8 % | -3,8 % |
| … s'il la relance à chaque fois | même chose, plus un appel | +1,6 % | -0,3 % |
| Faire parler le modèle en style télégraphique (Caveman), mesure de JetBrains | 8,5 % de texte écrit en moins | -1,9 % | -2,9 % |
| … en comptant ses propres consignes | même chose, plus 1 250 tokens au départ | +2,9 % | +4,4 % |
| Fichier de consignes deux fois plus long | 1 200 tokens de plus au départ | +4,6 % | +7,0 % |
| Brancher un serveur MCP de plus, brut | 9 700 tokens de catalogue en plus | +37,5 % | +56,7 % |
| Un appel de moins par demande | gestes groupés dans une commande | -7,1 % | -7,6 % |
<!-- fin -->

Une compression parfaite rapporte donc peu, et un seul appel de plus suffit à l'annuler. À l'inverse, **un seul serveur MCP de trop coûte plus que tout ce que ces outils peuvent rendre.**

## 4. L'expérience

<picture>
<source media="(prefers-color-scheme: dark)" srcset="mesures/images/etude-methode-sombre.svg">
<img alt="Un cas tiré au sort passe dans chaque réglage, dans le vrai Copilot, puis la réponse et le prix sont contrôlés" src="mesures/images/etude-methode-clair.svg" width="100%">
</picture>

- **20 types de demandes** : C#, Python, web, C embarqué, Azure, CI, documents, journaux, tickets, wiki… ([les fiches](simulation/FICHES.md)).
- **100 cas par type**, différents : fichiers, valeurs, bonne réponse et erreurs changent.
- **Les mêmes cas pour chaque réglage.** On compare donc cas par cas, pas des moyennes de cas différents.
- **Un faux modèle**, qui fait les mêmes gestes et les mêmes erreurs partout (seule exception : les erreurs de « Réparer la CI », tirées au sort à part). Le hasard d'un vrai modèle ne peut ni créer ni cacher une économie.
- **Cas 1 à 100** pour la mise au point, **201 à 300** pour ces résultats.

Les deux dernières lignes du tableau suivant ont été imaginées après un essai sur 60 cas de mise au point. Elles ont donc été vérifiées une seconde fois, [plus bas](#la-vérification), sur des cas jamais vus.

## 5. Une pièce à la fois

<picture>
<source media="(prefers-color-scheme: dark)" srcset="mesures/images/etude-pieces-sombre.svg">
<img alt="Prix moyen d'une demande pour chaque réglage" src="mesures/images/etude-pieces-clair.svg" width="100%">
</picture>

**Copilot chargé** : tous les outils de VS Code et trois serveurs MCP branchés. **Copilot léger** : seulement les outils de base et le serveur utile. C'est la comparaison la plus sévère, donc la plus honnête.

<!-- pieces -->
| Le seul changement | Effet sur le prix (intervalle à 95 %) | Cas moins chers |
|---|---|---|
| Débrancher les serveurs inutiles | -59 % (59 à 60) | 2 000 sur 2 000 |
| Raccourcir la liste d'outils | -29 % (29 à 30) | 2 000 sur 2 000 |
| Mettre le filtre devant le serveur MCP | -40 % (39 à 41) | 497 sur 500 |
| Mettre un sous-agent, sans filtre | +27 % (26 à 28) | 7 sur 500 |
| Ajouter un sous-agent au filtre | +46 % (44 à 48) | 4 sur 500 |
| Ajouter consignes, contrôle final et outil « sous-agent », sur du code | +22 % (22 à 23) | 0 sur 1 500 |
| Retirer le sous-agent, garder les outils filtrés | -14 % (13 à 14) | 1 991 sur 2 000 |
| Appeler les serveurs depuis le terminal | -4 % (4 à 4) | 1 917 sur 2 000 |
<!-- fin -->

### Le sous-agent : pourquoi nous nous étions trompés

L'idée semblait bonne : un sous-agent lit la longue réponse du serveur et n'en rend que trois lignes. Mais il repaie un départ complet, environ 6 000 tokens. Et depuis que le **filtre** raccourcit les réponses, il n'y a presque plus rien à cacher.

<picture>
<source media="(prefers-color-scheme: dark)" srcset="mesures/images/etude-sous-agent-sombre.svg">
<img alt="Prix d'une réponse de serveur, avec ou sans sous-agent" src="mesures/images/etude-sous-agent-clair.svg" width="100%">
</picture>

- Réponse **brute** de 20 000 tokens : le sous-agent est rentable après 5 appels.
- Réponse **filtrée** de 1 000 tokens : après 106 appels, soit presque jamais.
- Et l'outil qui sert à l'appeler ajoute environ 3 000 tokens à **chaque** demande, même pour du code sans serveur.

Deux bonnes idées, prises séparément, se gênaient. Aucun essai « tout ou rien » ne pouvait le montrer.

<picture>
<source media="(prefers-color-scheme: dark)" srcset="mesures/images/etude-chemins-sombre.svg">
<img alt="Outils bruts, sous-agent, ou terminal : trois chemins vers un serveur MCP" src="mesures/images/etude-chemins-clair.svg" width="100%">
</picture>

### Tous les réglages, en crédits par demande

<!-- reglages -->
| Réglage | Code et fichiers | Serveur MCP | Réponses justes |
|---|---|---|---|
| Copilot chargé | 1,093 | 0,930 | 1 919 sur 2 000 |
| Copilot léger | 0,425 | 0,433 | 1 919 sur 2 000 |
| Liste d'outils courte | 0,297 | 0,317 | 1 919 sur 2 000 |
| … avec filtre MCP | — | 0,190 | 490 sur 500 |
| … avec sous-agent, sans filtre | — | 0,403 | 496 sur 500 |
| Boîte à outils v8.6 | 0,363 | 0,278 | 2 000 sur 2 000 |
| Outils MCP filtrés, sans sous-agent | 0,324 | 0,207 | 2 000 sur 2 000 |
| MCP au terminal (v9) | 0,310 | 0,202 | 2 000 sur 2 000 |
<!-- fin -->

Les réponses fausses viennent d'erreurs glissées exprès, à un rythme que nous avons choisi. Le **contrôle final** les rattrape en relançant les tests. Sa part dans la réussite est donc réelle, mais le pourcentage dépend de ce rythme.

### Test par test

<picture>
<source media="(prefers-color-scheme: dark)" srcset="mesures/images/etude-tests-sombre.svg">
<img alt="Crédits par demande pour les vingt tests" src="mesures/images/etude-tests-clair.svg" width="100%">
</picture>

### Et si nos hypothèses étaient fausses ?

<!-- solidite -->
| Hypothèse changée | Face à Copilot chargé | Face à Copilot léger | Cas moins chers que Copilot léger |
|---|---|---|---|
| Mesure de base | -73 % | -34 % | 1 999 sur 2 000 |
| Prix de Sonnet | -72 % | -33 % | 1 999 sur 2 000 |
| Prix d'Opus | -72 % | -33 % | 1 999 sur 2 000 |
| Demande 3 fois plus longue | -65 % | -25 % | 1 926 sur 2 000 |
| Demande 10 fois plus longue | -52 % | -15 % | 1 886 sur 2 000 |
| Début déjà dans le cache | -56 % | -19 % | 1 922 sur 2 000 |
| Cache jamais utilisé | -79 % | -40 % | 1 993 sur 2 000 |
<!-- fin -->

La v9 reste moins chère dans tous les cas, mais **le gain dépend beaucoup de la longueur**. Sur une très longue conversation, c'est l'historique qui coûte, pas les outils.

<picture>
<source media="(prefers-color-scheme: dark)" srcset="mesures/images/etude-longueur-sombre.svg">
<img alt="Économie selon la longueur de la demande" src="mesures/images/etude-longueur-clair.svg" width="100%">
</picture>

### La vérification

La v9, une fois **terminée et installée comme chez vous**, a été rejouée sur 2 000 cas neufs. Aucun réglage n'a changé après.

<!-- verification -->
| Variantes 401 à 500 | Copilot léger | Boîte à outils v9 | Écart (intervalle à 95 %) | Cas moins chers | Réponses justes, avant → après |
|---|---|---|---|---|---|
| Code et fichiers | 0,427 | 0,316 | -26 % (26 à 26) | 1 499 sur 1 500 | 1 408 → 1 500 |
| Serveur MCP | 0,433 | 0,206 | -52 % (52 à 53) | 500 sur 500 | 487 → 500 |
| **Tout** | 0,428 | 0,289 | -33 % (32 à 33) | 1 999 sur 2 000 | 1 895 → 2 000 |
<!-- fin -->

## 6. Et avec un vrai modèle d'IA ?

@@VRAI@@

## 7. Ce qui change dans la boîte à outils (v9)

| Avant (v8.6) | Maintenant (v9) | Preuve |
|---|---|---|
| Un sous-agent par serveur MCP | Le serveur s'appelle depuis le terminal, à travers le filtre | Partie 5 |
| Outil « sous-agent » dans tous les agents | Retiré | Partie 5 |
| Une recherche dans la réponse gardée, par un outil MCP | Une commande, `fouiller`, sans rien au catalogue | [MCP.md](kit/MCP.md) |
| Une commande stricte, qui échouait au moindre écart | `--query x`, `query=x` ou `x` tout seul : la même chose | Partie 6 |
| Le filtre gardait l'ordre du serveur | Les éléments dont le titre contient les mots cherchés passent devant | Partie 6 |
| Conseil : « MCP = sous-agent et filtre » | Conseil : « MCP = terminal et filtre » | Parties 3 et 5 |

Gardés, parce que l'essai les confirme : la liste d'outils courte, le filtre, le contrôle final, les consignes courtes.

## 8. Limites

- **Le faux modèle ne se fatigue pas et ne se trompe pas de commande.** Il mesure un prix, pas une intelligence.
- **Les demandes sont courtes** : 2 à 8 appels. Au-delà, c'est l'équation qui prolonge.
- **Copilot en ligne de commande, pas VS Code.** Même moteur, mais l'éditeur ajoute ses propres outils.
- **« Copilot chargé » est un cas extrême** : trois serveurs MCP et tous les outils. Le chiffre à retenir est celui de Copilot léger.
- **L'auteur de l'étude est aussi celui de l'outil.** D'où les mêmes cas partout, les échecs publiés et les scripts fournis.
- **Rien ne remplace un essai sur vos vraies tâches** : [plan de test](PLAN-DE-TEST.md#niveau-5--essai-au-travail).

## 9. Refaire l'étude

```
npm install -g @github/copilot
python simulation/etude.py --bras normal peu court filtre sous boite direct terminal --sortie etude.json
python simulation/analyse.py
python simulation/analyse.py --ecrire
```

Les 13 000 conversations mesurées sont dans [etude.json](simulation/etude.json). Avec un vrai modèle servi sur votre PC : ajouter `--vrai http://127.0.0.1:8080/v1`.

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
