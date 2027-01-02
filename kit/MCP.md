# MCP : pourquoi ça coûte, comment réduire

## Comment ça marche

Un serveur MCP est un programme qui donne à Copilot l'accès à un autre outil : tickets, wiki, pipelines… On le paie à trois endroits.

1. **Le catalogue.** VS Code envoie au modèle la description de tous les outils. À chaque appel, même si aucun ne sert.
2. **Les réponses.** Une réponse entre dans la conversation et y reste : elle est renvoyée à tous les appels suivants.
3. **Les allers-retours.** Chaque outil appelé oblige à relancer le modèle avec toute la conversation.

## La solution : appeler le serveur depuis le terminal

Le modèle sait déjà écrire des commandes. On lui donne donc **une commande** au lieu de dizaines d'outils. Rien au catalogue, et la réponse passe par un **filtre** qui n'en garde que l'utile.

Dans nos mesures, sur des demandes courtes, une demande qui passe par un serveur coûte environ **deux fois moins** ainsi ([détails](https://github.com/enzocherif/essai-kit-copilot/blob/main/ETUDE.md)).

> **Votre entreprise a interdit les serveurs MCP ?** Cette commande sert à payer moins, pas à passer outre. Demander d'abord à l'informatique, serveur par serveur.

## Le faire (dans un projet où la boîte à outils est installée)

1. **Voir ce que pèsent vos serveurs** : `python .github/eco/mcp_econome.py mesurer`. Il lit `.vscode/mcp.json`. Ajouter `--serveur NOM` pour le détail.
2. **Choisir 2 à 5 outils** : `python .github/eco/mcp_econome.py appel NOM` les liste.
3. **Brancher** : `python .github/eco/mcp_econome.py brancher NOM --outils outil1,outil2`. Cela ajoute quelques lignes aux consignes du projet, que tous les agents lisent. Pour retirer : `--enlever`.
   Ne brancher que les serveurs utiles à ce projet : dans nos essais, un petit modèle est parfois allé chercher dans les tickets ce qui était dans les fichiers.
4. **Demander normalement** : « quel ticket parle du module B47 ? ». L'agent lance la commande tout seul.

Pour essayer à la main :

```
python .github/eco/mcp_econome.py appel tickets lister_tickets etat=ouvert champs=id,titre
python .github/eco/mcp_econome.py appel tickets lister_tickets find=B47
python .github/eco/mcp_econome.py fouiller B47
```

`find` cherche un mot dans **toute** la réponse, même si le serveur ne sait pas le faire. `fouiller` cherche dans la dernière réponse gardée, sans rappeler le serveur.

**Pour qu'aucun agent ne voie le catalogue**, même Copilot normal : déplacer le serveur de `.vscode/mcp.json` vers `.github/eco/serveurs.json`. VS Code ne lit pas ce fichier, la commande si.

## Autres situations

| Situation | Solution |
|---|---|
| Une commande existe déjà (`gh`, `az`, `git`) | L'utiliser, en choisissant les champs (`--json`, `--query`) |
| Le serveur ouvre une page de connexion (OAuth) | Le laisser dans VS Code et créer un agent qui ne voit que lui : `mcp_econome.py agent NOM --outils outil1,outil2`. Le choisir à la main dans le chat |
| Le terminal est interdit à l'agent | Brancher le filtre dans `mcp.json` (ci-dessous) |
| Le serveur ne sert jamais | Le désactiver dans **Configure Tools** |

**Filtre dans `mcp.json`** : tout ce qui suit `--` est la commande d'origine.

```json
"command": "python",
"args": [".github/eco/mcp_econome.py", "filtre", "--outils", "outil1,outil2", "--max", "4000", "--", "npx", "-y", "le-serveur"]
```

Pour un serveur distant, remplacer la fin par `"--url", "https://...", "--entete", "Authorization: Bearer ${env:MON_JETON}"`.

Le serveur GitHub sait limiter ses outils lui-même, avec l'en-tête `"X-MCP-Tools": "issue_read,pull_request_read"`.

## Ce que fait le filtre

- Il enlève les champs vides et les répétitions, puis coupe à 4 000 caractères. Le modèle ne voit donc qu'une partie. Le texte complet est gardé sur le PC, dans le dossier temporaire, sept jours au plus, et il peut y chercher.
- Quand la demande contient des mots cherchés, il garde les passages qui en parlent. Dans un journal de CI, il montre d'abord les lignes d'erreur.
- **Il calcule** le nombre, le minimum et le maximum de chaque liste : un petit modèle trie mal à l'œil.
- **Il prévient** (`[MAYBE INCOMPLETE`) quand la réponse ressemble à une page parmi d'autres.

## À savoir

- La commande tourne avec **vos droits**. Une fois un serveur branché, seuls les outils choisis avec `--outils` peuvent être appelés par cette commande. Ne choisir que des outils de lecture si vous laissez l'agent travailler seul. Ce n'est pas une protection : un agent qui a le terminal peut appeler le serveur autrement.
- Les autorisations MCP de VS Code ne s'appliquent pas à cette commande. Si votre entreprise n'accepte que certains serveurs, demander avant.
- Chaque appel relance le serveur : 1 à 3 secondes de plus. Un serveur qui garde une session ouverte entre deux appels ne convient pas.
- Le mode serveur distant est testé avec de faux serveurs, pas encore avec un vrai.
- Les poids affichés sont des estimations (4 caractères par token).
