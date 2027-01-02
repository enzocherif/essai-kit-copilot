# Versions

## 15.0 (2 janvier 2027)

**Le prix dépend surtout du modèle, et Copilot oublie d'un chat à l'autre.** Cette version s'occupe des deux. [Les mesures](https://github.com/enzocherif/essai-kit-copilot/blob/main/etude/RESULTATS-15.md).

- **Le modèle est écrit dans chaque agent** : Haiku partout, Sonnet pour Expert et Verifier, jamais Opus. Choisir Eco suffit : dans VS Code, le chat quitte « Copilot Fusion » et passe sur Haiku tout seul.
- **Nouveau : la mémoire.** Quand vous tranchez quelque chose que le code ne montre pas, Copilot l'écrit sous `# Decisions`, dans `.github/copilot-instructions.md`, et le suit dans les chats suivants. 8 choix respectés sur 12, contre 1 sans.
- **Nouveau : `bilan.py`**, le bilan du mois. Quel modèle a dépensé vos crédits, ce que coûtent les changements de modèle, et un calcul : le prix si le travail court passait à Haiku.
- **Règles de calcul** : Copilot finit par trois cas limites avec leur résultat, et demande si l'un d'eux est faux.
- **Conseil retiré** : faire écrire le plan par Expert puis le faire réaliser par Eco. Le calcul montre que c'est plus cher.
- **Guides réservés aux travaux qui en ont besoin** : Copilot en ouvrait un pour rien dans 5 tâches sur 8.
- **Ce qui ne change pas** : sur huit tâches de code ordinaires, à modèle égal, la boîte à outils ne fait rien économiser.

## 14.0 (2 janvier 2027)

