# Dépôts GitHub comparés

Code et mesures lus le 22 décembre 2026. Les pourcentages annoncés portent presque toujours sur une partie du coût (le catalogue, ou une réponse), pas sur la facture.

| Dépôt | Méthode | Licence | Verdict |
|---|---|---|---|
| `jgravelle/jmunch-mcp` | Garde la grosse réponse, donne au modèle des outils pour la fouiller | MIT | **Idée reprise** : `search_saved_answer` |
| `toon-format/toon` | Écrit les noms de champs une seule fois. Mesuré : 14 % de tokens en moins que le JSON compact, sans perte de justesse | MIT | **Idée reprise**, en restant en JSON |
| `github/github-mcp-server` | Choix des outils, réponses en CSV (option expérimentale) | MIT | **À utiliser** pour GitHub |
| `DexopT/MCE`, `264288425a-wq/mcp-diet` | Enlève champs vides, binaire et décorations du catalogue | MIT | **Idées reprises**. Projets petits |
| `knowsuchagency/mcp2cli`, `openclaw/mcporter`, `apify/mcpc` | Appelle un serveur MCP comme une commande. Rien au catalogue, connexion OAuth gérée | MIT, MIT, Apache 2.0 | **Bonne alternative** si l'IT accepte un programme de plus. Contourne les autorisations MCP de VS Code |
| `mksglu/context-mode` | Garde les sorties hors de la conversation. Marche avec VS Code | Elastic 2.0 | À essayer si le kit ne suffit pas. Demande Node 24 |
| `headroomlabs-ai/headroom` | Compresse tout ce qui part vers le modèle. Mesuré : 21 à 57 % sur leurs exemples | Apache 2.0 | **Non sans accord de l'IT** : tout le trafic Copilot passe par lui |
| `claudioemmanuel/squeez` | Raccourcit les commandes | Apache 2.0 | Copilot en ligne de commande, pas VS Code |
| `MikkoParkkola/mcp-gateway` | Un seul serveur devant tous les autres, outils cherchés à la demande | **PolyForm Noncommercial** | **Interdit au travail** sans licence payante. Leur propre essai : 1 à 16 % de tokens **en plus** |
| `sarthakpranesh/mcp-lazy-proxy`, `kira-autonoma/mcp-context-proxy`, `chris-schra/mcp-funnel` | Outils chargés à la demande | MIT | **Non retenus** : un aller-retour de plus par outil, et VS Code sait déjà le faire |

## Ce que cette comparaison apprend

1. **Moins d'outils visibles vaut mieux que des outils à la demande.** Chaque recherche d'outil relance le modèle avec toute la conversation.
2. **Les réponses comptent autant que le catalogue.** C'est là que les gains tiennent le mieux.
3. **Un programme calcule mieux qu'un petit modèle.** Compter, trier, comparer : jamais à l'œil.

Pas repris non plus : ne pas renvoyer deux fois la même réponse. Deux sous-agents partagent le même serveur, et le second croirait avoir déjà lu ce qu'il n'a jamais vu.
