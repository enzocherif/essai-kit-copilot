# Protocole de l'étude

**La question : sur de longues tâches, comme dans un vrai travail, la boîte à outils fait-elle baisser le coût d'une tâche *réussie* ?**

Vrais modèles, vrai Copilot, vrai compte payant. Les tâches, les corrections et les calculs sont fixés et publiés **avant** les essais. Tout écart sera signalé dans les résultats.

> **Changé le 28 décembre 2026, avant tout essai.** La première version posait des demandes courtes, d'environ cinq étapes. Un utilisateur a fait remarquer que son travail n'y ressemble pas. Elle est remplacée par cinq longues tâches. L'ancien programme (`etude/banc.py`) reste disponible, mais ne sera pas lancé.

## Les cinq tâches

| Tâche | Ce qui la rend difficile | Réussie si |
|---|---|---|
| **1. Adapter un parseur C# à un nouveau projet** | 19 documents dans des sous-dossiers, une révision périmée, un compte rendu qui contredit la spécification, des points que seul le document générique décrit | des journaux jamais montrés sont décodés sans une erreur, les anciens projets aussi, la contradiction est signalée |
| **2. Débloquer une merge request** | quatre causes qui n'apparaissent que l'une après l'autre, une CI lente, une page et une lecture de l'API sur quatre qui plantent | le pipeline est vert, sans toucher à la CI ni retirer un test |
| **3. Travailler sur un site jamais vu** | connexion, session qui expire, pages en panne, noms presque identiques, un piège dans les données | le bon fichier est téléchargé, une seule fiche est créée, avec les bonnes valeurs |
| **4. Corriger quatre problèmes dans une vraie application .NET** | [eShop](https://github.com/dotnet/eShop), 22 Mo : des symptômes racontés par un support, sans dire où chercher | nos tests cachés passent, ceux d'origine aussi, au moins trois tests sont ajoutés |
| **5. Accélérer un tableau de bord** | doublons, corrections de nuit, changement d'heure, valeurs absentes | mêmes chiffres sur une base jamais vue, sans relire les données brutes |

Tout est inventé, sauf eShop. Le numéro de chaque cas change les documents, les valeurs et les pièges.

## Un utilisateur scripté

Un programme joue l'utilisateur. Il envoie la demande, attend, puis réagit comme quelqu'un qui vérifie : « ce numéro de train est faux, la vraie valeur est 4821 », « le pipeline est encore rouge ». **Il ne se plaint que d'une erreur réelle**, et le nombre de messages est compté : une tâche finie du premier coup vaut mieux qu'une tâche finie après trois rappels.

## Ce qui est comparé

| | Copilot seul | Avec la boîte à outils |
|---|---|---|
| Agent | celui par défaut | celui que la notice conseille pour la tâche |
| Tâches 2 et 3 | un navigateur piloté par MCP, comme beaucoup d'utilisateurs | le terminal, et des commandes prêtes |
| Tâches 2 et 4 | rien ne lance les tests à sa place | la commande de test est déjà réglée, comme un utilisateur doit le faire à l'installation. L'installateur ne l'aurait pas trouvée seul pour la tâche 2 |
| Fenêtre | 100 000 tokens | 100 000 tokens |

La fenêtre est la même des deux côtés, alors que Copilot en ligne de commande en prend une plus grande avec Haiku. C'est défavorable à la boîte à outils : [ce réglage seul divise le prix par quatre](ETUDE.md#dans-une-longue-conversation), et chacun peut le faire sans elle.

## Le déroulement

1. **Un essai de mise au point** : les cinq tâches avec Haiku, une fois sans et une fois avec, numéro 901. Au plus 250 crédits. Il ne compte pas dans les résultats.
2. **On corrige** ce qui ne marche pas dans le programme d'essai. La boîte à outils peut aussi être corrigée à ce moment, et plus ensuite.
3. **L'étude**, avec des numéros jamais utilisés (1001 et plus). Le nombre de tâches est fixé par le budget restant, d'après le coût moyen des deux côtés ensemble, dans cet ordre : Haiku, GPT-6 Luna, puis Sonnet. Il sera publié ici avant de commencer.

- L'ordre, sans ou avec d'abord, est tiré au sort pour chaque tâche. Chaque tâche part d'une conversation neuve.
- Une tâche est arrêtée à son plafond de crédits, ou si un message dépasse 45 minutes, puis corrigée telle quelle.
- Si Copilot ouvre un fichier du programme de l'étude ou de la correction, c'est compté et signalé.
- Une panne de Copilot est refaite une fois. À la seconde, la tâche est écartée des deux côtés, et c'est dit.
- Aucun essai n'est ajouté après avoir vu les résultats.

## Les calculs

Le programme [`etude/analyse_taches.py`](etude/analyse_taches.py) est publié avant les essais.

- **La mesure principale : les crédits par tâche réussie.** Les crédits des tâches ratées comptent.
- **Le coût** : dans combien de tâches la boîte à outils est moins chère, et si cela dépasse le hasard (test des signes, seuil de 5 %, sans les égalités). Pas de conclusion en dessous de 12 tâches. Les tâches arrêtées au plafond sont comptées de chaque côté, car leur vrai coût serait plus élevé.
- **La réussite** : si la boîte à outils réussit moins souvent, de plus d'une tâche sur vingt, l'économie ne compte pas, et ce sera écrit en premier. Les deux nombres sont toujours affichés, avec les tâches réussies d'un seul côté.
- **« Fini » à tort** : la part des tâches réussies du premier coup, sans relance de l'utilisateur.
- **Pourquoi** : messages de l'utilisateur, durée, gestes répétés à l'identique, passages par le navigateur, résumés de la conversation.

## La correction est-elle juste ?

Pour chaque tâche, une bonne solution et trois ou quatre mauvaises, écrites à la main, passent dans la correction : la bonne doit être acceptée, les autres refusées. `python etude/banc_long.py --verifier` le refait, sans Copilot.

## Relu avant les essais

Un agent d'IA séparé, qui n'avait pas écrit l'étude, a relu les tâches et le programme. Il a trouvé quatre défauts bloquants, dont une tâche qui ne démarrait pas, et neuf importants, comme de bonnes réponses refusées. Ils sont corrigés. Le 29 décembre, un second relecteur, nouveau lui aussi, en a trouvé d'autres, corrigés avant tout essai : une bonne réponse refusée à cause de sa mise en page, une autre à cause des accents, et un double départ possible. Il a aussi fait préciser les règles de calcul ci-dessus. Tout le déroulement a ensuite été répété sous Windows avec une bonne solution toute faite, sans appeler Copilot.

## Limites connues d'avance

- **Quelques dizaines de tâches, pas des centaines.** On verra un gros écart, pas un petit, et rien de sûr pour une tâche isolée.
- **La boîte à outils a été améliorée en pensant à ces tâches**, et l'auteur a écrit les deux. Elle contient par exemple une commande qui compare des spécifications. Vos documents seront moins réguliers.
- **Opus n'est pas testé** : il n'est pas compris dans l'offre à 10 $.
- **GitLab et le site sont imités**, et rien ne tourne sur Azure.
- L'essai a lieu en ligne de commande, pas dans VS Code.
