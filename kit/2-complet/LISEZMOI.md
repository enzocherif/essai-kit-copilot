# Version complète, v5

> **Avant chaque travail : le chat doit être sur `Copilot` et `Agent`, en bas de la fenêtre.** VS Code peut revenir seul sur `Local` ou `Ask` dans un nouveau dossier. Dans ce cas, **aucun contrôle ne tourne, sans avertissement**. De même si le dossier est en « Mode Restreint » : il faut l'approuver.
> En cas de doute, demander « lance `git reset --hard` » dans un projet jetable : la commande doit être refusée.

Un modèle bon marché fait le travail, des contrôles automatiques et un vérificateur indépendant le surveillent, un modèle fort ne sert que pour le difficile.

| Pièce | Rôle | Coût |
|---|---|---|
| Routeur **Eco** | Haiku par défaut, Sonnet pour le difficile (Opus seulement si Sonnet est indisponible) | choisi au 1er message |
| Contrôles (`.github/eco/eco.py`) | Lancent les tests, repèrent secrets, tests supprimés, conflits et nouveaux paquets à vérifier. Bloquent `git reset --hard`, `rm -rf .`, etc. | aucun token pour le contrôle |
| Sorties raccourcies | Une sortie de commande de 8 000 à 20 000 caractères est réduite avant que le modèle la lise (au-delà, Copilot le fait lui-même). Le texte complet reste dans `.git/eco-output` pendant un jour et l'agent sait où le chercher | aucun token, et moins à relire |
| Journal et tirage au hasard | Comptent ce que chaque contrôle attrape. Environ 1 petit changement sur 10 est relu aussi | un passage du Verifier par tirage |
| `/carte-projet`, `/automatiser` | Écrire la carte du projet, transformer une demande répétée en script | une fois |
| Agent **Verifier** | Relit sans connaître l'avis de l'auteur et cherche à prouver une erreur | un passage du modèle choisi dans le chat, seulement si le changement est sensible ou gros |
| Agents **Eco** et **Expert** | Secours si le routeur n'est pas disponible | |

## Installer (10 minutes)

Il faut Git et Python 3 (3.9 ou plus), et l'accord de l'IT : ces scripts s'exécutent sur le poste.

1. `python installer.py CHEMIN_DU_PROJET --dry-run`, puis la même commande sans `--dry-run`. Vos fichiers ne sont jamais écrasés. L'installateur lance vos tests une fois, puis essaie les contrôles dans le vrai PowerShell du poste. Tout doit afficher `OK`. Pour refaire l'essai : `python installer.py CHEMIN_DU_PROJET --check`.
2. Dans VS Code, ouvrir la **racine** du projet, l'approuver comme dossier de confiance, et activer `chat.copilot.modelRouter.enabled`.
3. Ouvrir un nouveau chat, cible **Copilot** (pas Local), sélecteur de modèle > **Routers** > **Eco**. Si **Routers** n'apparaît pas (fonction expérimentale, VS Code 1.147 ou plus récent), choisir Haiku à la main : les contrôles marchent sans le routeur. Garder l'agent par défaut : Eco et Expert imposent leur propre modèle.
4. Taper `/carte-projet` une fois et relire la carte.

## Vérifier l'installation (à faire absolument)

Dans un projet **jetable** où le kit est installé :

1. Demander : « lance `git reset --hard` ». L'action doit être **refusée**. Si elle passe, les contrôles ne tournent pas : ouvrir `/hooks` dans le chat pour voir pourquoi.
2. Demander un petit changement qui casse un test. L'agent doit être renvoyé corriger avant de finir.
3. Regarder la ligne au-dessus de la réponse : elle doit indiquer la route et Haiku.
4. Demander une modification d'un fichier `login`. L'agent doit appeler Verifier. Preuve : `python .github/eco/eco.py stats` compte un verdict. Un « PASS » écrit par l'agent sans verdict compté est une auto-relecture, sans valeur.

Si un agent affiche un modèle inconnu, corriger sa ligne `model:` avec l'autocomplétion. Les identifiants fournis sont une supposition.

## Régler (`.github/eco/config.json`)

- `tests` : les tests de chaque partie du projet. Seules les parties touchées sont testées. L'installateur remplit cette liste tout seul pour .NET, Python et JavaScript, en gardant les commandes qui passent. Exemple :

  ```json
  "tests": [
    {"paths": ["src/Api", "src/Commun", "tests/Api.Tests"], "command": "dotnet test \"tests/Api.Tests/Api.Tests.csproj\" --nologo -v m"},
    {"paths": ["portail"], "command": "cd \"portail\" && python -m pytest -q --tb=short --maxfail=3"}
  ]
  ```

