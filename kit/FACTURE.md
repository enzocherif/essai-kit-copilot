# Réduire la facture Copilot

Du plus rentable au moins rentable. 1 crédit = 0,01 $.

## 1. Voir où partent vos crédits (2 minutes, gratuit)

```
python diagnostic.py --jours 30
```

Il lit les journaux de Copilot sur votre PC. Rien n'est envoyé. Il classe vos dépenses et donne un conseil pour chacune. Extrait d'un vrai résultat :

```
25 conversations, 164 appels au modele, 11.38 credits en 30 jours au plus.
Ce mois-ci : 11 credits sur 12 800 (0% du plafond).

Quoi changer, du plus utile au moins utile
1. Catalogue d'outils et de serveurs MCP
   paye 3.80 (33%), economie possible : environ 2.11 (19%)
   -> Prendre l'agent Eco ou un agent specialise.
2. Texte paye deux fois (cache perdu)
   paye 0.94 (8%), economie possible : environ 0.94 (8%)
```

- Autre plafond : `--plafond 3900`.
- `python` inconnu ? Essayer `py -3`.
- « Aucune conversation » : Copilot tourne en mode **Local** sur ce PC, ou n'a pas servi.

**Le bilan du mois** : `python bilan.py`. Il donne la part de chaque modèle, et le prix calculé si le travail facile passait à Haiku. C'est un calcul, pas une mesure.

## 2. Vérifier la relecture automatique des pull requests

**C'est peut-être votre plus gros poste, et il ne se voit pas sur votre PC.**

| Niveau | Coût moyen d'une relecture, selon GitHub |
|---|---|
| *Lite* | environ 25 crédits |
| *Balanced* | environ **150 crédits** |
| *Max* | environ 1 000 crédits |

*Balanced* est le réglage par défaut depuis le **28 septembre 2026**, sauf si *Lite* avait été choisi. Vous payez donc peut-être plus sans avoir rien changé.

**Qui paie ?** Si l'administrateur n'a rien choisi : l'organisation à partir du **30 décembre 2026**. Avant cette date : l'auteur de la pull request.

**Régler pour vous** : photo de profil GitHub > **Copilot settings** > **Code review**. Choisir **Lite**, et couper la relecture des nouveaux envois et des brouillons.

**Régler pour tous** (administrateur) :

| Niveau | Où |
|---|---|
| Entreprise | AI controls > Agents > Copilot code review |
| Organisation, dépôt | Settings > Copilot > Code review |
| Règles de branche | Rulesets > *Automatically request Copilot code review* |

La règle de l'organisation l'emporte sur la vôtre. Azure Repos a le même choix, par projet et par dépôt.

<details>
<summary>Message prêt à envoyer à l'administrateur</summary>

> Bonjour,
>
> Je cherche ce qui consomme nos crédits Copilot. Depuis le 28 septembre, GitHub fait par défaut les relectures automatiques de pull requests au niveau « Balanced » : environ 150 crédits chacune, contre 25 en « Lite ».
>
> Pourrais-tu regarder trois choses dans Settings > Copilot > Code review ?
>
> 1. Le niveau par défaut : est-ce possible de le mettre sur « Lite » ? On garde « Balanced » à la demande pour les changements risqués.
> 2. La relecture à chaque nouvel envoi et celle des brouillons : est-ce possible de les couper ?
> 3. Qui paie ces relectures : la personne ou l'organisation ? À partir du 30 décembre 2026, c'est l'organisation si rien n'est choisi.
>
> Si tu as aussi le rapport d'usage Copilot du mois (CSV), il me permettrait de chiffrer le gain. Merci !

`python credits.py RAPPORT.csv` lit ce rapport et donne la part des relectures.

</details>

## 3. Choisir le bon modèle

Un modèle fort coûte **20 à 40 fois** plus par mot qu'un modèle rapide.

| Usage | Modèle | Entrée | Relu du cache | Sortie |
|---|---|---|---|---|
| Tous les jours | **Claude Haiku 5.5** ou GPT-6 Luna | 0,10 | 0,01 | 0,50 |
| Entre les deux | GPT-6.1 Terra | 1 | 0,05 | 5 |
| Difficile | **Claude Sonnet 5.5** ou GPT-6.2 Sol | 2 | 0,10 | 10 |
| Après un échec | Claude Opus 5.5 | 4 | 0,20 | 20 |
| À éviter par défaut | GPT-6.2 Astra, Claude Fable 5.2 | 8 | 0,40 et 0,20 | 40 |

