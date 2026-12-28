# Essais dans VS Code, avec de vrais crédits

Page écrite par `statistiques.py` à partir de `essais.csv`. Ne pas la modifier à la main.

**26 conversations dans le vrai VS Code**, 12,53 crédits au total. 1 crédit = 0,01 $. Versions 6.1 à 8.3 de la boîte à outils : les essais de la version 11, bien plus nombreux, sont dans [l'étude](../ETUDE.md#1-le-résultat).

<picture>
<source media="(prefers-color-scheme: dark)" srcset="images/comparaison-sombre.svg">
<img alt="Crédits par demande, avec et sans la boîte à outils" src="images/comparaison-clair.svg" width="100%">
</picture>

## Le résumé

| Demande | Copilot normal | Boîte à outils | Écart moyen | Pire cas |
|---|---|---|---|---|
| Corriger une erreur simple | 0,75 (2 essais) | 0,42 (2 essais) | **-44 %** | -40 % |
| Ajouter une fonction complexe | 1,06 (2 essais) | 0,47 (2 essais) | **-56 %** | -54 % |
| MCP : compter des tickets | 0,47 (2 essais) | 0,15 (3 essais) | **-68 %** | -58 % |
| MCP : chercher un mot | 0,41 (1 essai) | 0,21 (2 essais) | **-49 %** | -25 % |
| MCP : vrai serveur Microsoft | 0,53 (1 essai) | 0,29 (1 essai) | **-45 %** | -45 % |

- **Écart moyen** : moyenne avec la boîte à outils, comparée à la moyenne sans.
- **Pire cas** : l'essai le plus cher avec la boîte à outils, comparé au moins cher sans. Même là, elle coûte moins dans les 5 demandes.

## La qualité

- Dernière version essayée, code : **23 contrôles réussis sur 24**. Le seul raté date de la version 6.1.
- Dernière version essayée, MCP : **6 réponses justes sur 6**.
- Anciennes versions, MCP : 2 réponses fausses, qui ont servi à corriger le filtre.

## Ce que ces chiffres ne prouvent pas

- **Peu d'essais** : un à trois par case. Une même demande peut coûter moitié plus d'une fois à l'autre.
- **Petit projet d'essai** et modèles rapides choisis par Copilot gratuit. Ni Haiku, ni Sonnet, ni un gros projet.
- L'erreur simple n'a pas été refaite depuis la version 6.1.
- Sur les anciennes versions, une réponse moins chère était parfois fausse. **Le prix seul ne dit rien : toujours vérifier la réponse.**

## Tous les essais

| Date | Demande | Réglage | Version | Crédits | Contrôles | Juste | Remarque |
|---|---|---|---|---|---|---|---|
| 2026-12-22 | Corriger une erreur simple | Copilot normal | - | 0,738 | 6/6 | oui |  |
| 2026-12-22 | Corriger une erreur simple | Copilot normal | - | 0,755 | 5/6 | oui | un contrôle raté |
| 2026-12-22 | Corriger une erreur simple | boîte à outils | 6.1 | 0,395 | 5/6 | oui | journal des changements oublié : consigne ajoutée depuis |
| 2026-12-22 | Corriger une erreur simple | boîte à outils | 6.1 | 0,440 | 6/6 | oui |  |
| 2026-12-22 | Ajouter une fonction complexe | Copilot normal | - | 1,075 | 4/6 | oui | demande ambiguë : précisée depuis |
| 2026-12-22 | Ajouter une fonction complexe | Copilot normal | - | 1,050 | 6/6 | oui |  |
| 2026-12-22 | Ajouter une fonction complexe | boîte à outils, ancienne | 6.1 | 0,636 | 6/6 | oui |  |
| 2026-12-22 | Ajouter une fonction complexe | boîte à outils, ancienne | 6.1 | 0,510 | 6/6 | oui |  |
| 2026-12-23 | Ajouter une fonction complexe | boîte à outils, ancienne | 8.1 | 0,634 | 6/6 | oui |  |
| 2026-12-23 | Ajouter une fonction complexe | boîte à outils, ancienne | 8.2 | 0,938 | 6/6 | oui | travail relu et retouché une fois de plus |
| 2026-12-23 | Ajouter une fonction complexe | agent Python | 8.2 | 0,712 | 6/6 | oui | agent Python au lieu d'Eco |
| 2026-12-23 | Ajouter une fonction complexe | boîte à outils | 8.3 | 0,486 | 6/6 | oui |  |
| 2026-12-23 | Ajouter une fonction complexe | boîte à outils | 8.3 | 0,453 | 6/6 | oui |  |
| 2026-12-22 | MCP : compter des tickets | Copilot normal | - | 0,539 |  | oui |  |
| 2026-12-22 | MCP : compter des tickets | Copilot normal | - | 0,402 |  | oui |  |
| 2026-12-22 | MCP : compter des tickets | boîte à outils, ancienne | 7.0 | 0,176 |  | non | mauvais ticket le plus ancien : dates comparées de tête |
| 2026-12-22 | MCP : compter des tickets | boîte à outils | 7.1 | 0,122 |  | oui |  |
| 2026-12-22 | MCP : compter des tickets | boîte à outils | 7.1 | 0,167 |  | oui |  |
| 2026-12-22 | MCP : compter des tickets | boîte à outils | 7.1 | 0,166 |  | oui |  |
| 2026-12-22 | MCP : chercher un mot | Copilot normal | - | 0,406 |  | oui |  |
| 2026-12-22 | MCP : chercher un mot | boîte à outils, ancienne | 8.0 | 0,127 |  | non | 50 tickets lus sur 120 |
| 2026-12-22 | MCP : chercher un mot | boîte à outils | 8.0 | 0,303 |  | oui | cache vide |
| 2026-12-22 | MCP : chercher un mot | boîte à outils | 8.0 | 0,113 |  | oui |  |
| 2026-12-22 | MCP : vrai serveur Microsoft | Copilot normal | - | 0,525 |  | oui | serveur Microsoft Learn |
| 2026-12-23 | MCP : vrai serveur Microsoft | boîte à outils, ancienne | 8.0 | 0,370 |  | oui | 6 appels au serveur |
| 2026-12-23 | MCP : vrai serveur Microsoft | boîte à outils | 8.1 | 0,288 |  | oui | 3 appels au serveur |
