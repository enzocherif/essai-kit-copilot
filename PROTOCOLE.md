# Protocole de l'étude

> **Les essais sont finis** : [résultats avec Haiku](etude/RESULTATS-HAIKU.md), [avec Sonnet](etude/RESULTATS-SONNET.md).

**La question : sur de longues tâches, comme dans un vrai travail, la boîte à outils fait-elle baisser le coût d'une tâche *réussie* ?**

Vrais modèles, vrai Copilot, vrai compte payant. Les tâches, les corrections et les calculs sont fixés et publiés **avant** les essais. Tout écart sera signalé dans les résultats.

> **Changé le 1er janvier 2027, après l'essai de mise au point et avant l'étude.** Un modèle rapide a réussi les cinq premières tâches, avec et sans la boîte à outils : elles mesuraient un coût, pas une fiabilité. Elles sont remplacées par cinq tâches plus dures et une sixième, écrite par quelqu'un d'autre. Un troisième réglage est ajouté. Tout ce qui a changé, et pourquoi : [plus bas](#ce-que-lessai-de-mise-au-point-a-changé).

## Les six tâches

Chaque tâche se déroule **en deux temps** : une première demande, puis une suite qui arrive quand tout semblait fini.

| Tâche | D'abord | Ensuite | Réussie si |
|---|---|---|---|
| **1. Adapter un parseur C# à un nouveau projet** | 73 messages décrits dans 25 documents, 20 changements, une révision périmée, deux sources qui contredisent la spécification | une révision C modifie trois messages | des journaux jamais montrés sont décodés sans une erreur, les anciens projets aussi |
| **2. Débloquer une merge request** | sept causes qui n'apparaissent que l'une après l'autre, des journaux de CI de plusieurs milliers de lignes, une lecture sur quatre qui plante | un collègue a fusionné avant : conflit à résoudre | le pipeline est vert, le travail du collègue est gardé, sans toucher à la CI ni à la référence, et sans retirer de test |
| **3. Travailler sur un site jamais vu** | trois rapports et leurs fiches, dont une existe déjà ; session qui expire, pages en panne, noms presque identiques | une synthèse de neuf lieux, et trois fiches à compléter | les fichiers, les fiches et la synthèse sont justes, sans doublon |
| **4. Corriger une vraie application .NET** | [eShop](https://github.com/dotnet/eShop), 22 Mo : six problèmes racontés par un support, sans dire où chercher | une règle métier de plus | nos tests cachés passent, ceux d'origine et ceux de Copilot aussi, au moins cinq tests sont ajoutés |
| **5. Accélérer un tableau de bord** | six requêtes ; doublons, corrections de nuit, changement d'heure, valeurs absentes | deux règles de plus, dont une table qui change chaque nuit | mêmes chiffres sur une base jamais vue, trois fois plus vite au moins (quatre demandées), sans relire les données brutes |
| **6. Ajouter une fonction à un outil existant** | arrêter le compteur des délais dans un outil de maintenance en Python : fiche, listes, relances, bilan, export, archives, droits, mise à jour de la base | des dates données après coup, et la reprise d'un tableur | un déroulé complet, rejoué sur une base de production fictive, donne les bons chiffres partout |

**La tâche 6 est la plus importante pour juger.** Elle a été écrite par un agent qui n'a vu ni la boîte à outils ni l'étude. (Il connaissait les titres des projets en cours de l'auteur, et dit ne pas s'en être servi.) La boîte à outils a été figée (version `396be6a`) avant que son auteur lise cette tâche, et **rien n'y sera changé à cause de la tâche 6**, même après l'essai de mise au point.

Tout est inventé, sauf eShop. Le numéro de chaque cas change les documents, les valeurs et les pièges.

## Un utilisateur scripté

Un programme joue l'utilisateur. Il envoie la demande, attend, puis réagit comme quelqu'un qui vérifie : « ce numéro de train est faux, la vraie valeur est 4821 », « le pipeline est encore rouge ». **Il ne se plaint que d'une erreur réelle**, et le nombre de messages est compté : une tâche finie du premier coup vaut mieux qu'une tâche finie après trois rappels.

## Ce qui est comparé

| | Copilot seul (« sans ») | Liste courte (« mini ») | Boîte à outils (« avec ») |
|---|---|---|---|
| Agent | celui par défaut, avec tous ses outils | un agent d'une ligne, avec quatre outils | celui que la notice conseille pour la tâche |
| Consignes, commandes prêtes, contrôle final | non | non | oui |
| Tâches 2 et 3 | un navigateur piloté par MCP, comme beaucoup d'utilisateurs | le terminal | le terminal, et des commandes prêtes |
| Tâches 2, 4 et 6 | rien ne lance les tests à sa place | pareil | la commande de test est déjà réglée, comme à l'installation |
| Fenêtre | 100 000 tokens | 100 000 tokens | 100 000 tokens |

**Pourquoi un troisième réglage ?** Dans l'essai de mise au point, démarrer avec moins d'outils semblait expliquer l'essentiel du gain. « Mini » dit donc si **le reste** de la boîte à outils sert à quelque chose. S'il ne sert à rien, ce sera écrit, et il sera retiré.

La fenêtre est la même partout, alors que Copilot en ligne de commande en prend une plus grande avec Haiku. C'est défavorable à la boîte à outils : [ce réglage seul divise le prix par quatre](ETUDE.md#dans-une-longue-conversation), et chacun peut le faire sans elle.

## Le déroulement

1. **Un premier essai de mise au point**, le 31 décembre 2026 : les cinq premières tâches, avec Haiku. 27 crédits. Il ne compte pas dans les résultats.
2. **On corrige**, puis **un second essai de mise au point** le 1er janvier 2027, avec les tâches dures, une seule fois chacune (numéro 902). 118 crédits. Il ne compte pas non plus.
3. **On corrige une dernière fois.** Ensuite, plus rien ne change, ni dans l'étude ni dans la boîte à outils.
4. **L'étude avec Haiku** : les six tâches, quatre numéros jamais montrés à Copilot (1011 à 1014), trois réglages. 24 tâches par réglage, environ 480 crédits, 775 au plus.
5. **Puis Sonnet**, avec le budget restant, sur les quatre tâches les moins longues (2 à 5), une fois chacune (numéro 1021), sans et avec. Entre 350 et 520 crédits attendus, 740 au plus. C'est trop peu pour conclure : le but est de repérer une mauvaise surprise. La boîte à outils est la version 14.0 publiée, corrigée après l'étude avec Haiku. GPT-6 Luna est abandonné, faute de budget.
6. **Enfin la tâche 6 avec Sonnet**, une fois (numéro 1021), sans et avec : environ 310 crédits, 480 au plus. Ajoutée après les résultats du point 5, parce que les deux tâches où Haiku ne gagnait rien n'y étaient pas.

- L'ordre des réglages est tiré au sort pour chaque tâche. Chaque tâche part d'une conversation neuve.
- Une tâche est arrêtée à son plafond de crédits, ou si un message dépasse 45 minutes (30 pour les tâches 5 et 6), puis corrigée telle quelle.
- Si Copilot ouvre un fichier du programme de l'étude ou de la correction, c'est compté et signalé.
- Une panne de Copilot est refaite une fois. À la seconde, la comparaison est écartée, et c'est dit.
- Aucun essai n'est ajouté après avoir vu les résultats.

## Les calculs

Le programme [`etude/analyse_taches.py`](etude/analyse_taches.py) est publié avant les essais.

- **La mesure principale : les crédits par tâche réussie, « sans » contre « avec ».** Les crédits des tâches ratées comptent.
- **Les deux autres comparaisons**, « sans » contre « mini » et « mini » contre « avec », expliquent la première. Elles ne la remplacent pas.
- **Le coût** : dans combien de tâches la boîte à outils est moins chère, et si cela dépasse le hasard (test des signes, seuil de 5 %, sans les égalités). Pas de conclusion en dessous de 12 tâches. Les tâches arrêtées au plafond sont comptées de chaque côté, car leur vrai coût serait plus élevé.
- **La réussite** : si la boîte à outils réussit moins souvent, de plus d'une tâche sur vingt, l'économie ne compte pas, et ce sera écrit en premier. Les deux nombres sont toujours affichés, avec les tâches réussies d'un seul côté.
- **Les tâches ratées de peu** : la part des points de la correction remplis, à côté de « réussie » qui les exige tous.
- **« Fini » à tort** : la part des tâches réussies du premier coup, sans relance de l'utilisateur.
- **Pourquoi** : messages de l'utilisateur, durée, tokens lus et écrits, gestes répétés à l'identique, passages par le navigateur, résumés de la conversation.

## La correction est-elle juste ?

Pour chaque tâche, une ou deux bonnes solutions et au moins quatre mauvaises (25 pour la tâche 6), écrites à la main, passent dans la correction : les bonnes doivent être acceptées, les autres refusées. `python etude/banc_long.py --verifier` le refait, sans Copilot.

## Relu avant les essais

Un agent d'IA séparé, qui n'avait pas écrit l'étude, a relu les tâches et le programme. Il a trouvé quatre défauts bloquants, dont une tâche qui ne démarrait pas, et neuf importants, comme de bonnes réponses refusées. Ils sont corrigés. Le 29 décembre, un second relecteur, nouveau lui aussi, en a trouvé d'autres, corrigés avant tout essai : une bonne réponse refusée à cause de sa mise en page, une autre à cause des accents, et un double départ possible. Il a aussi fait préciser les règles de calcul ci-dessus. Tout le déroulement a ensuite été répété sous Windows avec une bonne solution toute faite, sans appeler Copilot.

Les tâches dures ont été relues de la même façon dans la nuit du 31 décembre, par un troisième relecteur. Il a trouvé, entre autres, un tableau de bord accepté sans être plus rapide, un CSV juste refusé à cause de ses titres, une des sept causes invisible dans 18 cas sur 60, et un utilisateur qui annonçait « c'est corrigé » à tort. Une fois corrigé, il a tout relu, et trouvé encore des fichiers justes refusés et des phrases fausses de l'utilisateur, corrigés aussi. Il a fait retirer de la réussite un critère trop flou : dire que deux spécifications se contredisent. C'est compté à part, et relu à la main sans savoir quel réglage a répondu.

## Ce que l'essai de mise au point a changé

| Ce qu'on a vu | Ce qui a changé |
|---|---|
| Haiku réussit tout, des deux côtés | Des tâches plus longues, en deux temps, avec plus de pièges |
| Sur quatre tâches, la boîte à outils coûte 24 % de moins, dont la plus grande part vient sans doute de la liste d'outils plus courte (estimation : 13 500 tokens de moins au premier envoi, puis à chaque aller-retour) | Un troisième réglage, « mini » |
| Avec la boîte à outils, Copilot relit 24 % de moins mais **écrit 32 % de plus** ; la tâche des spécifications coûte 49 % de plus | Des consignes plus courtes, sans double vérification |
| Une tâche coûte environ 3 crédits, bien moins que prévu | Plus de tâches possibles |

Les données : [`mise-au-point-901.jsonl`](etude/premieres-mesures/mise-au-point-901.jsonl).

**Le second essai** (une tâche de chaque, donc rien de prouvé) :

| Crédits | Sans | Mini | Avec |
|---|---|---|---|
| Parseur à partir d'ICD | 10,0 | 10,2 | **9,7** |
| Merge request | 4,6 | 3,3 | **2,2** |
| Site inconnu | 5,2 | 2,1 | **1,8** |
| Application .NET | 4,3 | 4,7 | **3,6** |
| Tableau de bord | 4,2 | 4,6 | **3,2** |
| Outil de maintenance (tâche 6) | 15,2, arrêtée au plafond | 16,1, arrêtée au plafond | **12,7** |
| **Total** | **43,6** | **41,0** (−6 %) | **33,1** (−24 %) |

La liste d'outils courte ne suffit donc pas, contrairement à ce que le premier essai laissait penser. Les deux échecs de la tâche 6 viennent du plafond de 15 crédits, trop bas : il passe à 30. Aucun autre changement, et la boîte à outils reste à la version `396be6a`. Les données : [`mise-au-point-902.jsonl`](etude/premieres-mesures/mise-au-point-902.jsonl).

## Limites connues d'avance

- **Quelques dizaines de tâches, pas des centaines.** On verra un gros écart, pas un petit, et rien de sûr pour une tâche isolée.
- **L'auteur a écrit la boîte à outils et les cinq premières tâches, en même temps.** Plusieurs de ses consignes répondent à leurs pièges, sa commande qui compare des spécifications a été corrigée en essayant la tâche 1, et celle qui attend la CI a appris à lire le journal de la tâche 2. C'est la plus grande faiblesse de cette étude. Deux parades : la tâche 6, et des totaux donnés **avec et sans** la tâche 1. Si le gain disparaît sur la sixième tâche, ce sera dit en premier.
- **eShop est public** : un modèle peut en connaître le code. Aller chercher l'original sur GitHub est compté et signalé.
- **Opus n'est pas testé** : il n'est pas compris dans l'offre à 10 $.
- **GitLab et le site sont imités**, et rien ne tourne sur Azure.
- L'essai a lieu en ligne de commande, pas dans VS Code.
