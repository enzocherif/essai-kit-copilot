# ICD publics, pour s'essayer sur de vrais documents

Aucun de ces documents n'est copié ici. Chacun garde ses propres conditions d'utilisation.

| Source | Contenu | Pourquoi c'est utile |
|---|---|---|
| [EULYNX, interfaces SCI](https://rail-research.europa.eu/?p=15161) | Ferroviaire, équipements au sol : signal, aiguille, détection des trains, passage à niveau | Un document générique et un par équipement, types de message, octets, identifiants |
| [SUBSET-027, 3.3.0](https://www.era.europa.eu/system/files/2023-01/sos3_index005_-_subset-027_v330.pdf) et [4.0.0](https://www.era.europa.eu/system/files/2023-09/index005_-_SUBSET-027_v400.pdf) | ERTMS, enregistrement juridique à bord | Deux versions du même document à comparer |
| [SUBSET-143](https://www.era.europa.eu/system/files/2023-09/index089_-_SUBSET-143_v100.pdf) | ERTMS, communication à bord | En-têtes, champs de bits, CRC |
| [Radar météo WSR-88D, 2620002](https://www.roc.noaa.gov/interface-control-documents.php) | Radar et son calculateur | Le même ICD, une version par an environ |
| [GPS, ICD officiels](https://www.gps.gov/technical/icwg/) et [anciennes versions](https://gps.gov/technical/icwg/old-versions) | Satellites et sol | Beaucoup de versions successives |
| [ASTERIX](https://zoranbosnjak.github.io/asterix-specs/) | Données radar du contrôle aérien | Bit par bit, avec toutes les éditions |

## Premier essai réel

`documents.py` a comparé trois versions successives de l'ICD-GPS-240 (A, B, C), en PDF, sans IA. Il a par exemple trouvé qu'une plage passe de « 0 to 1024 » à « 0 to 1023 » entre B et C.

Ces documents ont montré des défauts que nos faux documents ne montraient pas : en-têtes de page pris pour des titres, annexe renumérotée, lignes identiques signalées à tort, texte simplement recoupé à la ligne, texte couché illisible. Les quatre premiers sont corrigés. Le texte couché est maintenant signalé avec sa page, à lire à la main.

## Essai sur EULYNX

- **Rien ne se perd à la conversion** : dans les 15 interfaces de 2025 et 2026 et une de 2023, les 2 777 exigences lues par un autre outil (`pdftotext`) se retrouvent toutes, chacune sur sa ligne.
- **Comparaison de SCI-LC (passage à niveau), 2023 contre 2025** : 53 tableaux comparés, aucun sans équivalent. Une lecture indépendante, exigence par exigence, n'a trouvé aucun changement manqué. Exemples trouvés : la valeur `0x01` supprimée, `0x06` et `0x07` ajoutées, la version du protocole qui passe de `0x03` à `0x04`.
- **Taille** : les deux documents font environ 23 000 tokens, le rapport des changements environ 2 500.

Pour y arriver, il a fallu corriger trois choses : les titres placés dans les tableaux, les tableaux placés dans une cellule, et des exigences collées ensemble au changement de page (16 cas).

**Limites.** Une seule paire EULYNX a été comparée. Pour l'ICD GPS, personne n'a relevé à la main tous les changements de ces trois versions : on ne sait donc pas combien ont pu être manqués. Un tableau sans traits verticaux est lu comme du texte, pas comme un tableau. ERTMS et le radar n'ont pas encore été essayés.
