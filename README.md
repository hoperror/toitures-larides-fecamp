# Toitures favorables à la nidification des goélands à Fécamp

Ce projet repère, bâtiment par bâtiment, les toitures de Fécamp (Seine-Maritime) qui présentent les caractéristiques recherchées par les goélands pour nicher. Il combine les données LiDAR HD et la BD TOPO de l'IGN dans un indice multicritère, dont chaque critère s'appuie sur une étude publiée. Toutes les données utilisées sont ouvertes.

![Carte des toitures favorables à Fécamp](outputs/carte_toitures_fecamp.png)

## Contexte

Ce projet s'inspire d'un travail entamé pendant mon alternance à la Région Hauts-de-France (Direction de la mer, des ports et du littoral). Ce travail visait à repérer les toitures favorables à la nidification des laridés sur un domaine portuaire, à partir d'un MNT, de données LiDAR, d'orthophotos et de couches de bâti. Il n'a pas été mené à terme et ses données ne sont pas publiques. Cette version est entièrement refaite, sur une autre commune, avec des données ouvertes et une méthode fondée sur la littérature.

**Pourquoi Fécamp.** La commune accueille une importante population de goélands nichant sur les toits. En 2024, le Groupe ornithologique normand (GONm) y a compté « au moins 340 couples » de goélands argentés. Depuis 2007, des goélands qui nichaient sur les falaises du cap Fagnet se reproduisent sur les toits de la ville (Le Guillou et al., 2014). Le cap Fagnet abrite aussi la seule colonie de mouettes tridactyles de Seine-Maritime, une espèce protégée.

**Question posée.** Quels bâtiments de Fécamp ont une toiture favorable à la nidification des goélands ?

**Espèces concernées.** L'indice concerne les goélands (argenté, marin, brun), qui nichent sur les toits. Il ne s'applique pas à la mouette tridactyle, qui niche sur des corniches de falaise ou de façade, des éléments que les données utilisées ne permettent pas de mesurer.

## Données

| Donnée | Producteur | Usage dans le projet |
|---|---|---|
| LiDAR HD : MNS et MNH, 50 cm | IGN | Pente des toits (MNS) et hauteur des bâtiments (MNH) |
| BD TOPO : `batiment` | IGN | Emprises, usage, hauteur de contrôle |
| BD TOPO : `limite_terre_mer`, `zone_de_vegetation` | IGN | Trait de côte, bâtiments sous couvert boisé |
| BD ORTHO | IGN | Vérification visuelle |

Les données IGN sont diffusées sous Licence Ouverte Etalab 2.0. Les couches BD TOPO ont été chargées par le flux WFS de la Géoplateforme en novembre 2026. Les dalles LiDAR HD ont été téléchargées avec l'extension QGIS PointCloudFR. Les données ne sont pas incluses dans le dépôt en raison de leur volume (voir « Reproduire l'analyse »).

## Zone d'étude

L'analyse porte sur les bâtiments situés à moins de 1 km du trait de côte. Cette distance s'appuie sur l'étude de Kroc et al. (2024) à Vancouver : « Slightly more than 93% of nests were observed within 1 km of water ».

Le trait de côte retenu est la limite des plus hautes eaux de la couche `limite_terre_mer` de la BD TOPO. Les limites administratives (limite transversale de la mer, limite de salure des eaux, limite des affaires maritimes) et la limite des plus basses eaux ont été écartées. Le trait des plus hautes eaux suit déjà les quais du port, il n'a donc pas été nécessaire d'ajouter les bassins portuaires.

## Méthode

### 1. Préparation des rasters

Les 29 dalles MNS et les 29 dalles MNH sont assemblées en rasters virtuels (VRT). La pente des toits est calculée sur le MNS, en degrés, par la méthode de Horn. La hauteur des bâtiments est lue dans le MNH, qui donne la hauteur au-dessus du sol. Le relief de la ville (vallée, plateau) ne fausse donc pas la mesure.

### 2. Variables par bâtiment

Pour chaque bâtiment, on calcule :
- **la surface** de l'emprise ;
- **la pente médiane** du toit ;
- **la hauteur médiane** du bâtiment ;
- **la distance** au trait de côte ;
- **l'usage**, repris de la BD TOPO (champ `usage_1`).

La pente et la hauteur sont mesurées sur l'emprise réduite de 1 m, pour ne pas compter les murs. Pour les bâtiments trop étroits, l'emprise complète est conservée. La médiane est préférée à la moyenne, car une cheminée ou un arbre en bord de toit la modifie peu.

### 3. Contrôle qualité

Avant le calcul de l'indice, chaque bâtiment reçoit un statut. Sont exclus :