<sub>Dollars par million de tokens (un token : environ trois quarts de mot). Page « Models and pricing » de GitHub, copie du 10 décembre 2026. Au-delà de 100 000 tokens dans une même conversation, Haiku passe à un tarif 5 fois plus cher. À revérifier, ces prix changent souvent.</sub>

- **Le modèle est écrit dans l'agent** : Eco et les agents par domaine prennent Haiku, Expert et Verifier prennent Sonnet. Jamais Opus sans que vous le choisissiez.
- **Si vous étiez en Auto ou en Fusion** : choisir l'agent ne suffit peut-être pas. Regarder le nom du modèle sous la première réponse. S'il n'est pas bon, le choisir à la main.

**Quand NE PAS prendre Haiku**

| Situation | Pourquoi | Prendre |
|---|---|---|
| Règle métier subtile, sans exemple chiffré : dates, délais, arrondis, droits | Dans nos essais, les tests étaient verts et la règle était fausse. 12 essais sur 12 ont demandé au moins une relance | Expert, ou donner d'abord trois exemples avec leur résultat |
| Personne ne pourra vérifier le résultat, ni un test ni un coup d'œil | Une erreur passerait sans bruit | Expert |
| Architecture, changement qui traverse plusieurs parties | Une mauvaise décision coûte plus que des crédits | Expert |
| Vous avez dit deux fois « c'est faux » sur le même point | Haiku défend parfois son erreur | **Nouveau chat** avec Expert : la demande, le bon résultat, ce qui a échoué |
| Conversation de plus de 100 000 tokens | Haiku y coûte 5 fois plus | Nouveau chat, même modèle |
| Votre temps presse | Haiku a mis environ deux fois plus de temps sur la plus grosse tâche | Expert |

- **Effort de réflexion : bas pour une demande simple, normal sinon.** Avec Haiku et la boîte à outils, l'effort bas a fait passer l'économie de 27 à 38 % sur 60 demandes courtes, avec autant de bonnes réponses (59). Pas essayé sur de longues tâches. Le modèle écrit moins, et l'écrit est le plus cher.
- **Vérifier le nom du modèle** sous la réponse, avec la souris. Si le vôtre n'est pas ouvert à votre compte, Copilot peut en prendre un autre sans le dire.

## 4. Montrer moins d'outils

C'est ce que fait la boîte à outils : agent **Eco** ([notice](LISEZMOI.md)) et serveurs MCP au terminal ([MCP](MCP.md)).

Sans rien installer : dans **Configure Tools**, décocher ce qui ne sert pas (navigateur, notebooks, serveurs MCP).

## 5. Prendre de bonnes habitudes

| Fuite | Pourquoi ça coûte | Quoi faire |
|---|---|---|
| Conversation trop longue | Tout l'historique repart à chaque étape. Haiku coûte 5 fois plus au-delà de 100 000 tokens | Nouveau chat quand le sujet change, ou vers 50 000 tokens |
| Conversation trop courte | Chaque ouverture repaie le début au prix fort | Enchaîner les petites demandes liées |
| Cache perdu | Le texte déjà envoyé est repayé 10 à 20 fois plus cher | Choisir modèle, effort et outils **avant** de commencer |
| Gros fichiers, grosses sorties | Gardés jusqu'à la fin de la conversation | Agent **Donnees** pour les journaux et les CSV |
| Demande floue | Tout est à refaire | Donner un exemple du résultat attendu |
| Boucle | L'agent relance la même commande | L'arrêter, donner l'information qui manque |

**Une grosse tâche au meilleur prix** : un seul modèle du début à la fin. **Ne pas faire écrire le plan par Expert pour le faire réaliser par Eco** : le modèle cher lit alors tout le projet. Dans nos essais, le premier quart de ses appels a coûté plus que la tâche entière avec Haiku, 4 fois sur 5. Exception : une question courte à Expert, avec les faits utiles déjà dans le message.

## Et votre budget ?

- **Compris dans la licence** : 1 900 crédits par mois en Business, 3 900 en Enterprise.
- **Au-delà**, l'administrateur peut fixer un budget par personne. Une fois vide, Copilot s'arrête jusqu'au 1er du mois suivant. Les suggestions pendant la frappe restent gratuites.
- **Un gain qui reste sous le forfait ne fait pas baisser la facture.** Il laisse de la place pour utiliser un modèle fort plus souvent.

<sub>Sources, lues le 22 décembre 2026 : docs.github.com, pages « Agentic code review », « Optimizing your AI usage » et « Models and pricing ».</sub>
