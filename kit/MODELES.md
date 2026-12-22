# Quel modèle pour quoi

Prix de GitHub Copilot en dollars par million de tokens, page « Models and pricing » de GitHub (copie du 10 décembre 2026). À revérifier : ils changent souvent. 1 crédit = 0,01 $.

| Usage | Modèle | Entrée | Relu du cache | Sortie |
|---|---|---|---|---|
| Tous les jours | **Claude Haiku 5.5** | 0,10 | 0,01 | 0,50 |
| Tous les jours, si Haiku est bloqué | GPT-6 Luna | 0,10 | 0,01 | 0,50 |
| Difficile | **Claude Sonnet 5.5** | 2 | 0,10 | 10 |
| Difficile, à comparer pendant le pilote | **GPT-6.2 Sol** | 2 | 0,10 | 10 |
| Entre les deux | GPT-6.1 Terra | 1 | 0,05 | 5 |
| À la main, après un échec | Claude Opus 5.5 | 4 | 0,20 | 20 |
| À éviter par défaut | GPT-6.2 Astra, Claude Fable 5.2 | 8 | 0,40 et 0,20 | 40 |

## Que faire, dans l'ordre

1. **Haiku fait le travail**, même difficile.
2. **Haiku relit** dans une conversation neuve (agent Verifier) dès que la demande touche aux données périmées, aux droits, aux imports ou à plus de cinq fichiers.
3. **Haiku corrige** à partir du rapport.
4. **Sonnet ou GPT-6.2 Sol** seulement si le problème résiste, ou si une erreur coûterait cher. Sonnet a trouvé en relecture un défaut que Haiku avait raté.

Trois passages de Haiku coûtent environ 15 % d'un passage de Sonnet, à volume de tokens égal.

Sur nos 14 demandes difficiles (Python, JavaScript, C#), Haiku a réussi du premier coup 31 essais sur 36, Sonnet 13 sur 14. Un relecteur signale presque toujours quelque chose, même sur un bon travail : **lire ses défauts, pas son verdict**.

## Sonnet ou GPT-6.2 Sol ?

Même prix par token, mais pas la même consommation. Des mesures publiques indépendantes, faites surtout à l'effort maximal, donnent un niveau proche pour un coût par tâche bien plus bas avec Sol (environ 1 $ contre 11 $). **Nous n'avons pas essayé Sol.** Le routeur garde donc Sonnet : à comparer sur vos vraies demandes pendant le pilote.

## Pièges

- **Le niveau d'effort compte autant que le modèle.** Rester sur moyen ou par défaut. À l'effort maximal, Haiku consomme beaucoup plus et perd son avantage.
- **Haiku coûte 5 fois plus cher au-delà de 100 000 tokens** de contexte : une conversation par tâche, `/compact` si elle s'allonge. GPT-6 Luna ne double qu'au-delà de 272 000.
- Éviter les anciens modèles : Claude Haiku 4.5 coûte 10 fois plus cher que Haiku 5.5.
- Changer de modèle au milieu d'une conversation perd le cache. Ouvrir plutôt un nouveau chat.
