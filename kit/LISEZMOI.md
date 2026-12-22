# Kit Copilot économe

Commencer par **1-leger**. Passer à **2-complet** seulement si le pilote montre que le léger ne suffit pas.

| Dossier | Contenu | À faire valider par l'IT |
|---|---|---|
| `1-leger` | Du texte seulement : routeur, consignes, vérificateur, 2 compétences, règles Azure | L'usage de fichiers de consignes Copilot |
| `2-complet` | Le léger, plus des contrôles automatiques en Python | L'exécution de scripts sur le poste |
| `MODELES.md` | Quel modèle choisir, avec les prix | |
| `3-pilote` | `sessions.py` : vos vrais crédits par conversation, lus sur votre PC. `credits.py` : où partent les crédits de l'équipe | L'export du rapport d'usage (pour `credits.py` seulement) |

## Déroulé proposé

1. **Où partent les crédits.** Un administrateur GitHub demande le rapport d'usage IA (« Get usage report »). Puis : `python 3-pilote/credits.py RAPPORT.csv`. Si presque tout passe déjà par Haiku, le routeur n'économisera rien : s'arrêter là.
2. **Cette semaine, seul.** Prendre 10 tâches déjà résolues et repartir du même commit : une fois avec le réglage habituel, une fois avec `1-leger`. Relever les crédits avec `python 3-pilote/sessions.py`, sans rapport d'administrateur, et les noter dans le tableau de suivi.
3. **Deux semaines, à 3.** Même tableau, sur de vraies tâches.
4. **Décider.** Garder si les crédits par tâche réussie baissent d'au moins 50 %, sans plus de retouches ni d'échecs. Sinon, arrêter.

Les essais et leurs limites sont dans `RESULTATS.md`.
