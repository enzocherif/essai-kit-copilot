# Protocole de l'étude

> **En révision depuis le 28 décembre 2026, avant tout essai.** Les demandes prévues ici sont trop courtes par rapport à un vrai travail. Un plan avec des tâches longues va remplacer une partie de celles-ci. Aucun essai ne partira avant.

**La question : avec la boîte à outils, Copilot coûte-t-il moins, sans répondre moins bien ?**

Uniquement de vrais modèles, dans le vrai Copilot, avec un vrai compte payant. Questions, critères et calculs sont fixés **avant** les essais : la date de publication de cette page fait foi. Tout écart sera signalé dans les résultats.

```mermaid
flowchart LR
    A["<b>1. Un cas</b><br>une demande,<br>valeurs tirées au sort"] --> B["<b>2. Des projets jumeaux</b><br>même code, même question,<br>ordre tiré au sort"]
    B --> C["Copilot seul"]
    B --> D["Copilot avec<br>la boîte à outils"]
    C --> E["<b>3. Un programme</b><br>relève les crédits et<br>vérifie la réponse"]
    D --> E
```

## Les cinq questions

| | Question | Comparaison | Modèles | Cas |
|---|---|---|---|---|
| **1** | **Est-ce que ça coûte moins ?** | sans, puis avec | Haiku 5.5, GPT-6 Luna, Sonnet 5.5 | 120 + 80 + 60 |
| **2** | **Les réponses restent-elles aussi justes ?** | sans, puis avec | les trois ensemble | 260 |
| 3 | Quelle pièce fait gagner ? | complète, puis moins une pièce | Haiku | 30 à 120 par pièce |
| 4 | Peut-on faire moins réfléchir le modèle ? | réflexion normale, puis basse | Haiku | 120 |
| 5 | Et dans une longue conversation ? | 28 messages de suite | Haiku, Sonnet | 5 (3 pour Copilot seul) et 1 |

Les questions 1 et 2 décident. Les autres expliquent : elles sont **exploratoires**, avec trop peu de cas pour trancher.

## Quand dira-t-on que c'est prouvé ?

- **Moins cher** : pour chaque modèle, toute la fourchette d'incertitude à 95 % est sous zéro.
- **Aussi juste** : la boîte à outils gâte moins de 5 % des demandes, même en prenant le haut de la fourchette. Une demande est « gâtée » quand Copilot seul réussit et que la boîte à outils échoue. Celles qu'elle sauve ne compensent pas : le calcul lui est défavorable.

- **Pas de verdict** s'il manque plus d'un cas sur cinq, ou s'il reste moins de quinze types de demandes.

La seconde règle est sévère : elle passe avec 6 demandes gâtées sur 260, pas avec 7. Si la boîte à outils en gâtait vraiment 2 %, l'essai aurait une chance sur quatre de ne pas le montrer.

D'après nos premières mesures, l'essai a presque toutes les chances de conclure sur l'ensemble des demandes. **Pas pour Haiku sur du code seul** : l'effet attendu y est petit et change beaucoup d'une demande à l'autre. Ce chiffre sera donné, sans verdict.

Un critère non rempli sera écrit tel quel, en haut de la page.

## Ce qui est comparé

| Nom | Réglage |
|---|---|
| `sans` | Copilot tel qu'il est livré, agent par défaut. Pour les demandes sur des tickets, un wiki ou un pipeline, les serveurs nécessaires sont branchés, et eux seuls |
| `avec` | La boîte à outils installée par son installateur, avec l'agent conseillé pour la demande |
| `sans-bas`, `avec-bas` | Les mêmes, avec l'option de réflexion basse |
| `moins-liste` | Sans la liste d'outils courte : l'agent garde tous les outils de Copilot |
| `moins-regles` | Sans les consignes |
| `moins-controle` | Sans les tests lancés à la fin (demandes qui modifient un fichier) |
| `moins-filtre` | Les serveurs branchés directement, avec tout leur catalogue (demandes qui lisent un serveur) |
| `sans-fenetre` | Copilot seul, limité à 100 000 tokens : ce que chacun peut régler soi-même |
| `avec-resume` | La boîte à outils, avec un résumé de la conversation plus tôt |

## Les demandes

