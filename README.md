<h1 align="center">Boîte à outils Copilot économe</h1>

<p align="center"><b>Le même travail dans GitHub Copilot, avec un tiers à la moitié de crédits en moins dans nos essais.</b><br>
Agents courts, filtre MCP et diagnostic, pour VS Code sous Windows.</p>

<p align="center">
<a href="https://github.com/enzocherif/essai-kit-copilot/actions/workflows/essai.yml"><img alt="Tests Windows" src="https://github.com/enzocherif/essai-kit-copilot/actions/workflows/essai.yml/badge.svg"></a>
<img alt="Python 3.9 ou plus" src="https://img.shields.io/badge/python-3.9%2B-257de0">
<img alt="Aucune dépendance" src="https://img.shields.io/badge/d%C3%A9pendances-aucune-257de0">
</p>

<p align="center"><a href="#installer">Installer</a> · <a href="#les-résultats-dans-vs-code">Résultats</a> · <a href="#comment-ça-marche">Comment ça marche</a> · <a href="ETUDE.md">L'étude</a> · <a href="PLAN-DE-TEST.md">Plan de test</a> · <a href="mesures/STATISTIQUES.md">Statistiques</a> · <a href="simulation/FICHES.md">100 essais</a> · <a href="simulation/METIERS.md">15 métiers</a></p>

<picture>
<source media="(prefers-color-scheme: dark)" srcset="mesures/images/comparaison-sombre.svg">
<img alt="Crédits par demande, avec et sans la boîte à outils" src="mesures/images/comparaison-clair.svg" width="100%">
</picture>

## Le problème

À chaque appel, Copilot renvoie au modèle la liste de **tous** ses outils : jusqu'à 95, soit environ 30 000 tokens, même pour changer une ligne.

<picture>
<source media="(prefers-color-scheme: dark)" srcset="mesures/images/part-outils-sombre.svg">
<img alt="49 % des crédits paient la liste d'outils" src="mesures/images/part-outils-clair.svg" width="100%">
</picture>

<sub>Calculé par `diagnostic.py` sur 7 conversations d'essai avec Copilot normal.</sub>

## Installer

Il faut Git, Python 3.9 ou plus, et VS Code avec Copilot.

```
git clone https://github.com/enzocherif/essai-kit-copilot
cd essai-kit-copilot\kit
python diagnostic.py --jours 30
python installer.py CHEMIN_DU_PROJET
```

1. `diagnostic.py` montre où partent vos crédits **aujourd'hui**. Il ne coûte rien et n'envoie rien.
2. `installer.py` ajoute la boîte à outils au projet, sans écraser vos fichiers.
3. Dans VS Code : ouvrir le projet, l'approuver, nouveau chat, choisir l'agent **Eco**.

La suite est dans la [notice](kit/LISEZMOI.md). Au travail, commencer par [AU-TRAVAIL.md](kit/AU-TRAVAIL.md).

## Quel agent choisir ?

| Situation | Agent |
|---|---|
| Presque tout | **Eco** |
| Architecture, ou erreur qui résiste | **Expert**, avec un modèle fort |
| Faire relire un gros changement | **Verifier** |
| Gros journaux, CSV, Excel | **Donnees** |
| Règles d'un seul domaine | **DotNet**, **Python**, **Web**, **Azure**, **Tests**, **Docs**, **GitHub** |
| Un serveur MCP (tickets, wiki…) | **Eco** aussi, après l'avoir [branché en une commande](kit/MCP.md) |

## Comment ça marche

```mermaid
flowchart TB
    V([Votre demande]) --> E["<b>Eco</b><br>une liste d'outils courte"]
    E --> C[Code et terminal]
    C -->|une commande| F["<b>Filtre</b><br>passages utiles seulement"]
    F <--> M[(Serveur MCP)]
    C --> T{"Tests<br>à la fin"}
    T -->|échec| E
    T -->|réussite| R([Réponse])
```

| Pièce | Ce qu'elle évite |
|---|---|
| Agent **Eco** | Renvoyer 95 outils à chaque appel |
| **MCP au terminal** | Envoyer le catalogue des serveurs : l'agent les appelle par une commande |
| **Filtre MCP** | Lire toute une réponse : une page de 23 800 caractères est réduite à 2 800, avec le bon passage |
| **Contrôle final** | Lancer les tests plusieurs fois : ils tournent une fois, sans tokens s'ils passent |
| **Diagnostic** | Deviner : il classe vos dépenses, de la plus grosse à la plus petite |

