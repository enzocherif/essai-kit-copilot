# Notice

**But : le même travail avec Copilot, pour moins de crédits.** Vous choisissez un agent dans la liste du chat, le reste est automatique.

## Installer (5 minutes)

Il faut Git, Python 3.9 ou plus, et VS Code avec Copilot.

Toutes les commandes se tapent dans ce dossier, `kit`, une fois le dépôt téléchargé.

**1. Mesurer avant**, pour pouvoir comparer après :

```
python diagnostic.py --jours 30
```

**2. Installer** dans votre projet. CHEMIN_DU_PROJET est la racine d'un dépôt Git :

```
python installer.py CHEMIN_DU_PROJET
```

Vers la fin, vous devez lire « Installe : version 15.0 ».

**Pour vous seul, dans un projet d'équipe** : ajouter `--perso`. Les fichiers restent sur votre PC et n'iront pas dans vos commits. L'installation essaie vos tests, ce qui peut durer longtemps sur un gros projet : `--sans-tests` l'évite.

L'installation finit par **ce que Copilot pourra faire sur ce PC**, et ce qu'il faudrait installer pour le reste. Tout y est facultatif. Pour le revoir : `python .github/eco/guide.py pc`.

**La dernière ligne importante est « CONTROLE FINAL ».** Si elle dit INACTIF, ou si vous lisez « Tests automatiques : DESACTIVES », vos tests n'ont pas été trouvés. Mettre leur commande dans `test_command`, dans `.github/eco/config.json` du projet. Sans elle, rien n'est contrôlé à la fin.

**3. Dans VS Code** : ouvrir la **racine** du projet et l'approuver. Nouveau chat, puis en bas de la fenêtre : cible **Copilot** (pas Local), agent **Eco**. Le modèle doit passer tout seul à **Haiku**, même si vous étiez en « Auto » ou en « Copilot Fusion » : vérifier son nom sous la zone de texte. Sinon, le choisir à la main. Si la liste des modèles propose une taille de contexte et un effort de réflexion, choisir **100K** et **bas** (Low).

**4. Taper `/carte-projet`** une fois. Copilot écrit une carte de 30 lignes de votre projet. La relire : elle évite de chercher à chaque demande.

> **Ce que l'installateur touche.** Il ajoute des fichiers dans `.github`, et un bloc bien délimité à la fin de vos consignes si vous en avez déjà. Il n'écrase rien. Il ajoute aussi une ligne dans vos réglages Copilot (`.copilot/settings.json`), pour ne jamais payer Haiku cinq fois plus cher. Cette ligne vaut pour tous vos projets. Le dossier `.github` peut être partagé avec l'équipe par Git.

## Utiliser

| Situation | Choix dans le chat |
|---|---|
| Presque tout | agent **Eco** (Haiku) |
| Haiku s'est trompé deux fois sur le même point | un **nouveau chat** avec **Expert**. Ne pas changer de modèle au milieu d'un chat : tout est relu au prix fort |
| Vous tranchez un choix pour la suite | le dire, tout simplement. Copilot le note sous `# Decisions`, dans `.github/copilot-instructions.md`. S'il oublie : « note-le » |
| Savoir où partent vos crédits | `python bilan.py` dans ce dossier, sans aucun crédit |
| Travail répété sur un site web | **Eco**, plutôt qu'un navigateur piloté par un serveur MCP : −66 % de crédits sur quatre longues tâches (de −28 à −76 %). Relire ce qu'il a créé : dans un essai sur quatre, il avait fait des doublons. Corrigé depuis, pas remesuré |
| Écrire une grosse fonction dans un gros projet | **Eco** convient, mais n'en attendez pas d'économie : aucune dans nos essais |
| Architecture, plusieurs langages, erreur qui résiste | agent **Expert** (Sonnet) |
| Gros journal, CSV, JSON, Excel | agent **Donnees** : un script lit le fichier, pas le modèle. Ou, sans aucun crédit : `python .github/eco/apercu.py FICHIER`, avec `--sans-valeurs` si le contenu est confidentiel |
| Relire un document Markdown | **Eco**. Ou, sans aucun crédit : `python .github/eco/relire.py FICHIER.md` |
| Faire relire un gros changement | un **nouveau chat**, agent **Verifier**, avec la demande d'origine |
| Serveur MCP (tickets, wiki, pipelines) | **Eco**, après l'avoir [branché en une commande](MCP.md) |
| Demande qui revient souvent | `/automatiser` : elle devient un script, sans crédits |

