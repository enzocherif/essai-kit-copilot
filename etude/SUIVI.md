# Suivi

Ce qui a été fait, ce qui a été trouvé, ce qui reste. Le plus récent en premier.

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
