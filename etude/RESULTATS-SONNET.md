# Longues tâches avec Sonnet : un premier essai

1er janvier 2027, au soir. Quatre tâches, une seule fois chacune (numéro 1021), sans puis avec la version 14.0 publiée. 271 crédits. **Quatre tâches ne prouvent rien** : le but était de repérer une mauvaise surprise.

**En bref : 22 % de crédits en moins, et tout est réussi des deux côtés.** Sans le site web, l'écart est de 10 %.

| Crédits | Sans | Avec | Écart |
|---|---|---|---|
| Merge request | 23,8 | **19,1** | −20 % |
| Site inconnu | 44,9 | **22,8** | −49 % |
| Application .NET | **47,6** | 51,0 | +7 % |
| Tableau de bord | 35,7 | **26,2** | −27 % |
| **Total** | 152,0 | **119,0** | **−22 %** |

- **Pas de doublon sur le site**, le défaut vu avec Haiku. Un seul essai ne dit pas s'il est vraiment corrigé.
- **Application .NET** : Copilot n'a utilisé aucune commande de la boîte à outils, et n'a rien gagné.
- **Les deux tâches les plus longues** (le parseur, et celle écrite sans connaître la boîte à outils) n'ont pas été essayées avec Sonnet. Or ce sont celles où Haiku ne gagnait rien. Le vrai gain moyen est donc sans doute plus petit.

# Le détail

Page écrite par `etude/analyse_taches.py`. Les règles ont été fixées avant les essais : [protocole](../PROTOCOLE.md).

**Réussite : 4 tâches sur 4 avec, 4 sans.** Réussies d'un seul côté : 0 avec, 0 sans.

**Crédits par tâche réussie : 29,8 avec, 38,0 sans.**

4 tâches : pas assez pour conclure.

## Par modèle

|  | Tâches | Réussies, sans → avec | Crédits par tâche | Écart | Crédits par tâche réussie | Moins chères avec |
|---|---|---|---|---|---|---|
| Sonnet 5.5 | 4 | 4 → **4** | 38,0 → **29,8** | **−22 %** | 38,0 → **29,8** | 3 / 4 |
| **Ensemble** | 4 | 4 → **4** | 38,0 → **29,8** | **−22 %** | 38,0 → **29,8** | 3 / 4 |

## Par tâche

|  | Tâches | Réussies, sans → avec | Crédits par tâche | Écart | Crédits par tâche réussie | Moins chères avec |
|---|---|---|---|---|---|---|
| Débloquer une merge request, puis un conflit | 1 | 1 → **1** | 23,8 → **19,1** | **−20 %** | 23,8 → **19,1** | 1 / 1 |
| Trois rapports, des fiches et une synthèse sur un site inconnu | 1 | 1 → **1** | 44,9 → **22,8** | **−49 %** | 44,9 → **22,8** | 1 / 1 |
| Corriger six problèmes dans une application .NET, puis ajouter une règle | 1 | 1 → **1** | 47,6 → **51,0** | **+7 %** | 47,6 → **51,0** | 0 / 1 |
| Accélérer un tableau de bord, puis ajouter deux règles | 1 | 1 → **1** | 35,7 → **26,2** | **−27 %** | 35,7 → **26,2** | 1 / 1 |

## Et si les tâches étaient taillées pour la boîte à outils ?

|  | Tâches | Réussies, sans → avec | Crédits par tâche | Écart | Crédits par tâche réussie | Moins chères avec |
|---|---|---|---|---|---|---|
| Écrites par l'auteur de la boîte à outils | 4 | 4 → **4** | 38,0 → **29,8** | **−22 %** | 38,0 → **29,8** | 3 / 4 |
| Toutes, sauf la tâche des spécifications | 4 | 4 → **4** | 38,0 → **29,8** | **−22 %** | 38,0 → **29,8** | 3 / 4 |

## Pourquoi

| Moyenne par tâche | Sans | Avec |
|---|---|---|
| Points de la correction remplis (%) | 100,0 | 100,0 |
| Réussies du premier coup, sans relance (%) | 100,0 | 100,0 |
| Arrêtées au plafond (%), coût réel plus élevé | 0,0 | 0,0 |
| Messages que l'utilisateur doit envoyer | 2,0 | 2,0 |
| Minutes | 3,4 | 3,6 |
| Allers-retours avec le modèle | 23,5 | 20,5 |
| Milliers de tokens écrits par le modèle | 10,3 | 9,4 |
| Milliers de tokens lus pour la première fois | 73,6 | 59,9 |
| Milliers de tokens relus | 927,2 | 538,7 |
| Gestes déjà faits à l'identique | 0,8 | 1,0 |
| Gestes dans le navigateur | 6,5 | 0,0 |
| Résumés de la conversation | 0,0 | 0,0 |

## Ce qui échoue

Rien.

## Chaque essai

| Modèle | Tâche | Numéro | Sans | Avec |
|---|---|---|---|---|
| Sonnet 5.5 | CommandeDur | 1021 | réussie, 47,6 | réussie, 51,0 |
| Sonnet 5.5 | GoldDur | 1021 | réussie, 35,7 | réussie, 26,2 |
| Sonnet 5.5 | MergeRequestDur | 1021 | réussie, 23,8 | réussie, 19,1 |
| Sonnet 5.5 | SiteDur | 1021 | réussie, 44,9 | réussie, 22,8 |

## Écarté

Rien.

