# Quel modèle pour quoi

Prix de GitHub Copilot en dollars par million de tokens, page « Models and pricing » de GitHub (copie du 10 décembre 2026). À revérifier : ils changent souvent. 1 crédit = 0,01 $.

| Usage | Modèle | Entrée | Relu du cache | Sortie |
|---|---|---|---|---|
| Tous les jours | **Claude Haiku 5.5** | 0,10 | 0,01 | 0,50 |
| Tous les jours, si Haiku est bloqué | GPT-6 Luna | 0,10 | 0,01 | 0,50 |
| Difficile | **Claude Sonnet 5.5** | 2 | 0,10 | 10 |
| Difficile, second avis | GPT-6.2 Sol | 2 | 0,10 | 10 |
| Entre les deux | GPT-6.1 Terra | 1 | 0,05 | 5 |
| À la main, après un échec de Sonnet | Claude Opus 5.5 | 4 | 0,20 | 20 |
| À éviter par défaut | GPT-6.2 Astra, Claude Fable 5.2 | 8 | 0,40 et 0,20 | 40 |

- **Haiku coûte 5 fois plus cher au-delà de 100 000 tokens** de contexte : une conversation par tâche, `/compact` si elle s'allonge. GPT-6 Luna ne double qu'au-delà de 272 000.
- Nos essais portent sur Haiku et Sonnet seulement. Les modèles OpenAI sont classés ici par leur prix, pas par nos mesures.
- Éviter les anciens modèles : Claude Haiku 4.5 coûte 10 fois plus cher que Haiku 5.5.
- Changer de modèle au milieu d'une conversation perd le cache. Ouvrir plutôt un nouveau chat.