## Pourquoi ça marche : l'étude

À chaque appel, Copilot renvoie tout : outils, consignes, conversation. Le prix suit donc une équation simple. Sur 25 vraies conversations, elle calcule 11,41 crédits pour 11,38 facturés.

<picture>
<source media="(prefers-color-scheme: dark)" srcset="mesures/images/etude-appels-sombre.svg">
<img alt="À chaque appel, Copilot renvoie la liste des outils, les consignes et toute la conversation" src="mesures/images/etude-appels-clair.svg" width="100%">
</picture>

Pour savoir **quelle pièce** fait gagner, nous avons rejoué les mêmes 2 000 cas en changeant un seul élément à la fois :

<picture>
<source media="(prefers-color-scheme: dark)" srcset="mesures/images/etude-pieces-sombre.svg">
<img alt="Prix moyen d'une demande pour chaque réglage" src="mesures/images/etude-pieces-clair.svg" width="100%">
</picture>

- **Face à un Copilot déjà bien réglé : 34 % de moins.** Face à un Copilot où tout est branché : 73 % de moins.
- **Notre ancien sous-agent MCP faisait perdre de l'argent.** L'étude l'a montré, la version 9 le retire.
- **Le gain baisse avec la longueur** : 15 % pour une demande dix fois plus longue.

**Et avec un vrai modèle ?** 97 cas identiques, avec un petit modèle ouvert : 75 réponses justes contre 64, pour moitié moins cher. Un point faible : la lecture de longues pages de wiki.

<picture>
<source media="(prefers-color-scheme: dark)" srcset="mesures/images/etude-vrai-sombre.svg">
<img alt="Réponses justes et prix avec un vrai modèle" src="mesures/images/etude-vrai-clair.svg" width="100%">
</picture>

