# Longues tâches avec Sonnet : un premier essai

1er janvier 2027, au soir. Cinq tâches, une seule fois chacune (numéro 1021), sans puis avec la version 14.0 publiée. 572 crédits. **Cinq tâches ne prouvent rien** : le but était de repérer une mauvaise surprise.

**En bref : 10 % de crédits en moins, et tout est réussi des deux côtés.** Presque tout le gain vient du site web : sans lui, il reste 4 %.

| Crédits | Sans | Avec | Écart |
|---|---|---|---|
| Merge request | 23,8 | **19,1** | −20 % |
| Site inconnu | 44,9 | **22,8** | −49 % |
| Application .NET | **47,6** | 51,0 | +7 % |
| Tableau de bord | 35,7 | **26,2** | −27 % |
| Tâche écrite sans avoir vu la boîte à outils | **149,6** | 151,0 | +1 % |
| **Total** | 301,7 | **270,1** | **−10 %** |

- **La cinquième tâche a été ajoutée après les quatre premières**, qui donnaient −22 %. C'est la plus longue, et celle où Haiku ne gagnait rien. Sonnet non plus.
- **Ce qui ne gagne rien se ressemble** : écrire ou corriger beaucoup de code dans un projet. Copilot n'y utilise presque aucune commande de la boîte à outils, et le texte qu'il écrit coûte le plus cher.
- **Ce qui gagne** : lire un site, un pipeline ou une grosse base, où un programme peut lire à la place du modèle.
- **Pas de doublon sur le site**, le défaut vu avec Haiku. Un seul essai ne dit pas s'il est vraiment corrigé.
- **Pas essayé** : le parseur à partir de spécifications.

# Le détail

Page écrite par `etude/analyse_taches.py`. Les règles ont été fixées avant les essais : [protocole](../PROTOCOLE.md).

**Réussite : 5 tâches sur 5 avec, 5 sans.** Réussies d'un seul côté : 0 avec, 0 sans.

**Crédits par tâche réussie : 54,0 avec, 60,3 sans.**

5 tâches : pas assez pour conclure.

**Sur la tâche écrite sans avoir vu la boîte à outils** : +1 % de crédits avec, 1 réussies sur 1 avec, 1 sans. **Le gain disparaît sur cette tâche.**

## Par modèle

|  | Tâches | Réussies, sans → avec | Crédits par tâche | Écart | Crédits par tâche réussie | Moins chères avec |
|---|---|---|---|---|---|---|
| Sonnet 5.5 | 5 | 5 → **5** | 60,3 → **54,0** | **−10 %** | 60,3 → **54,0** | 3 / 5 |
| **Ensemble** | 5 | 5 → **5** | 60,3 → **54,0** | **−10 %** | 60,3 → **54,0** | 3 / 5 |

## Par tâche

|  | Tâches | Réussies, sans → avec | Crédits par tâche | Écart | Crédits par tâche réussie | Moins chères avec |
|---|---|---|---|---|---|---|
| Débloquer une merge request, puis un conflit | 1 | 1 → **1** | 23,8 → **19,1** | **−20 %** | 23,8 → **19,1** | 1 / 1 |
| Trois rapports, des fiches et une synthèse sur un site inconnu | 1 | 1 → **1** | 44,9 → **22,8** | **−49 %** | 44,9 → **22,8** | 1 / 1 |
| Corriger six problèmes dans une application .NET, puis ajouter une règle | 1 | 1 → **1** | 47,6 → **51,0** | **+7 %** | 47,6 → **51,0** | 0 / 1 |
| Accélérer un tableau de bord, puis ajouter deux règles | 1 | 1 → **1** | 35,7 → **26,2** | **−27 %** | 35,7 → **26,2** | 1 / 1 |
| Arrêter le compteur des délais dans un outil de maintenance | 1 | 1 → **1** | 149,6 → **151,0** | **+1 %** | 149,6 → **151,0** | 0 / 1 |

## Et si les tâches étaient taillées pour la boîte à outils ?

|  | Tâches | Réussies, sans → avec | Crédits par tâche | Écart | Crédits par tâche réussie | Moins chères avec |
|---|---|---|---|---|---|---|
| Écrite sans avoir vu la boîte à outils | 1 | 1 → **1** | 149,6 → **151,0** | **+1 %** | 149,6 → **151,0** | 0 / 1 |
| Écrites par l'auteur de la boîte à outils | 4 | 4 → **4** | 38,0 → **29,8** | **−22 %** | 38,0 → **29,8** | 3 / 4 |
| Toutes, sauf la tâche des spécifications | 5 | 5 → **5** | 60,3 → **54,0** | **−10 %** | 60,3 → **54,0** | 3 / 5 |

## Pourquoi

| Moyenne par tâche | Sans | Avec |
|---|---|---|
| Points de la correction remplis (%) | 100,0 | 100,0 |
| Réussies du premier coup, sans relance (%) | 100,0 | 100,0 |
| Arrêtées au plafond (%), coût réel plus élevé | 0,0 | 0,0 |
| Messages que l'utilisateur doit envoyer | 2,0 | 2,0 |
| Minutes | 4,3 | 4,5 |
| Allers-retours avec le modèle | 26,6 | 25,4 |
| Milliers de tokens écrits par le modèle | 19,2 | 20,0 |
| Milliers de tokens lus pour la première fois | 107,4 | 93,2 |
| Milliers de tokens relus | 1423,0 | 1075,4 |
| Gestes déjà faits à l'identique | 0,6 | 1,0 |
| Gestes dans le navigateur | 5,2 | 0,0 |
| Résumés de la conversation | 0,0 | 0,0 |

## Ce qui échoue

Rien.

## Chaque essai

| Modèle | Tâche | Numéro | Sans | Avec |
|---|---|---|---|---|
| Sonnet 5.5 | CommandeDur | 1021 | réussie, 47,6 | réussie, 51,0 |
| Sonnet 5.5 | GoldDur | 1021 | réussie, 35,7 | réussie, 26,2 |
| Sonnet 5.5 | MergeRequestDur | 1021 | réussie, 23,8 | réussie, 19,1 |
| Sonnet 5.5 | Neuve | 1021 | réussie, 149,6 | réussie, 151,0 |
| Sonnet 5.5 | SiteDur | 1021 | réussie, 44,9 | réussie, 22,8 |

## Écarté

Rien.

