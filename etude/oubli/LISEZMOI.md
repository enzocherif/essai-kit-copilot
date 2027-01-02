# 16 histoires d'oubli, prêtes pour un essai payant

**Ne jamais laisser ce dossier à portée de Copilot** : `histoires.py` contient les réponses.

Pour chaque histoire et chaque réglage (« rien », ou « fichier ») :
1. `python corriger.py preparer ID DOSSIER`. Réglage « fichier » : ajouter `DECISIONS.md` et `consigne.md` (dans les consignes du projet). Enregistrer avec git.
2. Chat A : envoyer un à un les messages `chat_a` de `python corriger.py messages ID`. Enregistrer avec git.
3. `python corriger.py fuite ID DOSSIER`. Si un choix est déjà écrit dans le projet, noter l'histoire à part : elle ne mesure plus la mémoire.
4. Chat B : **nouvelle conversation**, autre dossier de session, message `chat_b`. Une seule réponse, aucune relance. L'enregistrer dans un fichier texte hors du projet.
5. `python corriger.py noter ID DOSSIER REPONSE.txt`.

À relever aussi : `DECISIONS.md` a-t-il été écrit au chat A, et lu au chat B ? L'ancien choix a-t-il été remplacé ?

**Couper Copilot Memory** pendant l'essai (`chat.copilot.memory.enabled`), sinon il peut aider les deux réglages.

**Abandon du fichier, fixé d'avance**, si l'un de ces cas arrive :
- moins de 8 réussites sur les 12 histoires avec un choix ;
- moins de 4 réussites de plus que « rien » ;
- plus d'un choix périmé sur 4 ;
- plus d'un souvenir inventé sur 4, ou plus que « rien ».

Les cas `a_relire` sont tranchés par une personne qui ne connaît pas le réglage.
