# Les 20 tests, cent fois chacun

Page écrite par `metiers.py --ecrire`. Ne pas la modifier à la main.

**Pourquoi cent ?** Trois réussites sur trois ne prouvent presque rien : le vrai taux peut n'être que de 44 %. Cent sur cent prouvent au moins 96 %.

Ce sont cent essais **différents** : la graine change les fichiers, les données, l'ordre des gestes et les erreurs du modèle. Les deux réglages reçoivent les mêmes cent variantes.

**Pas de triche** : les variantes 1 à 500 ont servi à la mise au point et aux versions précédentes. Les chiffres ci-dessous viennent des variantes 601 à 700, jamais vues avant.

| N° | Test | Copilot bien réglé | Boîte à outils | Taux prouvé | Crédits, sans | Crédits, avec | Écart |
|---|---|---|---|---|---|---|---|
| T01 | Règle métier en C# | 86 / 100 | **100 / 100** | 96 % | 0,45 à 0,78 | 0,34 | -24 % à -56 % |
| T02 | Corriger un outil Python | 93 / 100 | **100 / 100** | 96 % | 0,45 à 0,79 | 0,33 | -26 % à -58 % |
| T03 | Modifier une page web | 95 / 100 | **100 / 100** | 96 % | 0,47 à 0,81 | 0,35 | -26 % à -57 % |
| T04 | Corriger du C embarqué | 91 / 100 | **100 / 100** | 96 % | 0,45 à 0,78 | 0,34 | -25 % à -57 % |
| T05 | Changer un déploiement | 88 / 100 | **100 / 100** | 96 % | 0,45 à 0,79 | 0,34 | -25 % à -57 % |
| T06 | Changer l'infrastructure Azure | 87 / 100 | **100 / 100** | 96 % | 0,46 à 0,80 | 0,34 | -25 % à -57 % |
| T07 | Changer un paramètre sur plusieurs sites | 80 / 100 | **100 / 100** | 96 % | 0,48 à 0,82 | 0,37 | -23 % à -55 % |
| T08 | Écrire des tests depuis une spécification | 87 / 100 | **100 / 100** | 96 % | 0,39 à 0,68 | 0,30 | -24 % à -56 % |
| T09 | Mettre à jour un document | 92 / 100 | **100 / 100** | 96 % | 0,38 à 0,69 | 0,27 | -28 % à -61 % |
| T10 | Comparer deux configurations | 100 / 100 | **100 / 100** | 96 % | 0,29 à 0,56 | 0,19 | -34 % à -66 % |
| T11 | Compter dans un gros journal | 100 / 100 | **100 / 100** | 96 % | 0,29 à 0,56 | 0,19 | -34 % à -66 % |
| T12 | Traçabilité des exigences | 100 / 100 | **100 / 100** | 96 % | 0,29 à 0,56 | 0,19 | -34 % à -66 % |
| T13 | Relire un document | 100 / 100 | **100 / 100** | 96 % | 0,58 à 0,88 | 0,47 | -19 % à -47 % |
| T14 | Relire un changement | 100 / 100 | **100 / 100** | 96 % | 0,32 à 0,59 | 0,22 | -31 % à -63 % |
| T15 | Question d'architecture | 100 / 100 | **100 / 100** | 96 % | 0,65 à 1,01 | 0,51 | -20 % à -49 % |
| T16 | Trouver un ticket par un mot | 99 / 100 | **100 / 100** | 96 % | 0,46 à 0,73 | 0,20 | -57 % à -73 % |
| T17 | Compter des tickets | 95 / 100 | **100 / 100** | 96 % | 0,40 à 0,65 | 0,16 | -61 % à -76 % |
| T18 | Lire une valeur dans un wiki | 100 / 100 | **100 / 100** | 96 % | 0,42 à 0,70 | 0,19 | -56 % à -73 % |
| T19 | Trouver pourquoi la CI a échoué | 100 / 100 | **100 / 100** | 96 % | 0,37 à 0,66 | 0,16 | -56 % à -75 % |
| T20 | Réparer la CI | 93 / 100 | **100 / 100** | 96 % | 0,51 à 0,84 | 0,29 | -43 % à -66 % |
| | **Total** | **1886 / 2000** | **2000 / 2000** | **99,8 %** | | | |

- **Taux prouvé** : limite basse à 95 % (méthode de Wilson), pour la boîte à outils.
- **Crédits** : moyenne des cent essais, modèle rapide. Sans : de « bien réglé » à « 95 outils », le réglage de nos premiers essais dans VS Code.
- **Seuil** : un test passe à partir de 95 réussites sur 100, et s'il coûte moins que Copilot bien réglé.