L'équation, ce que d'autres ont essayé, les limites : **[lire l'étude](ETUDE.md)**.

## Les résultats dans VS Code

De vraies conversations, avec les crédits enregistrés par Copilot. Elles datent de la version 8.3, avant le retrait du sous-agent.

<!-- chiffres -->
| Demande | Copilot normal | Boîte à outils | Écart moyen | Pire cas |
|---|---|---|---|---|
| Corriger une erreur simple | 0,75 (2 essais) | 0,42 (2 essais) | **-44 %** | -40 % |
| Ajouter une fonction complexe | 1,06 (2 essais) | 0,47 (2 essais) | **-56 %** | -54 % |
| MCP : compter des tickets | 0,47 (2 essais) | 0,15 (3 essais) | **-68 %** | -58 % |
| MCP : chercher un mot | 0,41 (1 essai) | 0,21 (2 essais) | **-49 %** | -25 % |
| MCP : vrai serveur Microsoft | 0,53 (1 essai) | 0,29 (1 essai) | **-45 %** | -45 % |
<!-- fin -->

« Pire cas » compare l'essai le plus cher avec la boîte à outils au moins cher sans.

<picture>
<source media="(prefers-color-scheme: dark)" srcset="mesures/images/progres-sombre.svg">
<img alt="La même demande complexe : 1,06 crédit avec Copilot normal, 0,68 avec les premières versions, 0,47 avec la version 8.3" src="mesures/images/progres-clair.svg" width="100%">
</picture>

> [!IMPORTANT]
> **À lire avec prudence** : ces essais avec un vrai modèle coûtent des crédits, il n'y en a qu'un à trois par case. C'est trop peu pour un pourcentage sûr. Pour en faire cent au travail, une commande suffit : [plan de test](PLAN-DE-TEST.md#niveau-4--essais-réels).

Tous les essais, échecs compris : [statistiques](mesures/STATISTIQUES.md).

## Cent essais par test

Trois réussites sur trois ne prouvent presque rien. Nous avons donc écrit **20 tests**, lancés sur **100 variantes différentes** chacun, avec et sans la boîte à outils : 4 000 conversations dans le **vrai moteur de Copilot**, avec un faux modèle. Aucun crédit dépensé.

| | Copilot normal | Boîte à outils |
|---|---|---|
| Demandes réussies | 1 920 sur 2 000 | **2 000 sur 2 000** |
| Erreurs non vues par le modèle, corrigées avant la fin | 0 sur 77 | **76 sur 76** |

Ces chiffres jugent **l'outillage**, pas l'intelligence du modèle : le faux modèle se trompe exprès, à un rythme que nous avons choisi. Chaque test a sa fiche, avec son but, ce qui varie et son critère : [les 20 fiches](simulation/FICHES.md).

## Quinze métiers, 12 800 crédits par personne

Développeurs, DevOps, CI, cloud, configuration, test, exigences, documents, support : un mois simulé pour chacun, avec **son propre plafond**.

**12 800 crédits, c'est 128 $ par mois**, environ 610 crédits par jour de travail. Une licence n'en inclut que 1 900 ou 3 900 : il s'agit donc sans doute d'un budget par utilisateur. Une fois vide, Copilot s'arrête jusqu'au mois suivant.

<picture>
<source media="(prefers-color-scheme: dark)" srcset="mesures/images/metiers-sombre.svg">
<img alt="Crédits par mois pour quinze métiers en usage intensif, avec le plafond de 12 800 crédits de chacun" src="mesures/images/metiers-clair.svg" width="100%">
</picture>

| Métiers bloqués avant la fin du mois, sur 15 | Aujourd'hui | Boîte à outils | Et modèle fort 2 fois moins |
|---|---|---|---|
| Usage courant | 0 | 0 | 0 |
| Usage intensif, avec Sonnet | 2 | 1 | 0 |
| Usage intensif, avec Opus | 4 | 2 | 1 |

- **Usage courant** : personne n'approche son plafond. La boîte à outils économise de 29 à 66 % selon le métier.
- **Le modèle choisi compte plus que tout** : avec un modèle rapide, le plafond est presque hors d'atteinte. Avec Opus toute la journée, un architecte le vide en neuf jours environ.
- **Le gain dépend du poste** : de 14 à 55 % quand VS Code charge peu d'outils, de 32 à 72 % quand il en charge 95.
- **Relectures automatiques de pull requests** : au niveau par défaut, elles font plus que doubler la dépense d'un développeur. Qui les paie change le 30 décembre 2026 : [comment faire](kit/AU-TRAVAIL.md).

Les habitudes de chaque métier sont **supposées**. Tableau complet et limites : [métiers](simulation/METIERS.md). Est-ce fidèle à la réalité ? [Comparaison](simulation/SIMULATION.md).

## Les tests

- **Tests automatiques** à chaque envoi, sous Windows, avec Python 3.9 et 3.13.
- **Installation à blanc** sur deux projets, dans le vrai PowerShell.
- **Vrai moteur Copilot, faux modèle** : 20 tests, 100 variantes chacun. Un autre test échoue si une mise à jour de Copilot ou de la boîte à outils change les coûts de plus de 15 %.
- **Essais réels** dans VS Code (dossier `essais`) : un script contrôle la réponse, pas seulement le prix.

```
python -m pip install pytest
python -m pytest tests
```

## Tous les documents

| Document | Pour |
|---|---|
| [Notice](kit/LISEZMOI.md) | Installer, utiliser, régler |
| [L'étude](ETUDE.md) | Pourquoi ça marche, avec les preuves et les schémas |
| [Au travail](kit/AU-TRAVAIL.md) | Les premières choses à faire, avec un message prêt pour l'administrateur |
| [Coûts](kit/COUTS.md) | Tout ce qui consomme des crédits, et quoi faire |
| [MCP](kit/MCP.md) | Rendre un serveur MCP économe |
| [Modèles](kit/MODELES.md) | Quel modèle pour quoi, et les prix |
| [Dépôts comparés](kit/DEPOTS.md) | Les autres outils étudiés, et pourquoi ils sont repris ou non |
| [Journal des essais](kit/RESULTATS.md) | L'histoire complète, erreurs comprises |

## Limites

- Le contrôle final ne tourne pas en mode Local ou Ask, ni dans un dossier non approuvé.
- La boîte à outils ne bloque aucune commande : faire un commit avant chaque tâche.
- Le diagnostic lit des fichiers de Copilot non documentés : une mise à jour peut le casser.
- Les relectures automatiques de pull requests ne passent pas par elle. Elles se règlent sur GitHub : [comment faire](kit/AU-TRAVAIL.md).

<sub>Projet personnel, sans lien avec GitHub ni Microsoft.</sub>
