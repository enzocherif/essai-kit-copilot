# MCP : pourquoi ça coûte, comment réduire

## Comment ça marche

Un serveur MCP est un programme qui propose des outils (lire un ticket, chercher une page…). Le modèle ne lui parle pas : c'est VS Code qui fait l'intermédiaire. On paie à trois endroits.

1. **Le catalogue.** Pour que le modèle sache quels outils existent, VS Code lui envoie leur description. À chaque appel, même si aucun ne sert.
2. **Les réponses.** Une réponse entre dans la conversation et y reste : elle est renvoyée à tous les appels suivants. Un serveur bavard coûte donc bien plus que sa réponse.
3. **Les allers-retours.** Chaque outil appelé oblige à relancer le modèle avec toute la conversation.

VS Code peut charger le catalogue à la demande (« tool search »). Cela aide sur le point 1 seulement, dépend du modèle, et n'est pas toujours actif : nous avons vu 25 outils envoyés à un moment et 95 à un autre, sur le même PC.

## Que faire, du plus rentable au moins rentable

| Situation | Solution |
|---|---|
| Une commande existe (`gh`, `az`, `git`) | La commande, en choisissant les champs (`--json`, `--query`). Rien au catalogue |
| Le serveur sert de temps en temps | Un **sous-agent** qui a seul accès au serveur. L'agent principal ne voit que sa réponse, en 15 lignes au plus |
| Le serveur est bavard | Le **filtre** : 2 à 5 outils visibles, réponses allégées puis coupées à 4 000 caractères. Le reste est gardé en mémoire et le modèle peut y chercher (`search_saved_answer`). Quand la demande contient des mots cherchés, il garde les passages qui en parlent, pas le début du texte. Dans un journal de CI, il montre d'abord les lignes d'erreur |
| Le serveur ne sert jamais | Le désactiver dans **Configure Tools** |

## Le faire (dans un projet où le kit est installé)

1. **Mesurer** : `python .github/eco/mcp_econome.py mesurer`. Il lit `.vscode/mcp.json`, lance vos serveurs locaux et affiche leur poids. `--serveur NOM` donne le détail.
2. **Créer le sous-agent** : `python .github/eco/mcp_econome.py agent NOM --outils outil1,outil2`. L'agent Eco l'appelle tout seul quand il en a besoin.
3. **Brancher le filtre** dans `.vscode/mcp.json` :

   ```json
   "command": "python",
   "args": [".github/eco/mcp_econome.py", "filtre", "--outils", "outil1,outil2", "--max", "4000", "--", "npx", "-y", "le-serveur"]
   ```

   Tout ce qui suit `--` est la commande d'origine du serveur. Pour un serveur distant (`url`), remplacer la fin par l'adresse :

   ```json
   "args": [".github/eco/mcp_econome.py", "filtre", "--outils", "outil1,outil2", "--url", "https://...", "--entete", "Authorization: Bearer ${env:MON_JETON}"]
   ```

   Un serveur qui ouvre une page de connexion (OAuth) reste branché normalement, avec le sous-agent seul.
4. **Vérifier** : `python sessions.py --outils` montre les outils qui remplissent le plus vos conversations.

Le serveur GitHub sait limiter ses outils lui-même, avec l'en-tête `"X-MCP-Tools": "issue_read,pull_request_read"` dans `mcp.json`.

## À savoir

- **Un petit modèle trie mal à l'œil.** Dans un essai, il a reçu les 12 bonnes dates et s'est trompé de plus ancienne. Le filtre calcule donc lui-même le nombre, le minimum et le maximum de chaque liste.
- **Une page n'est pas toute la liste.** Dans un autre essai, le modèle a demandé 50 tickets sur 120, n'a rien trouvé, et a répondu « ce ticket n'existe pas ». Le filtre écrit maintenant `[MAYBE INCOMPLETE` quand la réponse ressemble à une page pleine, et le sous-agent ne met plus de petite limite.
- Un sous-agent a un coût de départ. Pour une seule petite question, la commande reste moins chère.
- Le mode serveur distant est testé avec de faux serveurs, pas encore avec un vrai.
- Les poids affichés sont des estimations (4 caractères par token).
- Si votre entreprise n'autorise que certains serveurs, un serveur derrière le filtre peut être refusé : faire valider la ligne modifiée.