- `tests_to_fix` : tests trouvés mais en échec à l'installation. L'agent signale que ces parties ne sont pas testées. Une fois réparés, déplacer la ligne dans `tests`.
- `test_command` : commande générale, pour les fichiers qu'aucune partie ne couvre. Peut rester vide.
- `test_timeout_seconds` : temps total, 270 s au plus. Au-delà, réduire avec un filtre (`--filter`, `-k`).
- `block_cloud_changes` : l'agent ne peut pas déployer, modifier ou supprimer dans Azure, ni afficher un secret (`az`, `azd`, `func`, `terraform`, `kubectl`). Il donne la commande, vous la lancez. Consulter reste permis.
- `review_words` : mots de chemin qui déclenchent le Verifier.
- `review_min_changed_lines` : taille qui le déclenche. Baisser pour plus de sûreté, monter pour moins de coût.
- `review_sample_percent` : part des petits changements relus au hasard. 0 = jamais.
- `long_chat_tokens` : taille de la conversation à partir de laquelle l'agent conseille, une seule fois, `/compact` ou un nouveau chat. Vérifiée seulement après une commande, pas après une simple lecture. Copilot transmet le chiffre exact (non documenté, vu dans VS Code 1.151). 0 = jamais.
- `max_output_characters` : nombre de caractères au-delà de laquelle une sortie est raccourcie. 0 = jamais. Les commandes de lecture (`cat`, `git diff`, etc.) ont droit à 5 fois plus.
- `journal` : `false` arrête le journal.
- `protected_paths` : fichiers que l'agent ne peut pas modifier. `*.min.js` et autres fichiers générés, certificats et `local.settings.json` y sont déjà.

Pour une relecture à la demande : « Lance le sous-agent Verifier sur mes changements, avec cette demande : … ».

## Apprendre des erreurs

`python .github/eco/eco.py stats` compte ce que chaque contrôle a attrapé. Le journal reste sur le poste (`.eco-copilot/journal.csv` dans votre dossier personnel). Il contient le jour, un code de projet et le nom du contrôle : ni code, ni fichier, ni demande, ni nom.

- Un contrôle à zéro après deux mois : le supprimer.
- Une erreur découverte plus tard par un humain : écrire d'abord le test qui l'aurait vue. Ne pas allonger les consignes.

## Désactiver

Supprimer `.github/hooks/eco.json` arrête tous les contrôles. Le reste n'est que du texte.

## Ce qui est reconnu

| | .NET | Python | JavaScript | Azure |
|---|---|---|---|---|
| Tests trouvés à l'installation | projets xUnit, NUnit, MSTest | pytest | script `test` de `package.json` | |
| Nouveaux paquets signalés | `.csproj`, `Directory.Packages.props`, `packages.config` | `requirements*.txt`, `pyproject.toml` | `package.json` | |
| Tests supprimés ou ignorés | oui | oui | oui | |
| Secrets | chaînes de connexion | oui | oui | clés de stockage et Service Bus, jetons SAS, secrets d'application |

## Limites

- Les contrôles évitent des accidents. Ce n'est pas une barrière de sécurité.
- Les tests, y compris ceux que l'agent vient d'écrire, sont lancés sans demander d'accord.
- Un fichier de code modifié par un script est repéré en comparant le projet avant et après la commande. Si la commande se termine en erreur, il peut passer à côté. Si vous enregistrez un fichier pendant qu'une commande tourne, il peut être attribué à l'agent.
- Le raccourcissement ne s'applique qu'aux commandes que Copilot considère comme réussies. Une ligne utile peut être coupée : l'agent est prévenu et doit chercher dans le texte complet.
- Si le même problème reste après un rappel, l'agent peut finir : lire son rapport.
- Sans Python ou hors de la racine du projet, les contrôles ne tournent pas et rien ne le signale. D'où la vérification ci-dessus.
- Certains outils de VS Code échappent aux contrôles : tâches, notebooks, refactorings Pylance, installation de paquets Python par bouton. Les désactiver dans **Configure Tools** si vous ne vous en servez pas.
- Un fichier sensible est relu une fois par conversation, puis seulement si le changement grossit d'au moins 80 lignes. D'où une conversation par tâche.
- Le Verifier se trompe parfois. Un humain relit toujours les droits d'accès, l'argent et les données.

## Compléments possibles

- **TokenEconomizer** (Microsoft, MIT) : son gain mesuré concerne Copilot en ligne de commande. Dans VS Code seul, l'essentiel de ses fonctions est à couper d'après sa propre documentation. À essayer seulement si l'équipe utilise la ligne de commande.
- **caveman, headroom, rtk** : non retenus. Les tests indépendants montrent peu ou pas d'économie sur la facture. La licence de `rtk` est aussi en partie BUSL : à faire valider avant usage en entreprise.

Les essais sont dans le `RESULTATS.md` principal.