### Documents, parseurs et pipelines

| Pour | Préparer une fois | Ensuite, demander à Copilot, ou taper |
|---|---|---|
| Comparer deux versions d'une spécification | Pour les PDF : `python -m pip install pdfplumber` | `python .github/eco/documents.py preparer DOSSIER`, puis `comparer DOSSIER A B` |
| Modifier un parseur sans casser les anciens projets | **Avant** le changement : `python .github/eco/temoin.py noter --nom ANCIEN --commande "... {entree} {sortie}" --entrees "journaux/*"` | `python .github/eco/temoin.py comparer`. À mettre aussi dans `test_command` : le contrôle final le lancera |
| Attendre un pipeline | L'accès à votre service (ci-dessous) | `python .github/eco/attendre_ci.py` |

**L'accès au service de pipelines.** Un jeton en lecture seule suffit. Il reste sur votre PC, jamais dans le projet ni dans le chat. Pour essayer : `python .github/eco/attendre_ci.py --verifier`.

| Service | Ce qu'il faut |
|---|---|
| **GitLab** | Un jeton `read_api` dans la variable `GITLAB_TOKEN` |
| **GitHub** | Le programme `gh`, puis `gh auth login`. Ou un jeton dans `GITHUB_TOKEN` |
| **Azure DevOps** | Le programme `az`, puis `az login`. Ou un jeton « Build, lecture » dans `AZURE_DEVOPS_EXT_PAT` |
| **Jenkins** | `JENKINS_URL`, `JENKINS_USER` et `JENKINS_TOKEN`, et le nom du travail dans `config.json` |

