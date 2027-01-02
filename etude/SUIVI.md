# Suivi

Ce qui a été fait, ce qui a été trouvé, ce qui reste. Le plus récent en premier.

## 1er janvier 2027, dans la nuit : premier essai avec Sonnet

Version 14.0 publiée, cinq tâches, 572 crédits : −10 %, tout réussi des deux côtés. Aucun gain sur la tâche écrite par quelqu'un d'autre (+1 %). Trop peu pour conclure. [Les résultats](RESULTATS-SONNET.md).

## 1er janvier 2027, au soir : l'étude avec Haiku

**24 tâches, 537 crédits, aucune panne.** −15 % de crédits avec la boîte à outils, sans gain de fiabilité. Sans la tâche du site web, −7 %, pas prouvé. Sur la tâche écrite par quelqu'un d'autre, +2 %. Tout est dans [les résultats](RESULTATS-HAIKU.md).

## 1er janvier 2027, à l'aube : second essai de mise au point

**Six tâches dures, trois réglages, Haiku, numéro 902.** Aucune panne, 118 crédits. Le détail est dans le [protocole](../PROTOCOLE.md#ce-que-lessai-de-mise-au-point-a-changé).

- **−24 % de crédits avec la boîte à outils**, moins chère dans les six tâches. **−6 % avec la liste d'outils courte seule.** Six tâches ne prouvent rien.
- **Haiku réussit presque tout**, même les tâches dures. Les deux seuls échecs sont des arrêts au plafond de crédits. L'étude mesurera donc surtout un coût.

**Ensuite** : l'étude avec Haiku, 24 tâches par réglage, environ 480 crédits, 775 au plus. Sur accord seulement.

## 1er janvier 2027, dans la nuit : tâches dures prêtes

**Aucun crédit dépensé.** Tout est sur des branches de côté ; `main` n'a pas changé.

- **Cinq tâches durcies**, en deux temps, et **une sixième écrite par un agent qui n'a vu ni la boîte à outils ni l'étude** : ajouter une fonction à un outil Python de 100 fichiers. Cet agent connaissait seulement les titres des projets en cours de l'auteur, et dit ne pas s'en être servi.
- **Un troisième réglage, « mini »** : seulement une liste d'outils courte. Il dira si le reste de la boîte à outils est utile.
- **Un relecteur extérieur** a trouvé douze défauts. Les plus graves : un tableau de bord accepté sans être plus rapide, un CSV juste refusé à cause de ses titres, une cause de panne invisible dans 18 cas sur 60, un utilisateur scripté qui disait « c'est corrigé » à tort. Tous sont corrigés ou écrits dans les limites.
- **Sa critique de fond** : la boîte à outils et les tâches ont le même auteur, et les consignes répondent aux pièges. D'où la sixième tâche, et les totaux avec et sans la tâche des spécifications.

**Reste incertain** : la difficulté réelle. La tâche 6 exige 21 points justes sur 21, un modèle rapide la ratera peut-être toujours. Le coût avec GPT-6 Luna et Sonnet est inconnu. D'où un second essai de mise au point avant l'étude : numéro 902, 231 crédits au plus, sur accord seulement.

## 31 décembre 2026, au soir : l'essai de mise au point a eu lieu

**Les cinq tâches avec Haiku, version 13.1, numéro 901.** Aucune panne. 27 crédits dépensés sur 250. Données : [`mise-au-point-901.jsonl`](premieres-mesures/mise-au-point-901.jsonl). Cinq tâches ne prouvent rien.

| Tâche | Crédits, sans → avec | Réussie |
|---|---|---|
| Parseur à partir d'ICD | 5,4 → 8,0 | des deux côtés |
| Merge request | 2,1 → 2,1 | des deux côtés |
| Site inconnu | 2,2 → 0,9 | des deux côtés |
| Application .NET | 1,8 → 1,3 | des deux côtés |
| Tableau de bord | 1,8 → 1,7 | des deux côtés |

**Lu en détail :**

- **ICD** : avec la boîte à outils, Copilot relit les documents après les avoir comparés, étudie `temoin.py` avant de s'en servir, puis recalcule tous les résultats avec un second programme. Corrigé dans la version 14 (branche `apres-essai`) : consignes plus nettes, et `temoin.py noter` se règle en une commande.
- **Merge request** : Copilot a interrogé l'API à la main au lieu de lancer `attendre_ci.py`. Corrigé : le guide le propose dès qu'un pipeline est rouge.
- **Site** : le script évite le navigateur, 15 allers-retours au lieu de 36.
- **Limite** : Haiku réussit tout des deux côtés. Ces tâches mesurent un coût, pas un gain de fiabilité.

**Reste à faire** : choisir entre ces tâches et des tâches plus dures, puis fixer le nombre de tâches. Aucun nouvel essai sans accord.

## 29 décembre 2026, dans la nuit : PRÊT

**Relu par deux relecteurs extérieurs** (des agents d'IA qui n'avaient pas écrit le projet).

- **Étude, trois défauts bloquants corrigés** : une bonne réponse refusée à cause de sa mise en page, une autre à cause des accents (4 numéros sur 8 touchés), et un double départ possible, donc des crédits payés deux fois.
- **Étude, plus juste** : les pannes touchent autant l'API que les pages, les noms de dossiers ne disent plus quel réglage est essayé, une seule tâche ne peut plus renverser la conclusion. Ce qui est réglé d'avance pour la boîte à outils est écrit dans le [protocole](../PROTOCOLE.md).
- **`documents.py`** : 15 familles de défauts, dont des changements perdus en silence (lignes permutées, adresse IP, « = » devenu « ≠ », majuscules, valeur en haut d'une page de PDF). Tout est corrigé, et 51 petits cas les surveillent maintenant : `tests/essai_relecture.py`.
- **Nouveau** : `temoin.py`, pour modifier un parseur sans casser les anciens projets. `installer.py --perso`. Voir [les versions](../kit/VERSIONS.md).

**Essayé sur des documents jamais vus** : deux versions d'une liste de 917 registres. 100 ajouts, 1 retrait, 26 changements : tous trouvés, aucune fausse alerte.

**Le départ automatique de GitHub marche** : il s'est déclenché pour la première fois le 29 décembre à 3 h 58 UTC, sans rien lancer, comme prévu.

**Écarté pour l'instant** : un garde-fou qui refuserait à Copilot de refaire trois fois le même geste. Impossible à essayer sans crédits, et un tel programme peut bloquer Copilot s'il se trompe. L'essai de mise au point dira si ces répétitions existent vraiment.

**Ensuite** : plus de changement dans `kit` ni dans `etude` avant l'essai, sauf défaut bloquant.

## 28 décembre 2026, tard le soir : toujours PRÊT

`documents.py` essayé sur de vrais ICD publics, et corrigé : voir [ICD_PUBLICS.md](ICD_PUBLICS.md). Les tâches de l'étude n'ont pas changé.

## 28 décembre 2026, au soir : PRÊT pour l'essai de mise au point

**Fait**

- **Spécifications irrégulières** : `documents.py` essayé sur de faux documents aux colonnes renommées, en-têtes sur deux lignes, tableaux coupés, positions en hexadécimal et bits écrits « 3..5 ». Word, même langue : 840 changements cachés sur 840, aucune fausse alerte. Word, français contre anglais : 840 sur 840, 25 fausses alertes. PDF : 223 sur 224, 5 fausses alertes.
- **D'autres bonnes solutions**, écrites autrement que la nôtre, sont acceptées dans les cinq tâches.
- **Tous les numéros prévus** (901, puis 1001 à 1008) donnent un cas correct dans les cinq tâches, sous Windows.
- **Le navigateur** donné à Copilot seul démarre sous Windows et ouvre le site d'essai.

**Trouvé et corrigé**

- Avant ces essais, `documents.py` perdait un changement sur quatre dans les PDF : mots coupés dans une cellule, tableaux à cheval sur deux pages.
- La correction de la tâche « site » n'acceptait qu'un CSV à points-virgules. Une virgule est maintenant acceptée.

**Reste incertain**

- Les faux documents et l'outil ont le même auteur. De vrais documents seront plus surprenants.
- Un message renommé avec très peu de champs peut apparaître comme « absent » d'un côté et « nouveau » de l'autre. Il est signalé, mais pas rapproché.
- Le départ automatique de GitHub ne s'est encore jamais déclenché. L'essai sera lancé à la main.

**Ensuite** : plus de changement dans `kit` ni dans `etude` avant l'essai, sauf défaut bloquant. L'essai a lieu après le rechargement des crédits, le 1er janvier à 0 h UTC.
