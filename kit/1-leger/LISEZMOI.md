# Version légère (texte seulement)

> **Le chat doit être sur `Copilot` et `Agent`** (en bas de la fenêtre), pas sur `Local` ou `Ask`, et le dossier doit être approuvé.

## Installer

1. Copier `.github` à la racine du projet. Si le projet a déjà un `copilot-instructions.md`, ajouter le contenu à la main, sans écraser.
2. Copier `router/eco.model-router.yaml` dans `C:\Users\VOUS\.agents\model-routers\` (créer le dossier).
3. Dans VS Code, activer `chat.copilot.modelRouter.enabled`.
4. Nouveau chat, cible **Copilot**, sélecteur de modèle > **Routers** > **Eco**. Garder l'agent par défaut.
5. Taper `/carte-projet` une fois. Relire la carte (30 lignes), puis la partager avec le projet.

## Utiliser

- Travailler normalement. Une conversation par tâche : une longue conversation renvoie tout l'historique à chaque message.
- Gros projet à plusieurs langages : dire dans la demande par où commencer (la page, la route ou le message d'erreur). `/carte-projet` écrit une carte générale et une petite carte par grande partie, chargée seulement quand on y travaille.
- `/automatiser` : pour une demande qui revient souvent. Elle devient un script, qui ne coûte plus de crédits.
- Relecture : « Lance le sous-agent Verifier avec cette demande : … ». Le modèle est censé le faire seul sur les changements sensibles, mais sans script rien ne l'y oblige.

## Réglages VS Code utiles (sans script)

À coller dans vos réglages utilisateur (`Ctrl+Maj+P` > « Open User Settings (JSON) ») :

```json
"chat.copilot.modelRouter.enabled": true,
"chat.tools.compressOutput.enabled": true,
"search.exclude": {
  "**/bin": true, "**/obj": true, "**/node_modules": true, "**/.venv": true, "**/dist": true,
  "**/wwwroot/lib": true, "**/*.min.js": true, "**/*.min.css": true, "**/package-lock.json": true
}
```

- `search.exclude` évite que l'agent lise des fichiers générés. À adapter : ne pas exclure du code que vous maintenez.
- Le deuxième réglage raccourcit certaines longues sorties de commandes (diffs, installations). Il est en préversion et désactivé par défaut.
- `/chronicle:cost-tips` dans le chat donne des conseils d'économie tirés de votre activité récente.
- Désactiver dans **Configure Tools** les outils et serveurs MCP inutiles : leur liste est envoyée au modèle.

## Vérifier

- La ligne au-dessus de la réponse indique la route et Haiku.
- `/carte-projet` et `/automatiser` apparaissent quand on tape `/`.
- Le Verifier prend le modèle choisi dans le chat.

Pour désactiver : supprimer ces fichiers.