**Serveur de votre entreprise ?** Le nommer une fois sur votre PC : `GITLAB_HOST=gitlab.exemple.com`, `GH_HOST=...` (avec `GH_ENTERPRISE_TOKEN` si `gh` n'est pas connecté) ou `AZURE_DEVOPS_URL=https://...`. Sans cela, le jeton n'est pas envoyé : l'adresse d'un dépôt ne prouve rien.

Le service est reconnu tout seul d'après l'adresse du dépôt. Si le code est ailleurs que les pipelines, l'écrire dans `.github/eco/config.json` : `"ci": {"service": "jenkins", "project": "DOSSIER/TRAVAIL"}` (pour Azure : `ORGANISATION/PROJET`).

### Les tests reconnus

C#, Python, JavaScript et TypeScript, Java et Kotlin (Maven, Gradle), C et C++ (CMake), Go, Rust, PHP, Ruby, Swift, Dart et Flutter, ou un `Makefile` avec une cible `test`. Pour tout autre langage : écrire la commande dans `test_command`.

**Se donner une limite.** Dans Copilot en ligne de commande, `/limits set max-ai-credits 60` arrête l'agent à environ 60 crédits (30 au moins). C'est le moyen le plus sûr contre un agent qui tourne en rond. `/chronicle cost-tips` donne aussi des conseils tirés de votre propre usage.

<details>
<summary>Les agents par domaine (facultatifs)</summary>

Même coût qu'Eco, avec quelques conseils en plus. Dans nos essais, **Python** n'a pas fait mieux qu'Eco ; les autres n'ont pas encore été comparés.

| Agent | Pour |
|---|---|
| **DotNet** | C#, ASP.NET Core, EF Core, xUnit |
| **Python** | Flask, SQLAlchemy, pytest |
| **Web** | HTML, CSS, JavaScript |
| **Azure** | Bicep ou Terraform, pipelines, paramètres |
| **Tests** | Tests manquants, en échec ou instables |
| **Docs** | Markdown : écrire, raccourcir, trouver ce qui est périmé |
| **GitHub** | Tickets, pull requests, pipelines |

Pour en créer un : copier un fichier de `.github/agents`, garder moins de 15 lignes et le minimum d'outils.

</details>

## Ce que la boîte à outils fait pour vous

| Pièce | Effet |
|---|---|
| Liste d'outils courte | 11 outils envoyés au modèle dans nos essais, au lieu de 25 à 168 dans VS Code |
| Serveurs MCP au terminal | Aucun outil MCP dans la liste, et des réponses raccourcies. Le texte complet reste sept jours sur votre PC |
| Règles et carte du projet | Le modèle cherche moins. Il est invité à corriger partout où la même erreur existe |
| Relecture sans IA | Un programme trouve les liens cassés, mots en double et restes de brouillon d'un document Markdown. Le modèle ne relit que le reste |
| Spécifications sans IA | `documents.py` convertit Word, Excel et PDF, puis cherche et compare, par document ou par dossier entier |
| Témoins | `temoin.py` rejoue vos anciens fichiers et ne montre que les résultats qui changent |
| Aperçu sans IA | `apercu.py` résume un gros fichier : colonnes, messages fréquents, anomalies avec leur ligne |
| Attente sans crédit | `attendre_ci.py` attend le pipeline (GitLab, GitHub, Azure DevOps, Jenkins) et ne montre que les échecs |
| Guide du PC | `guide.py` donne à Copilot les commandes adaptées aux programmes de votre PC |
| Contrôle final | Lance vos tests une fois, quand l'agent dit avoir fini. S'ils échouent, l'agent corrige. S'ils passent, aucun crédit |
| Alerte de longueur | À 50 000 tokens, puis à 90 000 : la conversation devient chère |
| Fenêtre au tarif normal | En ligne de commande, Copilot résume la conversation avant 100 000 tokens, où Haiku devient cinq fois plus cher |

## Vérifier, mettre à jour, retirer

| Commande | Effet |
|---|---|
| `python installer.py PROJET --check` | Contrôle tout, avec quoi faire pour chaque problème |
| `python installer.py PROJET` | Met à jour. Vos fichiers modifiés ou supprimés restent comme vous les avez laissés |
| `python installer.py PROJET --desinstaller` | Retire tout. Ajouter `--dry-run` pour voir sans rien faire |
| `python sessions.py --jours 7` | Les crédits de chaque conversation |

## Ça ne marche pas

| Ce que vous voyez | Quoi faire |
|---|---|
| **Eco n'est pas dans la liste** | Le dossier n'est pas approuvé, ou ce n'est pas la racine du projet. L'approuver, puis rouvrir le chat |
| Les tests ne se lancent pas à la fin | Le chat est en mode Local ou Ask : choisir la cible **Copilot**. Puis `--check` |
| « Tests automatiques : DESACTIVES » | Aucun test trouvé. Écrire la commande dans `.github/eco/config.json`, ligne `test_command` |
| Des tests longs bloquent la fin | Donner un groupe de tests par dossier (ci-dessous) |
| `python` n'est pas reconnu | Essayer `py -3` à la place de `python` |
| Un fichier `.eco-new` est apparu | Vous aviez modifié ce fichier : la nouvelle version est posée à côté. Comparer, puis supprimer le `.eco-new` |
| Un serveur MCP demande une connexion | Voir « Autres situations » dans [MCP.md](MCP.md) |
| Un autre modèle que le vôtre répond | Il n'est pas ouvert à votre compte : demander à l'administrateur |

## Régler

Dans `.github/eco/config.json` :

- `test_command` : la commande lancée à la fin.
- `tests` : une commande par dossier, `[{"paths": ["src/Api"], "command": "dotnet test ..."}]`. Seuls les dossiers modifiés sont testés.
- `ci` : le service de pipelines, s'il n'est pas reconnu (voir plus haut).
- `test_timeout_seconds` : 270 au plus.
- `long_chat_tokens` : 0 pour ne jamais être prévenu.

**Résumer la conversation encore plus tôt** (Copilot en ligne de commande) : `setx COPILOT_BACKGROUND_COMPACTION_THRESHOLD 0.4`, puis rouvrir le terminal. Dans nos essais, une conversation de 28 demandes coûte environ un cinquième de moins. Ne pas descendre plus bas : avec beaucoup d'outils branchés, Copilot résume alors sans arrêt. Pour revenir en arrière : `reg delete HKCU\Environment /v COPILOT_BACKGROUND_COMPACTION_THRESHOLD`.

## Limites

- Elle ne bloque aucune commande : faire un commit avant chaque tâche.
- En mode Local ou Ask, le contrôle final ne tourne pas, et rien ne le signale.
- Si vous modifiez du code pendant que l'agent travaille, ses tests portent aussi sur vos changements.
- Le diagnostic lit des fichiers de Copilot non documentés : une mise à jour peut le casser.

**Pour aller plus loin** : [réduire la facture](FACTURE.md), [serveurs MCP](MCP.md), [changements par version](VERSIONS.md), [l'étude](https://github.com/enzocherif/essai-kit-copilot/blob/main/ETUDE.md).
