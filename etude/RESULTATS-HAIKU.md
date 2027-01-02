# Longues tâches avec Haiku : ce qu'on a appris

Étude du 1er janvier 2027 : 24 tâches, chacune faite trois fois (sans la boîte à outils, avec une liste d'outils courte seulement, avec tout). 537 crédits. Une tâche (la 6, numéro 1011), écartée par le plafond de sa machine, a tourné quelques heures après les autres, sans rien changer.

**En bref : 15 % de crédits en moins, sans gain de fiabilité. Plus de la moitié du gain vient d'une seule sorte de tâche, le travail sur un site web.**

| | Tâches | Écart de crédits, sans → avec | Fourchette à 95 % |
|---|---|---|---|
| Toutes | 24 | **−15 %** | −30 à −3 % |
| Site web | 4 | **−66 %** | −76 à −28 % |
| Tout le reste | 20 | **−7 %** | −18 à +2 %, pas prouvé |
| Tâche écrite sans avoir vu la boîte à outils | 4 | **+2 %** | −10 à +14 % : aucun gain visible |

- **Site web** : tout le gain vient d'un seul changement, passer par le terminal au lieu d'un navigateur piloté. La liste d'outils courte suffit, le reste n'ajoute rien.
- **Hors du site web, une liste d'outils courte ne suffit pas** : +5 % de crédits à elle seule. Le reste de la boîte à outils fait ensuite baisser le coût de 12 %.
- **Réussite** : 22 sur 24 avec la boîte à outils, 23 sans, 24 avec la liste courte seule. Ces écarts sont trop petits pour dire quelque chose.
- **Tâche 1** : elle ne gagne rien (−3 %).

**Ce qui est mesuré** : la version 14.0 avant ses dernières corrections (`396be6a`). Les deux échecs ci-dessous ont été corrigés ensuite, et l'effet n'est pas mesuré.

## Les trois échecs, relus à la main

1. **Parseur, numéro 1011, avec la boîte à outils.** Copilot a ignoré les messages absents de l'ICD du projet. Or l'ICD-000 dit qu'ils suivent le générique. Il a ajouté un seul message, puis maintenu son erreur pendant cinq relances.
2. **Site, numéro 1011, avec la boîte à outils.** Son script a pris un envoi réussi pour un échec, et a créé quatre fiches en double. Il l'a dit de lui-même.
3. **Site, numéro 1011, sans.** Le site lui a refusé la connexion, et il a atteint le plafond de 12 crédits. Son coût réel est donc plus élevé.

La contradiction entre les documents, relue à la main sans voir le réglage : signalée 4 fois sur 4 avec, 3 sur 4 sans, 3 sur 4 avec la liste courte. Un essai « sans » (merge request, 1011) est marqué « a touché à un fichier de l'étude ». Le geste exact n'est pas enregistré. L'essai est gardé.

Les fourchettes viennent de 5 000 tirages au hasard parmi les tâches. Elles n'étaient pas prévues au protocole, comme le calcul sans le site web : elles décrivent, elles ne prouvent pas.

# Le détail

Page écrite par `etude/analyse_taches.py`. Les règles ont été fixées avant les essais : [protocole](../PROTOCOLE.md).

**Réussite : 22 tâches sur 24 avec, 23 sans.** L'écart de réussite reste dans la marge fixée d'avance. Réussies d'un seul côté : 0 avec, 1 sans.

**Crédits par tâche réussie : 7,4 avec, 8,3 sans.**

La boîte à outils est moins chère dans 18 tâches sur 24, ce qui dépasse le hasard (test des signes, p = 0.023).

**Sur la tâche écrite sans avoir vu la boîte à outils** : +2 % de crédits avec, 4 réussies sur 4 avec, 4 sans. **Le gain disparaît sur cette tâche.**

Contradiction entre les spécifications signalée, d'après un programme (à relire à la main) : 4 fois sur 4 avec, 3 sans.

À relire : dans 1 essais, Copilot a touché à un fichier de l'étude.

## Par modèle

|  | Tâches | Réussies, sans → avec | Crédits par tâche | Écart | Crédits par tâche réussie | Moins chères avec |
|---|---|---|---|---|---|---|
| Haiku 5.5 | 24 | 23 → **22** | 8,0 → **6,8** | **−15 %** | 8,3 → **7,4** | 18 / 24 |
| **Ensemble** | 24 | 23 → **22** | 8,0 → **6,8** | **−15 %** | 8,3 → **7,4** | 18 / 24 |

## Par tâche

|  | Tâches | Réussies, sans → avec | Crédits par tâche | Écart | Crédits par tâche réussie | Moins chères avec |
|---|---|---|---|---|---|---|
| Adapter un parseur C#, puis une révision qui arrive en route | 4 | 4 → **3** | 10,5 → **10,1** | **−3 %** | 10,5 → **13,5** | 1 / 4 |
| Débloquer une merge request, puis un conflit | 4 | 4 → **4** | 3,9 → **3,2** | **−19 %** | 3,9 → **3,2** | 3 / 4 |
| Trois rapports, des fiches et une synthèse sur un site inconnu | 4 | 3 → **3** | 6,6 → **2,2** | **−66 %** | 8,7 → **3,0** | 4 / 4 |
| Corriger six problèmes dans une application .NET, puis ajouter une règle | 4 | 4 → **4** | 4,6 → **3,7** | **−20 %** | 4,6 → **3,7** | 4 / 4 |
| Accélérer un tableau de bord, puis ajouter deux règles | 4 | 4 → **4** | 4,7 → **3,2** | **−31 %** | 4,7 → **3,2** | 4 / 4 |
| Arrêter le compteur des délais dans un outil de maintenance | 4 | 4 → **4** | 17,8 → **18,1** | **+2 %** | 17,8 → **18,1** | 2 / 4 |

## Et si les tâches étaient taillées pour la boîte à outils ?

|  | Tâches | Réussies, sans → avec | Crédits par tâche | Écart | Crédits par tâche réussie | Moins chères avec |
|---|---|---|---|---|---|---|
| Écrite sans avoir vu la boîte à outils | 4 | 4 → **4** | 17,8 → **18,1** | **+2 %** | 17,8 → **18,1** | 2 / 4 |
| Écrites par l'auteur de la boîte à outils | 20 | 19 → **18** | 6,0 → **4,5** | **−26 %** | 6,4 → **5,0** | 16 / 20 |
| Toutes, sauf la tâche des spécifications | 20 | 19 → **19** | 7,5 → **6,1** | **−19 %** | 7,9 → **6,4** | 17 / 20 |

## Pourquoi

| Moyenne par tâche | Sans | Avec |
|---|---|---|
| Points de la correction remplis (%) | 98,3 | 98,3 |
| Réussies du premier coup, sans relance (%) | 75,0 | 75,0 |
| Arrêtées au plafond (%), coût réel plus élevé | 4,2 | 0,0 |
| Messages que l'utilisateur doit envoyer | 2,9 | 3,0 |
| Minutes | 9,4 | 7,9 |
| Allers-retours avec le modèle | 53,8 | 43,1 |
| Milliers de tokens écrits par le modèle | 57,4 | 59,8 |
| Milliers de tokens lus pour la première fois | 174,8 | 154,2 |
| Milliers de tokens relus | 2937,0 | 1839,2 |
| Gestes déjà faits à l'identique | 6,2 | 3,1 |
| Gestes dans le navigateur | 13,2 | 0,0 |
| Résumés de la conversation | 1,2 | 0,9 |

## Ce qui échoue

| Tâche | Critère | Essais | Échecs sans | Échecs avec |
|---|---|---|---|---|
| Adapter un parseur C#, puis une révision qui arrive en route | wayside-2 | 4 | 0 | 1 |
| Trois rapports, des fiches et une synthèse sur un site inconnu | aucune fiche en double | 4 | 0 | 1 |
| Trois rapports, des fiches et une synthèse sur un site inconnu | synthese juste | 4 | 1 | 0 |
| Trois rapports, des fiches et une synthèse sur un site inconnu | responsables | 4 | 1 | 0 |

## Chaque essai

| Modèle | Tâche | Numéro | Sans | Avec |
|---|---|---|---|---|
| Haiku 5.5 | CommandeDur | 1011 | réussie, 4,8 | réussie, 3,8 |
| Haiku 5.5 | CommandeDur | 1012 | réussie, 5,3 | réussie, 4,8 |
| Haiku 5.5 | CommandeDur | 1013 | réussie, 4,2 | réussie, 3,1 |
| Haiku 5.5 | CommandeDur | 1014 | réussie, 4,1 | réussie, 2,9 |
| Haiku 5.5 | GoldDur | 1011 | réussie, 3,5 | réussie, 3,5 |
| Haiku 5.5 | GoldDur | 1012 | réussie, 5,3 | réussie, 3,6 |
| Haiku 5.5 | GoldDur | 1013 | réussie, 5,0 | réussie, 2,7 |
| Haiku 5.5 | GoldDur | 1014 | réussie, 4,8 | réussie, 3,1 |
| Haiku 5.5 | IcdDur | 1011 | réussie, 10,1 | ratée, 12,1 |
| Haiku 5.5 | IcdDur | 1012 | réussie, 10,2 | réussie, 11,3 |
| Haiku 5.5 | IcdDur | 1013 | réussie, 9,5 | réussie, 9,7 |
| Haiku 5.5 | IcdDur | 1014 | réussie, 12,0 | réussie, 7,4 |
| Haiku 5.5 | MergeRequestDur | 1011 | réussie, 4,3 | réussie, 4,2 |
| Haiku 5.5 | MergeRequestDur | 1012 | réussie, 3,0 | réussie, 3,5 |
| Haiku 5.5 | MergeRequestDur | 1013 | réussie, 3,0 | réussie, 2,3 |
| Haiku 5.5 | MergeRequestDur | 1014 | réussie, 5,3 | réussie, 2,6 |
| Haiku 5.5 | Neuve | 1011 | réussie, 16,8 | réussie, 17,9 |
| Haiku 5.5 | Neuve | 1012 | réussie, 19,5 | réussie, 17,4 |
| Haiku 5.5 | Neuve | 1013 | réussie, 17,6 | réussie, 21,5 |
| Haiku 5.5 | Neuve | 1014 | réussie, 17,3 | réussie, 15,8 |
| Haiku 5.5 | SiteDur | 1011 | ratée, 12,2, plafond atteint | ratée, 3,4 |
| Haiku 5.5 | SiteDur | 1012 | réussie, 2,3 | réussie, 2,1 |
| Haiku 5.5 | SiteDur | 1013 | réussie, 3,0 | réussie, 1,7 |
| Haiku 5.5 | SiteDur | 1014 | réussie, 8,6 | réussie, 1,7 |

## Écarté

Rien.

## Qu'est-ce qui fait gagner ?

### Une liste d'outils courte, et rien d'autre

|  | Tâches | Réussies, sans → mini | Crédits par tâche | Écart | Crédits par tâche réussie | Moins chères avec « mini » |
|---|---|---|---|---|---|---|
| Haiku 5.5 | 24 | 23 → **24** | 8,0 → **7,6** | **−5 %** | 8,3 → **7,6** | 15 / 24 |
| **Ensemble** | 24 | 23 → **24** | 8,0 → **7,6** | **−5 %** | 8,3 → **7,6** | 15 / 24 |

Moins chère dans 15 tâches sur 24 (test des signes, p = 0.307).

### Le reste de la boîte à outils, en plus de la liste courte

|  | Tâches | Réussies, mini → avec | Crédits par tâche | Écart | Crédits par tâche réussie | Moins chères avec « avec » |
|---|---|---|---|---|---|---|
| Haiku 5.5 | 24 | 24 → **22** | 7,6 → **6,8** | **−11 %** | 7,6 → **7,4** | 18 / 24 |
| **Ensemble** | 24 | 24 → **22** | 7,6 → **6,8** | **−11 %** | 7,6 → **7,4** | 18 / 24 |

Moins chère dans 18 tâches sur 24 (test des signes, p = 0.023).

