# Au travail : les trois premières choses à faire

## 1. Savoir où partent vos crédits (2 minutes, aucun crédit)

Dans le dossier de la boîte à outils, avant d'installer quoi que ce soit :

```
python diagnostic.py --jours 30
```

Il affiche des chiffres, des conseils et des noms d'outils ou de modèles : ni code, ni question, ni nom de fichier. Si `python` n'est pas reconnu, essayer `py -3`.

« Aucune conversation » veut dire que Copilot tourne en mode **Local** sur ce PC, ou pas depuis assez longtemps.

## 2. Vérifier la relecture automatique des pull requests

**C'est le plus gros poste possible** : dans notre simulation d'une équipe de 7 personnes, elle prend environ 80 % des crédits quand elle est allumée au niveau par défaut.

Depuis le **28 septembre 2026**, le niveau par défaut est *Balanced* (environ 150 crédits en moyenne) au lieu de *Lite* (environ 25), sauf si *Lite* avait été choisi. Vous payez donc peut-être plus sans avoir rien changé.

**Vous-même** : photo de profil GitHub > **Copilot settings** > **Code review**.

- *Automatic Copilot code review* : éteint, ou allumé sans les nouveaux envois ni les brouillons.
- *Review effort level* : **Lite**.

**Un administrateur** :

| Niveau | Où |
|---|---|
| Entreprise | AI controls > Agents > Copilot code review |
| Organisation | Settings > Copilot > Code review |
| Dépôt | Settings > Copilot > Code review |
| Règles de branche | Rulesets > *Automatically request Copilot code review* : décocher les nouveaux envois et les brouillons |

Une règle posée par l'organisation l'emporte sur le réglage du dépôt ou le vôtre. Azure Repos a le même choix *Lite* ou *Balanced*, par projet et par dépôt.

Message à envoyer :

> Bonjour,
>
> Nous avons un budget de crédits Copilot limité, et je cherche ce qui le consomme. Depuis le 28 septembre, GitHub fait par défaut les relectures automatiques de pull requests au niveau « Balanced » : environ 150 crédits chacune, contre 25 en « Lite ».
>
> Pourrais-tu regarder deux choses dans Settings > Copilot > Code review ?
>
> 1. Le niveau par défaut : est-ce possible de le mettre sur « Lite » ? On garde « Balanced » à la demande pour les changements risqués.
> 2. La relecture à chaque nouvel envoi et celle des brouillons : est-ce possible de les couper ?
>
> Si tu as aussi le rapport d'usage Copilot du mois (CSV), il me permettrait de chiffrer le gain. Merci !

## 3. Chiffrer pour l'équipe

`python credits.py RAPPORT.csv` lit ce rapport et donne la part des relectures automatiques.

## 4. Vérifier le modèle vraiment utilisé

Si un modèle n'est pas ouvert à votre compte, Copilot peut en prendre un autre **sans le dire**. Après la première réponse d'un agent, passer la souris sous la réponse : le nom du modèle et les jetons s'affichent.
