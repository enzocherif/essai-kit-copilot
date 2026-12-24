<h1 align="center">Boîte à outils Copilot économe</h1>

<p align="center"><b>Le même travail dans GitHub Copilot, pour environ deux fois moins de crédits dans nos essais.</b><br>
Agents courts, filtre MCP et diagnostic, pour VS Code sous Windows.</p>

<p align="center">
<a href="https://github.com/enzocherif/essai-kit-copilot/actions/workflows/essai.yml"><img alt="Tests Windows" src="https://github.com/enzocherif/essai-kit-copilot/actions/workflows/essai.yml/badge.svg"></a>
<img alt="Python 3.9 ou plus" src="https://img.shields.io/badge/python-3.9%2B-257de0">
<img alt="Aucune dépendance" src="https://img.shields.io/badge/d%C3%A9pendances-aucune-257de0">
</p>

<p align="center"><a href="#installer">Installer</a> · <a href="#les-résultats">Résultats</a> · <a href="#comment-ça-marche">Comment ça marche</a> · <a href="PLAN-DE-TEST.md">Plan de test</a> · <a href="mesures/STATISTIQUES.md">Statistiques</a> · <a href="simulation/FICHES.md">100 essais</a> · <a href="simulation/METIERS.md">15 métiers</a></p>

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
| Un serveur MCP | un agent **MCP …**, créé en une commande |

## Comment ça marche

```mermaid
flowchart TB
    V([Votre demande]) --> E["<b>Eco</b><br>14 outils au lieu de 95"]
    E --> C[Code et terminal]
    E -->|question précise| S["<b>Sous-agent MCP</b><br>contexte à part"]
    S --> F["<b>Filtre</b><br>passages utiles seulement"]
    F <--> M[(Serveur MCP)]
    C --> T{"Tests<br>à la fin"}
    T -->|échec| E
    T -->|réussite| R([Réponse])
    S --> R
```

| Pièce | Ce qu'elle évite |
|---|---|
| Agent **Eco** | Renvoyer 95 outils à chaque appel |
| **Sous-agent MCP** | Garder les longues réponses d'un serveur dans la conversation |
| **Filtre MCP** | Lire toute une réponse : une page de 23 800 caractères est réduite à 2 800, avec le bon passage |
| **Contrôle final** | Lancer les tests plusieurs fois : ils tournent une fois, sans tokens s'ils passent |
| **Diagnostic** | Deviner : il classe vos dépenses, de la plus grosse à la plus petite |

## Les résultats

De vraies conversations dans VS Code, avec les crédits enregistrés par Copilot.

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
| Demandes réussies | 1 917 sur 2 000 | **2 000 sur 2 000** |
| Erreurs non vues par le modèle, corrigées avant la fin | 0 sur 82 | **79 sur 79** |

Ces chiffres jugent **l'outillage**, pas l'intelligence du modèle : le faux modèle se trompe exprès, à un rythme que nous avons choisi. Chaque test a sa fiche, avec son but, ce qui varie et son critère : [les 20 fiches](simulation/FICHES.md).

## Quinze métiers, 12 800 crédits chacun

Développeurs, DevOps, CI, cloud, configuration, test, exigences, documents, support : un mois simulé pour chacun.

<picture>
<source media="(prefers-color-scheme: dark)" srcset="mesures/images/metiers-sombre.svg">
<img alt="Crédits par mois pour quinze métiers, aujourd'hui, avec la boîte à outils, et avec le modèle fort deux fois moins souvent" src="mesures/images/metiers-clair.svg" width="100%">
</picture>

| Les quinze ensemble, en un mois | Crédits | Écart |
|---|---|---|
| Aujourd'hui | 16 600 | |
| Boîte à outils | 11 400 | **-32 %** |
| Et modèle fort deux fois moins souvent | 6 700 | **-60 %** |

- **Le gain dépend du poste** : 10 % quand VS Code charge peu d'outils, 38 % quand il en charge 95.
- **La relecture automatique des pull requests passe avant tout.** Allumée au niveau par défaut, elle fait monter le groupe à 47 800 crédits. À vérifier en premier : [comment faire](kit/AU-TRAVAIL.md).
- **Un serveur MCP coûte même quand on ne s'en sert pas.** L'agent Eco n'envoie pas son catalogue.

Les habitudes de chaque métier sont **supposées**. Tableau complet et limites : [métiers](simulation/METIERS.md). Une équipe qui partage un seul budget : [simulation d'équipe](simulation/SIMULATION.md).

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