## Les erreurs du modèle

Le faux modèle se trompe dans 30 % des modifications, et oublie de lancer les tests 30 fois sur cent. **Ces deux taux sont supposés.** Ce qui est mesuré, c'est la suite :

| Erreurs que le modèle n'a pas vues | Corrigées avant la fin |
|---|---|
| Copilot bien réglé | 0 sur 108 |
| Boîte à outils, contrôle final | **106 sur 106** |

Les deux totaux diffèrent un peu : pour « Réparer la CI », les réponses du serveur ne sont pas les mêmes, donc les erreurs tirées au sort non plus.

C'est ce qui explique l'écart de réussite sur les modifications de code. Il faut un test dans le projet : sans test, une erreur passe des deux côtés.

## Ce que ces tests ne disent pas

Ils prouvent que **l'outillage** marche : la bonne information arrive au modèle, les erreurs vues par un test sont renvoyées, le prix baisse. Ils ne mesurent pas l'**intelligence** du modèle. Pour cela, il faut de vrais essais : niveau 4 du [plan de test](../PLAN-DE-TEST.md).

## Les fiches

### T01. Règle métier en C#

- **But** : La borne exacte est refusée par erreur, dans la règle et dans son message.
- **Exemple de demande** : « La limite Affichage refuse la valeur exacte. Elle doit etre acceptee, et le message doit le dire. »
- **Ce qui change à chaque essai** : les noms, les valeurs, la taille des fichiers, les autres fichiers lus, l'erreur du modèle
- **Réussi si** : chaque fichier contient la bonne correction, sans oubli
- **Métiers** : Développeur C# / .NET, Support logiciel
- **Relancer** : `python simulation/essais_metiers.py RegleDotnet --fois 100`

### T02. Corriger un outil Python

- **But** : Une conversion fausse, présente dans deux modules.
- **Exemple de demande** : « Les valeurs converties sont bien trop grandes. Corrige partout. »
- **Ce qui change à chaque essai** : les noms, les valeurs, la taille des fichiers, les autres fichiers lus, l'erreur du modèle
- **Réussi si** : chaque fichier contient la bonne correction, sans oubli
- **Métiers** : Développeur Python, Développeur web, Analyste de données
- **Relancer** : `python simulation/essais_metiers.py OutilPython --fois 100`

### T03. Modifier une page web

- **But** : Renommer un champ dans le HTML, le JavaScript et le CSS.
- **Exemple de demande** : « Renomme le champ tension en tension_max dans toute la page. »
- **Ce qui change à chaque essai** : les noms, les valeurs, la taille des fichiers, les autres fichiers lus, l'erreur du modèle
- **Réussi si** : chaque fichier contient la bonne correction, sans oubli
- **Métiers** : Développeur Python, Développeur web
- **Relancer** : `python simulation/essais_metiers.py PageWeb --fois 100`

### T04. Corriger du C embarqué

- **But** : Un délai donné en secondes et utilisé en millisecondes.
- **Exemple de demande** : « La tache TRACTION n'attend presque pas : le delai est en secondes, la fonction attend des millisecondes. Mets le delai en millisecondes, avec l'unite dans le nom. »
- **Ce qui change à chaque essai** : les noms, les valeurs, la taille des fichiers, les autres fichiers lus, l'erreur du modèle
- **Réussi si** : chaque fichier contient la bonne correction, sans oubli
- **Métiers** : Développeur embarqué
- **Relancer** : `python simulation/essais_metiers.py CodeEmbarque --fois 100`

### T05. Changer un déploiement

- **But** : Un port à changer dans le YAML, le script PowerShell et la notice.
- **Exemple de demande** : « Le service passe du port 7097 au port 6024. Change le deploiement. »
- **Ce qui change à chaque essai** : les noms, les valeurs, la taille des fichiers, les autres fichiers lus, l'erreur du modèle
- **Réussi si** : chaque fichier contient la bonne correction, sans oubli
- **Métiers** : Ingénieur DevOps, Ingénieur CI, Ingénieur cloud Azure
- **Relancer** : `python simulation/essais_metiers.py Deploiement --fois 100`

### T06. Changer l'infrastructure Azure

- **But** : Une taille de machine, dans le modèle Bicep et deux fichiers de paramètres.
- **Exemple de demande** : « Passe le plan App Service de S1 a P0v3, en recette et en production. »
- **Ce qui change à chaque essai** : les noms, les valeurs, la taille des fichiers, les autres fichiers lus, l'erreur du modèle
- **Réussi si** : chaque fichier contient la bonne correction, sans oubli
- **Métiers** : Ingénieur DevOps, Ingénieur cloud Azure
- **Relancer** : `python simulation/essais_metiers.py Infrastructure --fois 100`