| Motif d'exclusion | Règle |
|---|---|
| Surface trop faible | Moins de 20 m², soit moins de 80 pixels : mesure peu fiable |
| Absent du LiDAR | Hauteur LiDAR inférieure à 1 m (bâtiment démoli ou postérieur au vol) |
| Incohérence BD TOPO / LiDAR | Écart de hauteur supérieur à 5 m |
| Pente non mesurable | Pente médiane supérieure à 70° (mesure sur un mur) |
| Sous couvert boisé | Bâtiment entièrement inclus dans une forêt fermée ou un bois |

Ce contrôle a permis de repérer des bâtiments encore présents dans la BD TOPO alors qu'ils ont disparu sur le terrain, dont certains sont aujourd'hui couverts par la forêt.

### 4. Scores et indice

Chaque critère est transformé en score de 0 (défavorable) à 1 (favorable).

| Critère | Règle de score | Source |
|---|---|---|
| Pente | 1 jusqu'à 15°, puis baisse jusqu'à 0,3 à 45° | L'avantage du toit plat s'estompe vers 15° (Kroc et al., 2024). Les toits en pente restent occupés à Fécamp, d'où un score plancher (GONm, 2024) |
| Hauteur | De 0 à 1 entre 0 et 12 m | À Barcelone, la sélection des nids est liée à « a building height beyond 12 m » (Martín-Vélez et al., 2024) |
| Surface | Progression logarithmique entre 20 et 500 m² | Effet positif de la surface, avec des rendements décroissants (Kroc et al., 2024). Bornes exploratoires |
| Distance à l'eau | 1 jusqu'à 1 km, puis 0 à 2 km | Kroc et al. (2024). Dans la zone d'étude, ce critère vaut 1 pour tous les bâtiments |
| Usage | Résidentiel 0,5 ; annexe ou indifférencié 0,75 ; autres usages 1 | Le zonage résidentiel est moins attractif (Kroc et al., 2024). Valeurs exploratoires |

L'indice est la moyenne des cinq scores, ramenée sur 100. Les poids sont égaux, car aucune source ne permet de hiérarchiser les critères.

Ces études portent sur d'autres espèces de goélands que celles de Fécamp (goéland à ailes grises à Vancouver, goéland leucophée à Barcelone). Les principes qu'elles dégagent sont convergents : « Nests were mainly found on flat roofs or above a structure on the main roof » (Martín-Vélez et al., 2024) et « Building height is the most important built feature that predicts nest occurrence » (Kroc et al., 2024).

### 5. Classes

Pour la lecture, l'indice est regroupé en classes :

| Classe | Indice |
|---|---|
| Très favorable | 75 et plus |
| Favorable | De 60 à moins de 75 |
| Peu favorable | Moins de 60 |
| Non évalué | Bâtiment exclu par le contrôle qualité |

Ces seuils sont des repères de lecture et non des seuils biologiques. Le seuil de 60 correspond à peu près à la médiane de l'indice.

## Résultats

La zone d'étude compte 9 737 bâtiments, dont 6 330 évalués.

| Classe | Bâtiments | Part des bâtiments évalués |
|---|---|---|
| Très favorable | 595 | 9,4 % |
| Favorable | 3 347 | 52,9 % |
| Peu favorable | 2 388 | 37,7 % |
| Non évalué | 3 407 | |

L'indice varie de 41 à 100, avec une médiane de 61,7.

Les bâtiments les mieux classés sont surtout des bâtiments commerciaux et industriels proches du port, à toit plat ou presque plat, d'une hauteur de 11 à 21 m. Ce profil correspond à celui décrit dans la littérature.

À l'échelle de la commune, 90 % des bâtiments non évalués sont de petites constructions de moins de 20 m² (abris, garages, annexes).

## Contrôles de cohérence

- **Hauteurs.** La hauteur mesurée par le LiDAR est cohérente avec la hauteur renseignée dans la BD TOPO : l'écart médian est proche de 0 m, et la moitié des bâtiments ont un écart d'environ 1 m au plus. Le LiDAR fournit ainsi une hauteur fiable pour les bâtiments que la BD TOPO ne renseigne pas.
- **Pentes.** Les valeurs de pente ont été contrôlées visuellement sur des toits plats, des toits en pente et des bords de toit.
- **Classe « très favorable ».** Une vérification visuelle rapide de 10 bâtiments de cette classe, répartis dans la commune, sur la BD ORTHO : les 10 ont un toit plat ou peu pentu. Cet échantillon est trop petit pour calculer un taux d'erreur.

## Limites

