# Version 15 : le modèle écrit dans l'agent, et une mémoire

2 janvier 2027. Copilot en ligne de commande sous Windows, sauf mention contraire. Environ 195 crédits.

**En bref**

| Question | Réponse | Solidité |
|---|---|---|
| Choisir l'agent Eco suffit-il pour quitter Fusion ? | **Oui**, VS Code passe tout seul sur Haiku 5.5 | Vu dans VS Code 1.151, sur un seul PC |
| Combien coûte Fusion Standard ? | **4,5 fois Haiku** sur la seule tâche finie des deux côtés | Un essai : un ordre de grandeur |
| Copilot se souvient-il d'un chat à l'autre ? | **8 fois sur 12 avec** la boîte à outils, 1 sur 12 sans | Histoires d'un autre auteur, seuil fixé avant |
| La boîte à outils fait-elle économiser sur une tâche de code moyenne, à modèle égal ? | **Non** : même prix, même réussite | 15 paires de tâches |

## 1. Copilot Fusion Standard

Mêmes tâches, mêmes données, sans la boîte à outils.

| Tâche | Fusion | Haiku | |
|---|---|---|---|
| Débloquer une merge request | 13,3 | 3,0 | finie des deux côtés |
| Site inconnu | 40,4 | 2,3 | Fusion coupé par notre plafond de 35 crédits |
| Application .NET | 38,4 | 5,3 | Fusion coupé par notre plafond |

- Fusion a pris GPT-6.1 Terra et Claude Sonnet 5.6, au plein tarif. La remise de 30 % annoncée jusqu'au 31 décembre 2026 n'apparaît plus.
- **Les deux tâches coupées ne sont pas des échecs de Fusion.** C'est notre limite qui les a arrêtées.
- Changer de modèle en cours de conversation coûte cher : tout est relu. Un seul passage de Terra à Sonnet a pris 17,9 crédits.
- Pour une question minuscule dans VS Code, Fusion a pris un petit modèle (MAI Code 2 Flash). Le prix dépend donc de vos demandes.

## 2. La mémoire d'un chat à l'autre

Dans un premier chat, la personne glisse un choix (« les relevés, c'est toujours en UTC »). Dans un nouveau chat, elle demande un travail qui en dépend, sans le rappeler. Un programme contrôle le résultat.

| | Sans | Avec |
|---|---|---|
| Choix respectés (12 histoires) | 1 | **8** |
| dont choix changés en route (4) | 0 | 3 |
| Rien n'avait été décidé (4) : a inventé | 1 | 0 |
| Crédits par histoire | 0,68 | 0,76 |

- **Il a fallu trois versions.** Un fichier `DECISIONS.md` à part : 5 sur 12, sous le seuil. Le même avec des crochets : 7 sur 12. Dans les consignes, que Copilot lit toujours : 8 sur 12, sur des histoires nouvelles.
- **Un oubli sur trois reste.** Deux fois, le choix n'a pas été noté. Dire « note-le » reste utile.
- Les deux réglages contiennent la boîte à outils : seule la mémoire change. Histoires courtes, modèle Haiku.

## 3. Huit tâches de code, d'un auteur qui n'a pas vu la boîte à outils

| | Sans | Avec | |
|---|---|---|---|
| Premier passage, 8 tâches | 12,6 crédits | 13,1 | 16 réussites sur 16 |
| Après correction, 7 tâches | 10,0 crédits | 10,1 | 14 réussites sur 14 |

- **Aucune économie ici, à modèle égal.** Copilot charge deux fois moins de texte au départ, mais il écrit un peu plus.
- Au premier passage, il ouvrait un guide inutile dans 5 tâches sur 8. Corrigé : plus aucun.
- **Aucun faux « fini » dans aucun réglage.** Ces tâches ne peuvent donc pas dire si la boîte à outils en évite.
- Le second passage s'est arrêté à la huitième tâche, faute de crédits. Il reprend les mêmes tâches avec d'autres données : ce n'est pas une preuve indépendante.

## Ce qu'il faut en retenir

1. **Le prix dépend surtout du modèle.** C'est pourquoi il est maintenant écrit dans chaque agent.
2. **La boîte à outils aide à se souvenir**, et fait économiser sur les sites, les serveurs et les gros fichiers ([longues tâches](RESULTATS-HAIKU.md)). Pas sur une tâche de code ordinaire.
3. **Votre gain réel** se lit dans vos journaux : `python bilan.py`, avant puis après un mois.

Données : `premieres-mesures/fusion-standard.jsonl`, `oubli-*.jsonl`, `huit-taches-*.jsonl`. Programmes : `banc_long.py`, `banc_oubli.py`.
