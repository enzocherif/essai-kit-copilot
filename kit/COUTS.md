# Tout ce qui coûte avec Copilot, et quoi faire

1 crédit = 0,01 $. Pour savoir où partent **vos** crédits : `python diagnostic.py`. Pour l'équipe : `python credits.py RAPPORT.csv`.

## Ce qui n'est pas visible sur votre PC (à vérifier en premier)

| Quoi | Coût moyen annoncé par GitHub | Quoi faire |
|---|---|---|
| **Relecture automatique d'une pull request**, niveau normal (*Balanced*) | environ **150 crédits**, de 25 à 500 | Passer au niveau *Lite* : environ 25 crédits, de 5 à 100 |
| Niveau *Max* | environ 1 000 crédits, jusqu'à 2 500 | À la main, pour un changement critique |
| Option « Review new pushes » | une relecture à chaque envoi de code | La couper : une seule relecture, quand la demande est prête |
| Option « Review draft pull requests » | relit même les brouillons | La couper |
| Agent dans le cloud | variable, plus des minutes GitHub Actions | Le réserver aux tâches bien décrites |

Avec 12 800 crédits par personne, 85 relectures au niveau normal vident tout votre budget du mois, si c'est vous qui payez (`AU-TRAVAIL.md`). **Le niveau normal est devenu le réglage par défaut le 28 septembre 2026**, sauf si *Lite* avait été choisi. Où cliquer et message prêt pour l'administrateur : `AU-TRAVAIL.md`. Les suggestions grises pendant la frappe, elles, ne coûtent rien.

## Ce qui se passe dans VS Code

| Fuite | Pourquoi ça coûte | Quoi faire |
|---|---|---|
| Catalogue d'outils | Renvoyé à chaque appel. Mesuré : 95 outils = 30 000 tokens, l'agent Eco = 4 900 | Agent **Eco** ou un agent spécialisé |
| Serveurs MCP | Leur catalogue, puis leurs réponses gardées dans la conversation | `MCP.md` : les appeler depuis le terminal, à travers le filtre |
| Sous-agents | Chacun repaie un départ complet, environ 6 000 tokens. Et l'outil qui les lance pèse 3 000 tokens à chaque demande | S'en passer, sauf pour lire un très gros texte au milieu d'une longue conversation |
| Modèle | Sonnet coûte 20 fois Haiku par token, Opus 40 fois | Haiku par défaut, `MODELES.md` |
| Effort de réflexion élevé | Le modèle écrit beaucoup plus, et l'écrit est le plus cher | Effort normal, plus haut seulement si besoin |
| Conversation longue | Tout l'historique repart à chaque étape. Haiku coûte 5 fois plus au-delà de 100 000 tokens | Enchaîner les petites demandes liées, changer de conversation quand le sujet change ou vers 50 000 tokens, `/compact` |
| Cache perdu | Le texte déjà envoyé est repayé 10 fois plus cher | Choisir modèle, effort et outils **avant** de commencer, ne plus y toucher. Après une longue pause : nouveau chat |
| Grosses sorties de commandes, gros fichiers | Gardés jusqu'à la fin de la conversation | Options courtes ; agent **Donnees** pour les journaux |
| Demande floue | Tout est à refaire | Un exemple du résultat attendu, et quand s'arrêter |
| Boucles | L'agent relance la même commande | L'arrêter et donner l'information qui manque |

Durée du cache d'après GitHub : 24 h pour les modèles OpenAI, 1 h pour la plupart des autres. Dans nos conversations, Copilot affichait aussi 30 minutes pour ses modèles rapides.

## La méthode la moins chère pour une grosse tâche

1. **Un chat pour chercher et décider**, avec l'agent **Expert**. Lui demander un plan court, avec les fichiers et les tests à écrire, enregistré dans un fichier.
2. **Un nouveau chat pour réaliser**, avec **Eco** et Haiku, en lui donnant ce fichier.
3. Le contrôle final lance les tests. En cas de doute : un nouveau chat avec l'agent **Verifier**.

Le modèle cher écrit peu, le modèle bon marché écrit beaucoup, et aucun ne traîne l'historique de l'autre.

Sources, lues le 22 décembre 2026 : docs.github.com, pages « Agentic code review » et « Optimizing your AI usage » ; nos mesures dans `RESULTATS.md`.