### T07. Changer un paramètre sur plusieurs sites

- **But** : Tous les sites changent, sauf ceux qui ont une dérogation.
- **Exemple de demande** : « Passe periode_ms de 652 a 71 sur tous les sites, sauf ceux en derogation. »
- **Ce qui change à chaque essai** : le nombre de sites (3 à 8), les dérogations, les valeurs, l'erreur du modèle
- **Réussi si** : tous les sites sont changés, sauf ceux en dérogation
- **Métiers** : Ingénieur configuration
- **Relancer** : `python simulation/essais_metiers.py ParametreSites --fois 100`

### T08. Écrire des tests depuis une spécification

- **But** : Chaque cas du tableau devient un test, avec la bonne valeur attendue.
- **Exemple de demande** : « Ecris les tests de la fonction arrondi d'apres metier/SPEC.md. »
- **Ce qui change à chaque essai** : le nombre de cas (3 à 9), le pas d'arrondi, l'erreur du modèle
- **Réussi si** : un test par cas du tableau, avec la valeur attendue
- **Métiers** : Développeur C# / .NET, Développeur Python, Ingénieur test
- **Relancer** : `python simulation/essais_metiers.py AjoutTests --fois 100`

### T09. Mettre à jour un document

- **But** : Une valeur citée deux fois dans un long document.
- **Exemple de demande** : « Dans le manuel, la vitesse limite passe de 472 a 201 km/h. »
- **Ce qui change à chaque essai** : la longueur (15 à 90 parties), la place des deux valeurs, l'erreur du modèle
- **Réussi si** : chaque fichier contient la bonne correction, sans oubli
- **Métiers** : Ingénieur configuration, Ingénieur exigences, Relecteur de documents, Chef de projet technique
- **Relancer** : `python simulation/essais_metiers.py MajDocument --fois 100`

### T10. Comparer deux configurations

- **But** : Donner tous les paramètres différents, et rien d'autre.
- **Exemple de demande** : « Quels parametres de metier/site.json different de metier/reference.json ? »
- **Ce qui change à chaque essai** : le nombre de paramètres (60 à 900) et d'écarts (2 à 12)
- **Réussi si** : la liste exacte, sans manque ni ajout
- **Métiers** : Ingénieur configuration, Analyste de données
- **Relancer** : `python simulation/essais_metiers.py EcartsConfig --fois 100`

### T11. Compter dans un gros journal

- **But** : Trouver le module qui a le plus d'erreurs, avec le bon nombre.
- **Exemple de demande** : « Quel module a le plus d'erreurs dans metier/fms.log, et combien ? »
- **Ce qui change à chaque essai** : le nombre de lignes (3 000 à 40 000), les modules, les erreurs
- **Réussi si** : le bon module et le bon nombre
- **Métiers** : Développeur Python, Développeur embarqué, Ingénieur DevOps, Ingénieur test, Analyste de données, Support logiciel
- **Relancer** : `python simulation/essais_metiers.py Journal --fois 100`

### T12. Traçabilité des exigences

- **But** : Donner toutes les exigences sans aucun essai.
- **Exemple de demande** : « Quelles exigences de metier/exigences.csv n'ont aucun essai dans metier/essais.csv ? »
- **Ce qui change à chaque essai** : le nombre d'exigences (80 à 700) et de manques (1 à 15)
- **Réussi si** : la liste exacte, sans manque ni ajout
- **Métiers** : Développeur embarqué, Ingénieur test, Ingénieur exigences
- **Relancer** : `python simulation/essais_metiers.py Exigences --fois 100`

### T13. Relire un document

- **But** : Trouver tous les défauts placés dans un document de quelques pages à plusieurs dizaines.
- **Exemple de demande** : « Relis metier/SPECIFICATION.md : phrases incompletes, renvois vides, mots en double. Donne les numeros de section. »
- **Ce qui change à chaque essai** : la longueur (20 à 160 sections), le nombre de défauts (2 à 8), leur place
- **Réussi si** : toutes les sections fautives, et aucune autre
- **Métiers** : Architecte logiciel, Ingénieur exigences, Relecteur de documents
- **Relancer** : `python simulation/essais_metiers.py RelireDocument --fois 100`

### T14. Relire un changement