Pour que la boîte à outils serve à toutes les équipes, quels que soient le langage, le service et le PC. **Mesurée sur 24 longues tâches avec Haiku : −15 % de crédits, sans gain de fiabilité** ([résultats](https://github.com/enzocherif/essai-kit-copilot/blob/main/etude/RESULTATS-HAIKU.md)). Elle a ensuite été corrigée d'après ces essais. La version corrigée a seulement été essayée avec Sonnet, sur cinq tâches : −10 %, trop peu pour conclure.

**Corrigé après l'étude et une relecture extérieure**

- **Absent ne veut plus dire retiré.** `documents.py comparer` montre d'abord les phrases qui disent quel document l'emporte. Dans l'étude, Copilot avait une fois ignoré plus de la moitié des trames, parce que le document du projet n'en parlait pas.
- **Plus de doublons sur un site** : ce qui crée ou envoie n'est jamais relancé en boucle. Dans l'étude, un script avait créé quatre fiches en trop.
- **Quand vous dites deux fois que c'est faux**, Copilot doit revenir à la source, pas répéter son explication.
- **Sécurité** : dans `temoin.py`, un nom de fichier piégé pouvait lancer une commande. `mcp_econome.py` refuse les outils que vous n'avez pas choisis.
- **`relire.py` refuse les fichiers Word, Excel et PDF** au lieu de les déclarer sans erreur. `chercher` trouve aussi les titres. `lire` ne peut plus remplir la conversation.
- **Retiré** : le choix automatique du modèle, expérimental et jamais mesuré, et une rubrique du guide que rien n'appelait.
- **Consignes plus claires**, avec moins de répétitions.

**Nouveau dans cette version**

- **Tests automatiques dans plus de langages** : Java et Kotlin (Maven, Gradle), C et C++ (CMake), Go, Rust, PHP, Ruby, Swift, Dart et Flutter, en plus de C#, Python et JavaScript. Une commande n'est gardée que si elle réussit sur votre PC. S'il manque un programme, l'installation le nomme. Si une commande échoue, elle en donne la raison.
- **Attendre un pipeline partout** : `attendre_ci.py` lit aussi GitHub, Azure DevOps et Jenkins. Il montre l'étape en échec, les lignes d'erreur du journal, puis sa fin. **À faire une fois** si le serveur est celui de votre entreprise : le nommer dans `GITLAB_HOST`, `GH_HOST` ou `AZURE_DEVOPS_URL`. Votre jeton ne part plus vers un serveur que vous n'avez pas nommé.
- **Nouveau : `apercu.py`** résume un gros fichier sans IA : journal, CSV, JSON, XML, Excel, fichier compressé ou dossier entier. Il donne les colonnes, les messages les plus fréquents et ce qui semble anormal, avec les numéros de ligne.
- **Nouveau : `guide.py`** donne à Copilot les commandes adaptées aux programmes de ce PC, pour la tâche en cours. Il remplace `long-tasks.md`. Pour vous : `guide.py pc` dit ce que ce PC sait faire et quoi installer.
- **Consignes allégées d'après un premier essai avec un vrai modèle** (version 13.1, cinq tâches). Copilot relisait moins avec la boîte à outils, mais **écrivait 32 % de plus**, et l'écrit est le plus cher. Les consignes qui le faisaient vérifier deux fois ou étudier un programme avant de s'en servir sont parties. Dans l'étude, il écrit encore autant que sans elle.
- **`temoin.py noter` se règle en une commande**, et `attendre_ci.py` est proposé dès qu'une merge request est bloquée.
- **Deux révisions d'un même message** : `documents.py comparer` compare chacune et dit de quel document elle vient. Une très longue comparaison est coupée, le reste est dans un fichier.
- **Une spécification l'emporte sur le code.** Avant, la consigne « suivre le code » ne faisait pas la différence avec un simple README.
- **Tableaux de PDF mieux lus** : cases à plusieurs lignes, tableaux coupés par un saut de page.
- **Si votre entreprise interdit les serveurs MCP ou les hooks**, l'installation le signale (sous Windows) au lieu de laisser croire que tout marche.

## 13.1 (29 décembre 2026)

Après la relecture de deux relecteurs extérieurs (des agents d'IA) et des essais sur de vrais documents. **Pas encore mesurée avec un vrai modèle.**

- **Nouveau : `temoin.py`** rejoue votre programme sur d'anciens fichiers et ne montre que les résultats qui changent. Utile pour un parseur partagé entre plusieurs projets.
- **`attendre_ci.py`** rend la main une minute après le premier échec, sans attendre la fin de tout le pipeline.
- **`documents.py`** : suivi des exigences par identifiant, vrais PDF, exports texte nommés `.xlsx`.
- **`installer.py --perso`** garde tout sur votre PC, hors des commits de l'équipe. **`--sans-tests`** installe sans essayer vos tests. La fin de l'installation dit clairement si le contrôle final est actif.
- **`--check`** contrôle aussi la lecture des PDF et le jeton GitLab.
- L'agent peut de nouveau choisir un skill quand la tâche le demande.

## 13.0 (28 décembre 2026)

Pour les longues tâches. **Pas encore mesurée avec un vrai modèle.**

- **Spécifications en Word, Excel ou PDF** : `documents.py` les convertit une fois, puis cherche et compare sans IA, par document ou par dossier entier. Il reconnaît les colonnes renommées et les messages renommés, suit chaque exigence par son identifiant quand il y en a un, et dit ce qu'il n'a pas pu comparer. Dans un PDF, les tableaux sont moins sûrs que dans un Word. Pour les PDF : `python -m pip install pdfplumber`.
- **Attendre la CI sans dépenser** : `attendre_ci.py` attend la fin du pipeline GitLab, puis ne montre que les travaux en échec. Il faut un jeton `read_api` dans la variable `GITLAB_TOKEN`.
- **Sites web** : chercher d'abord une adresse qui donne les données, et n'ouvrir un navigateur que pour le reste.
- Ces conseils sont dans `long-tasks.md`, lu seulement quand il sert.
- **Moins de boucles** : après deux échecs d'une même idée, en changer. Avant de dire « fini », reprendre la demande point par point.

## 12.0 (28 décembre 2026)

Corrigée d'après des essais avec Haiku et Sonnet, sur un vrai compte Copilot.

- **Longues conversations avec Haiku** : au-delà de 100 000 tokens, Haiku coûte cinq fois plus cher. L'installateur règle Copilot en ligne de commande pour qu'il résume la conversation avant (`contextTier`, dans `.copilot/settings.json` de votre dossier personnel). Dans VS Code, le choix se fait dans la liste des modèles : 100K.
- **Moins d'allers-retours** : les règles demandent de grouper les lectures, les modifications et les tests. Avec Haiku, sur du code, la version 11 ne faisait gagner que 3 %.
- **Deuxième alerte de longueur**, à 90 000 tokens, juste avant que le prix de Haiku ne monte.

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

- Filtre MCP, contrôle final, agents par domaine, diagnostic.
