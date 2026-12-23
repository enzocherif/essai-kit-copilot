# Kit Copilot économe, v6

But : moins de tokens, un modèle rapide par défaut, un modèle fort pour le complexe. Rien ne ralentit Copilot pendant qu'il travaille.

## Installer (5 minutes)

Il faut Git et Python 3.9 ou plus.

1. `python installer.py CHEMIN_DU_PROJET`. Vos fichiers ne sont jamais écrasés. L'installateur trouve les tests (.NET, Python, JavaScript), garde ceux qui passent, puis essaie le contrôle dans le vrai PowerShell. Tout doit afficher `OK`.
2. Dans VS Code : ouvrir la **racine** du projet et l'approuver.
3. Nouveau chat, en bas de la fenêtre : cible **Copilot** (pas Local), agent **Eco**, modèle **Haiku**.
   Si **Eco** n'apparaît pas, le dossier n'est pas approuvé : l'approuver, puis rouvrir le chat.
4. Taper `/carte-projet` une fois et relire la carte (30 lignes).

## Au quotidien

| Situation | Choix |
|---|---|
| Presque tout | agent **Eco**, modèle **Haiku** |
| Architecture, plusieurs parties ou langages, erreur qui a résisté à un essai | agent **Expert** (Sonnet, sinon Opus) |
| Gros changement à faire relire | « Lance le sous-agent Verifier avec cette demande : … » |
| Demande qui revient souvent | `/automatiser` : elle devient un script, sans crédits |

- **Une conversation par tâche** : chaque message renvoie tout l'historique, et Haiku coûte 5 fois plus cher au-delà de 100 000 tokens.
- Pour une demande ambiguë, donner un exemple de résultat attendu. Une seule précision évite de tout refaire.
- Choix automatique du modèle (expérimental) : activer `chat.copilot.modelRouter.enabled`, puis modèle > **Routers** > **Eco**.

## Ce que fait le kit

| Pièce | Effet |
|---|---|
| Agent **Eco** | Liste d'outils courte : 14 au lieu de 95. Crédits divisés par presque deux dans nos essais (`RESULTATS.md`) |
| Consignes et carte du projet | Le modèle cherche moins et corrige partout où la même erreur existe |
| Contrôle final (`.github/eco`) | Lance les tests des parties modifiées, une fois, quand l'agent dit avoir fini. S'ils échouent, l'agent corrige. Aucun token s'ils passent |
| Alerte de conversation longue | Une fois, à 80 000 tokens |

À faire aussi : dans **Configure Tools**, décocher ce qui ne sert pas (navigateur, notebooks, GitHub, automatisations). Cela aide tous les agents.

## Mesurer

`python sessions.py --jours 7` lit sur votre PC les vrais crédits de chaque conversation. Le lancer **avant** d'installer donne le point de comparaison. `credits.py` lit le rapport d'usage GitHub de l'équipe.

## Régler (`.github/eco/config.json`)

- `tests` : `[{"paths": ["src/Api"], "command": "dotnet test ..."}]`. Seules les parties touchées sont testées. `test_command` couvre le reste.
- `tests_to_fix` : tests qui échouaient déjà à l'installation.
- `test_timeout_seconds` : 270 au plus. `long_chat_tokens` : 0 = jamais d'alerte.

## Limites

- Le kit ne bloque aucune commande : faire un commit avant chaque tâche.
- En mode Local ou Ask, ou dans un dossier non approuvé, le contrôle final ne tourne pas et rien ne le signale.
- Si vous modifiez du code pendant que l'agent travaille, ses tests portent aussi sur vos changements.

Désactiver : supprimer `.github/hooks/eco.json`. Le reste n'est que du texte. Prix : `MODELES.md`. Essais : `RESULTATS.md`.
