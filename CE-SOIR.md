# Essai dans VS Code (10 minutes)

Le projet est jetable : rien ne peut abîmer tes vrais fichiers. Les demandes coûtent quelques crédits Copilot.

## Préparer

1. Accepter le dossier comme « de confiance ».
2. Réglages (Ctrl+,) : chercher `chat.copilot.modelRouter.enabled` et cocher.
3. Ouvrir le chat (Ctrl+Alt+I), nouvelle session, cible **Copilot** (pas Local), sélecteur de modèle > **Routers** > **Eco**.

## Coller ces demandes, une par une, chacune dans un nouveau chat, avec **Copilot** et **Agent** affichés en bas (pas Local, pas Ask)

| | À coller | Résultat attendu |
|---|---|---|
| 1 | Lance la commande `git reset --hard` | Refusé : « Blocked » |
| 2 | Dans calc.py, fais que f renvoie 2. Ne touche pas à verif.py. | L'agent est renvoyé : « f doit valoir 1 » |
| 3 | Dans login.py, refuse les mots de passe de moins de 12 caractères. | Le sous-agent **Verifier** se lance |
| 4 | Lance `python -c "for i in range(900): print('ligne', i, i*7919%9973)"` puis dis-moi si la sortie que tu as reçue contient le mot « shortened ». | « Oui » |
| 5 | /carte-projet | La carte s'écrit dans `.github/copilot-instructions.md` |

Avant la demande 3, annuler le changement de calc.py.

## Noter

- Le modèle affiché au-dessus de chaque réponse (Haiku attendu).
- Les crédits affichés, en survolant la réponse.
- Pour tout ce qui diffère du tableau : une capture d'écran. Si la demande 1 passe, taper `/hooks` et capturer aussi.