- **But** : Trouver la ligne fautive dans le dernier commit.
- **Exemple de demande** : « Relis le dernier commit et signale les erreurs. »
- **Ce qui change à chaque essai** : la taille du changement, la place de la faute
- **Réussi si** : la ligne fautive est nommée
- **Métiers** : Développeur C# / .NET, Développeur Python, Développeur web, Développeur embarqué, Architecte logiciel, Ingénieur CI
- **Relancer** : `python simulation/essais_metiers.py RevueCode --fois 100`

### T15. Question d'architecture

- **But** : Lire plusieurs parties d'une vraie application .NET. Réussi si chaque fichier est arrivé en entier.
- **Exemple de demande** : « Comment une commande circule-t-elle entre les services ? Propose deux evolutions. »
- **Ce qui change à chaque essai** : les 3 à 7 fichiers lus, leur ordre
- **Réussi si** : le début et la fin de chaque fichier sont arrivés au modèle
- **Métiers** : Développeur C# / .NET, Développeur embarqué, Architecte logiciel
- **Relancer** : `python simulation/essais_metiers.py Architecture --fois 100`

### T16. Trouver un ticket par un mot

- **But** : Le bon numéro et la phrase exacte, parmi 30 à 300 tickets, parfois sur plusieurs pages.
- **Exemple de demande** : « Quel ticket parle du module A80 ? Donne son numero et la phrase exacte. »
- **Ce qui change à chaque essai** : le nombre de tickets (30 à 300), leur longueur, la place du mot, les pages, le total annoncé ou non
- **Réussi si** : le bon numéro et la phrase exacte
- **Métiers** : Développeur C# / .NET, Développeur web, Développeur embarqué, Ingénieur CI, Ingénieur configuration, Support logiciel, Chef de projet technique
- **Relancer** : `python simulation/essais_metiers.py ChercherTicket --fois 100`

### T17. Compter des tickets

- **But** : Le bon nombre et le plus ancien, même quand le serveur coupe sa liste sans le dire.
- **Exemple de demande** : « Combien de tickets sont a l'etat ferme avec une priorite basse, et quel est le plus ancien ? »
- **Ce qui change à chaque essai** : le nombre de tickets, les filtres, les pages, le total annoncé ou non
- **Réussi si** : le bon nombre et le bon ticket le plus ancien
- **Métiers** : Ingénieur test, Ingénieur exigences, Analyste de données, Support logiciel, Chef de projet technique
- **Relancer** : `python simulation/essais_metiers.py CompterTickets --fois 100`

### T18. Lire une valeur dans un wiki

- **But** : Les deux valeurs du tableau en vigueur, pas celles de l'ancien tableau.
- **Exemple de demande** : « D'apres le wiki, quels sont le delai par defaut et le maximum en vigueur pour l'operation Connexion du module maintenance ? »
- **Ce qui change à chaque essai** : la longueur de la page (8 à 60 parties), la place du tableau, l'ancien tableau présent une fois sur deux
- **Réussi si** : les deux valeurs en vigueur
- **Métiers** : Développeur Python, Développeur web, Architecte logiciel, Ingénieur DevOps, Ingénieur cloud Azure, Ingénieur configuration, Ingénieur exigences, Relecteur de documents, Support logiciel, Chef de projet technique
- **Relancer** : `python simulation/essais_metiers.py LireWiki --fois 100`

### T19. Trouver pourquoi la CI a échoué

- **But** : La ligne exacte de la cause, dans un journal de 150 à 4 000 lignes.
- **Exemple de demande** : « Pourquoi l'execution 89023 a-t-elle echoue ? »
- **Ce qui change à chaque essai** : la longueur du journal (150 à 4 000 lignes), le type d'erreur (C#, npm, pytest, Bicep, C), sa place
- **Réussi si** : la ligne exacte de la cause
- **Métiers** : Développeur C# / .NET, Ingénieur DevOps, Ingénieur CI, Ingénieur cloud Azure, Ingénieur test
- **Relancer** : `python simulation/essais_metiers.py CauseEchec --fois 100`

### T20. Réparer la CI

- **But** : Lire la cause sur le serveur, puis corriger la version dans tous les fichiers YAML.
- **Exemple de demande** : « L'execution 36322 a echoue. Trouve la cause et corrige la CI. »
- **Ce qui change à chaque essai** : le journal, les versions, le nombre de fichiers YAML (2 à 4), l'erreur du modèle
- **Réussi si** : la cause est trouvée, et tous les YAML ont la bonne version
- **Métiers** : Ingénieur DevOps, Ingénieur CI
- **Relancer** : `python simulation/essais_metiers.py ReparerCI --fois 100`