- **L'indice décrit un potentiel, pas une présence.** Il identifie des toits aux caractéristiques favorables. Il ne dit pas que des goélands y nichent. Une validation avec des données de nids (par exemple les recensements du GONm) reste à faire.
- **Les éléments de toiture ne sont pas mesurés.** Les nids sont souvent placés contre des cheminées, des acrotères ou des trappes. Ce critère pourrait être estimé à partir du relief local du MNS, mais il n'a pas été intégré faute de méthode validée.
- **Plusieurs seuils sont exploratoires** : les bornes de surface, les valeurs d'usage, les seuils de classes et le poids égal des critères. Une analyse de sensibilité permettrait de mesurer leur effet sur le classement.
- **Le critère de distance à l'eau ne départage pas les bâtiments** dans la zone d'étude. Il joue le rôle d'un filtre.
- **Les dates des sources diffèrent.** Le vol LiDAR et la mise à jour de la BD TOPO ne sont pas simultanés. Des bâtiments récents ou démolis peuvent être mal évalués.
- **Le calage des emprises.** Les emprises BD TOPO peuvent être décalées d'environ 1 m par rapport au LiDAR, et un arbre qui surplombe un toit fausse la pente.

## Reproduire l'analyse

1. **Données.** Télécharger les dalles LiDAR HD MNS et MNH couvrant Fécamp avec l'extension QGIS PointCloudFR. Charger les couches BD TOPO `batiment`, `commune`, `limite_terre_mer` et `zone_de_vegetation` par le WFS de la Géoplateforme (`https://data.geopf.fr/wfs/ows`), les découper sur la commune et les enregistrer dans `data/raw/fecamp.gpkg`, en Lambert-93 (EPSG:2154).
2. **Rasters.** Dans QGIS, construire les rasters virtuels `data/interim/mns.vrt` et `data/interim/mnh.vrt` (Raster > Divers > Construire un raster virtuel), puis la pente `data/interim/pente_mns.tif` (Raster > Analyse > Pente, en degrés).
3. **Indice.** Ouvrir `scripts/qgis_etape2_indice.py` dans la console Python de QGIS, vérifier les paramètres en tête de fichier, puis l'exécuter. Le script crée la couche `batiments_indice` dans `fecamp.gpkg`.
4. **Carte.** Ouvrir `toitures_fecamp.qgz` et appliquer le style `docs/style_classes.qml`.

Logiciel : QGIS 3.x, avec les algorithmes de traitement natifs.

## Structure du dépôt

```
toitures_favorables_larides_fecamp/
├── README.md
├── toitures_fecamp.qgz            projet QGIS (chemins relatifs)
├── scripts/
│   └── qgis_etape2_indice.py      variables, contrôle qualité, scores, indice et classes
├── docs/
│   └── style_classes.qml          style des classes
├── outputs/
│   ├── carte_toitures_fecamp.png
│   └── carte_toitures_fecamp.pdf
└── data/                          non versionné (voir « Reproduire l'analyse »)
```

## Sources

- De Smet, G. et Morel, F. (2024). *Suivi des goélands nicheurs et des opérations de régulation sur les toits de la ville de Fécamp*. Groupe ornithologique normand, à la demande de la Ville de Fécamp. https://www.normandie.developpement-durable.gouv.fr/IMG/pdf/retour_bilan_2024_fecamp.pdf
- Kroc, E., Blight, L. K. et Cao, M. H. (2024). More than just a roof under their feet: How spatial and structural features of a coastal city predict nest site selection in the urban-nesting Glaucous-winged Gull (*Larus glaucescens*). *Ecological Modelling*, 496, 110819. https://doi.org/10.1016/j.ecolmodel.2024.110819
- Le Guillou, G. et al. (2014). Rapport du Groupe ornithologique normand sur les goélands nicheurs du littoral de Seine-Maritime. https://crbpo.mnhn.fr/IMG/pdf/le_guillou_et_al_2014.pdf
- LPO Normandie. Mouette tridactyle : effectifs et populations en Normandie. https://normandie.lpo.fr/oiseaux-de-normandie/inventaire-oiseaux-de-normandie-effectifs-et-populations/mouette-tridactyle/
- Martín-Vélez, V., Domingo, J., Cardador, L., Montalvo, T. et Navarro, J. (2024). Unravelling urban nesting site selection in an opportunistic gull: an integrated analysis of micro-spatial habitat and litter quantification. *European Journal of Wildlife Research*. https://doi.org/10.1007/s10344-024-01822-2
- IGN. BD TOPO, LiDAR HD, BD ORTHO. https://geoservices.ign.fr

## Auteur

Lucas Ravelonjaka, géomaticien. Portfolio : https://portfolio.lucas-sy-karen.eu

Code sous licence MIT. Données IGN sous Licence Ouverte Etalab 2.0.
