# Versions

## 11.0 (28 décembre 2026)

Corrigée d'après des essais dans le vrai VS Code, avec un vrai compte Copilot.

- **Relire un document sans IA** : `python .github/eco/relire.py FICHIER.md` trouve les mots en double, les liens cassés, les titres en double ou vides et les restes de brouillon. L'agent le lance en premier.
- **L'agent Données ne recompte plus** : un seul script, puis la réponse. Il coûtait plus cher que Copilot seul dans nos essais de mise au point.
- **Les règles disent quand s'arrêter** : pour une question ou une relecture, répondre dès qu'un résultat suffit.
- Commandes écrites pour Windows PowerShell, qui en faisait échouer une partie.

## 10.0 (27 décembre 2026)

Relecture par trois testeurs extérieurs au projet, puis correction de ce qu'ils ont trouvé.

- **Plus rien ne se perd en silence** dans les réponses des serveurs MCP : réponse vide, texte rangé à un autre endroit, élément trop long, erreur ou remarque coupée.
- `find=` cherche aussi un numéro. Une valeur hors liste est refusée, avec les valeurs possibles. Un objet s'écrit `champ.sous_champ=valeur`.
- Nouveau : `--desinstaller`, `--check` complet, `--version`, `--remettre`.
- La mise à jour garde vos consignes, votre carte du projet, et ce que vous aviez supprimé.
- Le diagnostic ne compte plus les appels trop anciens d'une conversation reprise.
- Notices regroupées : `FACTURE.md` remplace trois documents.

**Vous venez de la version 8 ?** Pour chaque serveur MCP : `python .github/eco/mcp_econome.py brancher NOM --outils outil1,outil2`, puis supprimer `.github/agents/mcp-*.agent.md`.

## 9 (25 décembre 2026)

- Les serveurs MCP s'appellent depuis le terminal. Le sous-agent, qui coûtait plus qu'il n'économisait, est retiré.

## 8 et avant

- Filtre MCP, contrôle final, agents par domaine, diagnostic. Le détail, échecs compris, est dans le [journal](https://github.com/enzocherif/essai-kit-copilot/blob/main/historique/JOURNAL.md).
