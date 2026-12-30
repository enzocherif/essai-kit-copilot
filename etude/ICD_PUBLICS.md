# ICD publics, pour s'essayer sur de vrais documents

Aucun de ces documents n'est copié ici. Chacun garde ses propres conditions d'utilisation.

| Source | Contenu | Pourquoi c'est utile |
|---|---|---|
| [EULYNX, interfaces SCI](https://rail-research.europa.eu/?p=15161) | Ferroviaire, équipements au sol : signal, aiguille, détection des trains, passage à niveau | Un document générique et un par équipement, types de message, octets, identifiants |
| [SUBSET-027, 3.3.0](https://www.era.europa.eu/system/files/2023-01/sos3_index005_-_subset-027_v330.pdf) et [4.0.0](https://www.era.europa.eu/system/files/2023-09/index005_-_SUBSET-027_v400.pdf) | ERTMS, enregistrement juridique à bord | Deux versions du même document à comparer |
| [SUBSET-143](https://www.era.europa.eu/system/files/2023-09/index089_-_SUBSET-143_v100.pdf) | ERTMS, communication à bord | En-têtes, champs de bits, CRC |
| [Radar météo WSR-88D, 2620002](https://www.roc.noaa.gov/interface-control-documents.php) | Radar et son calculateur | Le même ICD, une version par an environ |
| [GPS, ICD officiels](https://www.gps.gov/technical/icwg/) et [anciennes versions](https://gps.gov/technical/icwg/old-versions) | Satellites et sol | Beaucoup de versions successives |
| [Registres Modbus de Victron](https://github.com/sfstar/hass-victron/tree/master/resources) | Énergie, 917 registres | Deux versions, en tableau |
| [ASTERIX](https://zoranbosnjak.github.io/asterix-specs/) | Données radar du contrôle aérien | Bit par bit, avec toutes les éditions |

## Premier essai réel

`documents.py` a comparé trois versions successives de l'ICD-GPS-240 (A, B, C), en PDF, sans IA. Il a par exemple trouvé qu'une plage passe de « 0 to 1024 » à « 0 to 1023 » entre B et C.

Ces documents ont montré des défauts que nos faux documents ne montraient pas : en-têtes de page pris pour des titres, annexe renumérotée, lignes identiques signalées à tort, texte simplement recoupé à la ligne, texte couché illisible. Les quatre premiers sont corrigés. Le texte couché est maintenant signalé avec sa page, à lire à la main.

## Essai sur EULYNX

Quinze interfaces ferroviaires, version de 2023 contre version de 2025 ou 2026. La vérité vient d'une lecture séparée, avec un autre outil (`pdftotext`), exigence par exigence.

| Mesure | Résultat |
|---|---|
| Exigences changées, ajoutées ou retirées, selon l'autre lecture | 1 403 |
| Signalées par `documents.py` sous leur identifiant | 1 373 |
| Écarts restants, regardés un par un | 30 |

Ces 30 écarts : 12 changements dans un tableau interne, signalés avec ce tableau ; 10 titres dont seul le numéro change, ignorés exprès ; 8 défauts de la lecture de contrôle. **Aucun changement de contenu manqué n'a été trouvé.** Dans l'autre sens, 5 exigences étaient signalées en plus : 3 sont de vrais changements de version, et 2 un indice (« N diag ») lu dans un autre ordre.

Exemples trouvés : dans le passage à niveau, la valeur `0x01` supprimée, `0x06` et `0x07` ajoutées, la version du protocole qui passe de `0x03` à `0x04`.

Ce qu'il a fallu corriger : les titres placés dans les tableaux, les tableaux placés dans une cellule, des exigences collées ensemble au changement de page, les exigences déplacées dans une section renommée (suivies maintenant par leur identifiant), et les noms dont seules les majuscules changent.

## Essai sur des documents jamais vus

L'outil n'avait pas été réglé sur ceux-ci.

- **Registres Victron, 3.50 contre 3.66** : 100 lignes ajoutées, 1 retirée, 26 changées, selon un programme séparé. `documents.py` les trouve toutes, sans fausse alerte. Il a fallu lui apprendre que ces fichiers `.xlsx` sont en fait du texte.
- **ICD radar 2620002Y** (une seule version) : converti proprement, tableaux d'octets compris.

- **ERTMS, SUBSET-027, 3.3.0 contre 4.0.0** : le document le plus difficile jusqu'ici, avec des tableaux qui continuent sur la page suivante sans bord. Au premier essai, 33 tableaux n'étaient pas rapprochés : signalés, mais à lire à la main. Après correction, il en reste 12. Contrôle par une lecture séparée (`pdftotext`) : les noms de variables ajoutés ou retirés sont tous dans le rapport, ou dans une section qu'il annonce comme nouvelle, à lire en entier. Il reste une dizaine de fausses alertes, dans un tableau dessiné différemment d'une version à l'autre.

**Limites.** L'outil a été corrigé sur ces mêmes quinze paires : le résultat sera sans doute un peu moins bon sur des documents jamais vus. Les schémas ne sont pas comparés. Pour l'ICD GPS, personne n'a relevé à la main tous les changements de ces trois versions : on ne sait donc pas combien ont pu être manqués. Un tableau sans traits verticaux est lu comme du texte, pas comme un tableau.
