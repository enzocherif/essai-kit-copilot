# Versions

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