Vingt types : dix modifient du code ou un document, cinq portent sur des fichiers, cinq sur des serveurs. Le projet contient une vraie application .NET ([eShop](https://github.com/dotnet/eShop), 22 Mo), un petit projet Python et web, et un journal de 40 000 lignes. Les tickets, le wiki et les pipelines sont de vrais serveurs MCP, avec des données inventées et un catalogue de 22 à 46 outils.

- **Un cas** : un type et un numéro. Le numéro tire au sort les valeurs, les noms, la taille des fichiers. La bonne réponse est donc connue d'avance.
- **Des cas neufs** : les numéros prévus ici n'ont servi à aucun essai précédent. La mise au point du programme a utilisé les numéros 9001 à 9005, qui ne comptent pas.
- **Une réponse juste** : toutes les valeurs attendues, aucune en trop, et un code qui passe des tests que Copilot n'a pas pu modifier. Un programme décide, jamais une personne ni une IA. Il juge le dernier message de Copilot, et les fichiers.
- **Deux demandes imposent la forme de la fin** (« Termine par une ligne… ») : relire un document, compter dans un journal. Sinon, citer toutes les sections suffirait à avoir juste.
- **Une longue conversation** : 24 demandes, et 4 questions du type « quelle était ta réponse tout à l'heure ? ».

## Le déroulement

- Copilot en ligne de commande 1.0.129, sur des machines Windows neuves louées par GitHub.
- Chaque demande part dans une conversation neuve, sans historique ni réglage hérité.
- **Un départ en deux temps** : une première machine (`haiku-1001`), puis un [contrôle automatique](etude/verifier.py), puis les autres. Il vérifie que les réglages sont appliqués et les crédits relevés. Il ne compare jamais les prix ni les réponses avec et sans la boîte à outils. S'il échoue, la suite n'est pas lancée.
- L'ordre des cas, et l'ordre des réglages dans chaque cas, sont tirés au sort.
- Les crédits sont ceux que Copilot enregistre pour chaque appel.
- **Budget** : les 1 500 crédits d'un mois de Copilot Pro. Chaque machine s'arrête dès que son plafond est atteint. Dépense attendue : environ 1 400 crédits.
- La liste exacte des machines, des numéros et des plafonds : [`etude/plan.json`](etude/plan.json).

| Ce qui peut arriver | Ce qui est fait |
|---|---|
| Copilot tombe en panne | Le cas est refait une fois, trois minutes plus tard. Deux pannes : il est écarté, et compté dans les résultats |
| Plus de 15 minutes sur une demande | Réponse fausse. Les crédits dépensés comptent |
| Plus de crédits | Arrêt. Seuls les cas faits dans les deux réglages sont comparés |
| Une erreur dans le programme qui vérifie | Corrigée pour tous les réglages, tous les cas revus, et la correction publiée |

Aucun autre cas n'est retiré. Aucun essai n'est ajouté après avoir vu les résultats.

## Les calculs

Le programme [`etude/analyse.py`](etude/analyse.py) est écrit et publié avant les essais.

- **Écart de coût** : total des crédits avec, divisé par le total sans, sur les mêmes cas.
- **Intervalle à 95 %** : 10 000 tirages au sort des types de demandes, puis des cas dans chaque type. Il dit ce qui se passerait avec d'autres demandes du même genre.
- **Demandes gâtées** : borne haute exacte de Clopper-Pearson, à 97,5 %.
- **Longues conversations** : chaque total est donné, sans intervalle. Cinq conversations ne suffisent pas.
- **Quatre vérifications** : le même calcul si rien n'était déjà en mémoire chez le fournisseur ; sans la relecture de document ; la moyenne géométrique, moins sensible aux cas très chers ; l'effet de passer en premier ou en second.

## Répété et relu avant les essais

Tout a été répété à blanc sur les 17 machines, sans appeler Copilot : les 1 650 demandes se préparent, et aucune n'est comptée juste quand rien n'est fait.

Un agent d'IA séparé, qui n'avait pas écrit l'étude, a relu ce protocole et essayé de casser le programme avant sa publication. Il a trouvé douze défauts sérieux : des réponses fausses acceptées, un délai qui n'arrêtait pas Copilot sous Windows, un « prouvé » possible avec un seul cas. Ils sont corrigés, avec des tests.

## Limites connues d'avance

- Les demandes sont courtes et précises. Une longue tâche floue peut se comporter autrement.
- L'essai a lieu en ligne de commande. VS Code n'a ni les mêmes outils ni les mêmes réglages.
- Opus n'est pas testé : il n'est pas compris dans l'offre à 10 $.
- **Deux points favorisent la boîte à outils.** Elle lance d'elle-même les tests du projet à la fin, et ce sont eux qui servent à juger le code : c'est son rôle, et Copilot seul peut aussi les lancer. Et elle contient un programme de relecture écrit pour ce genre de document : le résultat est donc aussi donné sans cette demande.
- L'auteur de la boîte à outils est aussi celui de l'étude. D'où les règles fixées d'avance, le contrôle par programme, les données brutes publiées et la relecture par un agent d'IA séparé.

## Refaire l'étude

```
npm install -g @github/copilot
copilot login
python -m pip install pytest
python etude/banc.py --modele claude-haiku-5.5 --bras sans avec --demandes Journal PageWeb --graines 1 2 3 --max-credits 5
python etude/analyse.py resultats.jsonl
```
