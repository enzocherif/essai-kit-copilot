# Boîte à outils Copilot économe, v9

But : moins de tokens, un modèle rapide par défaut, un modèle fort pour le complexe. Rien ne ralentit Copilot pendant qu'il travaille.

## Par où commencer

Tout est détaillé dans `AU-TRAVAIL.md`, message pour l'administrateur compris.

1. `python diagnostic.py --jours 30`, sur le PC du travail, **avant** d'installer. Il classe vos fuites de crédits, de la plus grosse à la plus petite. Rien ne sort du PC et cela ne coûte aucun crédit.
2. Lire `COUTS.md` : tout ce qui coûte et quoi faire. La relecture automatique des pull requests est à vérifier en premier.
3. Installer, travailler une semaine, relancer le diagnostic et comparer.

## Installer (5 minutes)

Il faut Git et Python 3.9 ou plus.

1. `python installer.py CHEMIN_DU_PROJET`. Vos fichiers ne sont jamais écrasés. L'installateur trouve les tests (.NET, Python, JavaScript), garde ceux qui passent, puis essaie le contrôle dans le vrai PowerShell. Tout doit afficher `OK`.
2. Dans VS Code : ouvrir la **racine** du projet et l'approuver.
3. Nouveau chat, en bas de la fenêtre : cible **Copilot** (pas Local), agent **Eco**, modèle **Haiku**.
   Si **Eco** n'apparaît pas, le dossier n'est pas approuvé : l'approuver, puis rouvrir le chat.
   *Vous venez de la v8 ?* Pour chaque serveur MCP : `python .github/eco/mcp_econome.py brancher NOM --outils outil1,outil2`, puis supprimer `.github/agents/mcp-*.agent.md`.
4. Taper `/carte-projet` une fois et relire la carte (30 lignes).

## Au quotidien

| Situation | Choix |
|---|---|
| Presque tout, ou plusieurs langages à la fois | agent **Eco**, modèle **Haiku** |
| Un seul domaine | l'agent spécialisé (tableau suivant), modèle **Haiku** |
| Architecture, plusieurs parties ou langages, erreur qui a résisté à un essai | agent **Expert** (Sonnet, sinon Opus) |
| Gros changement à faire relire | un **nouveau chat** avec l'agent **Verifier**, en collant la demande d'origine |
| Demande qui revient souvent | `/automatiser` : elle devient un script, sans crédits |

- **Enchaîner les petites demandes liées dans la même conversation.** En ouvrir une nouvelle quand le sujet change, ou vers 50 000 tokens : chaque ouverture repaie le début au prix fort, mais une longue conversation renvoie tout l'historique. Haiku coûte 5 fois plus cher au-delà de 100 000 tokens.
- Pour une demande ambiguë, donner un exemple de résultat attendu. Une seule précision évite de tout refaire.
- Choix automatique du modèle (expérimental) : activer `chat.copilot.modelRouter.enabled`, puis modèle > **Routers** > **Eco**.

## Les agents spécialisés

| Agent | Pour |
|---|---|
| **DotNet** | C#, ASP.NET Core, EF Core, xUnit |
| **Python** | Flask, SQLAlchemy, pytest |
| **Web** | HTML, CSS, JavaScript, appels à l'API |
| **Azure** | Ressources, Bicep ou Terraform, pipelines, paramètres |
| **Donnees** | Gros journaux, CSV, Excel : un script lit le fichier, jamais le modèle |
| **Tests** | Tests manquants, en échec ou instables |
| **Docs** | Markdown : écrire, raccourcir, trouver ce qui est périmé |
| **GitHub** | Tickets, pull requests, pipelines |
| **Expert**, **Verifier** | Problème difficile ; relecture indépendante |

Pourquoi pas un seul agent qui sait tout ? Ses consignes et ses outils seraient envoyés à chaque appel. Pourquoi pas cinquante ? On ne saurait plus lequel choisir. Pour un besoin de plus, copier un fichier de `.github/agents`, garder moins de 15 lignes et le minimum d'outils.

Catalogues sérieux où piocher, un élément à la fois : `dotnet/skills` (équipe .NET), `microsoft/skills` (Azure), `github/awesome-copilot` (communauté). Lire avant d'installer : chaque ajout s'envoie aussi.

## Ce que fait le kit

| Pièce | Effet |
|---|---|
| Agent **Eco** | Liste d'outils courte : 14 au lieu de 95. Crédits divisés par presque deux dans nos essais (`RESULTATS.md`) |
| Consignes et carte du projet | Le modèle cherche moins et corrige partout où la même erreur existe |
| Serveurs MCP au terminal (`MCP.md`) | Aucun outil MCP au catalogue, réponses raccourcies |
| Contrôle final (`.github/eco`) | Lance les tests des parties modifiées, une fois, quand l'agent dit avoir fini. Vaut aussi pour les YAML, les JSON et les documents d'un dossier qui a un test. S'ils échouent, l'agent corrige. Aucun token s'ils passent |
| Alerte de conversation longue | Une fois, à 50 000 tokens |

**Vous utilisez des serveurs MCP ? Lire `MCP.md`** (les dépôts comparés sont dans `DEPOTS.md`). À faire aussi : dans **Configure Tools**, décocher ce qui ne sert pas (navigateur, notebooks, GitHub, automatisations). Cela aide tous les agents.

## Mesurer

`python sessions.py --jours 7` (ou `--outils` pour voir quels outils bavardent) lit sur votre PC les vrais crédits de chaque conversation. `diagnostic.py` dit pourquoi elles coûtent. `credits.py` lit le rapport d'usage GitHub de l'équipe, relectures automatiques comprises.

## Régler (`.github/eco/config.json`)

- `tests` : `[{"paths": ["src/Api"], "command": "dotnet test ..."}]`. Seules les parties touchées sont testées. `test_command` couvre le reste.
- `tests_to_fix` : tests qui échouaient déjà à l'installation.
- `test_timeout_seconds` : 270 au plus. `long_chat_tokens` : 0 = jamais d'alerte.

## Limites

- Le kit ne bloque aucune commande : faire un commit avant chaque tâche.
- En mode Local ou Ask, ou dans un dossier non approuvé, le contrôle final ne tourne pas et rien ne le signale.
- Si vous modifiez du code pendant que l'agent travaille, ses tests portent aussi sur vos changements.

Désactiver : supprimer `.github/hooks/eco.json`. Le reste n'est que du texte. Prix : `MODELES.md`. Essais : `RESULTATS.md`.
