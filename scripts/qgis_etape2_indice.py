"""
qgis_etape2_indice.py
Étape 2 (version QGIS) : variables par bâtiment, statut qualité, scores et indice.

À lancer dans QGIS : Extensions > Console Python > Afficher l'éditeur > Ouvrir ce fichier > Exécuter.
Toutes les opérations utilisent les algorithmes de traitement natifs de QGIS.
Toutes les couches sont ramenées en Lambert-93 (EPSG:2154) avant tout calcul.
"""
import statistics
from collections import Counter
from pathlib import Path

from qgis import processing
from qgis.core import (QgsCoordinateReferenceSystem, QgsProject, QgsRasterLayer,
                       QgsVectorFileWriter, QgsVectorLayer)

# ---------------------------------------------------------------- paramètres
PROJET = Path(r"C:\Users\lucas\Documents\projets\toitures_favorables_larides_fecamp")
GPKG = PROJET / "data" / "raw" / "fecamp.gpkg"
COUCHE_BATIMENTS = "batiments_fecamp"
COUCHE_EAU = "eau_littorale"
COUCHE_BOIS = "forets_boit"   # couche locale de végétation BD TOPO ; None pour ignorer
FILTRE_BOIS = None                   # ex. "\"nature\" IN ('Forêt fermée de feuillus', 'Bois')" ; None si la couche est déjà filtrée
RASTER_PENTE = PROJET / "data" / "interim" / "pente_mns.tif"
RASTER_MNH = PROJET / "data" / "interim" / "mnh.vrt"
COUCHE_SORTIE = "batiments_indice"
L93 = QgsCoordinateReferenceSystem("EPSG:2154")

DECIMAL, ENTIER, TEXTE = 0, 1, 2     # types de champ de native:fieldcalculator
TMP = "TEMPORARY_OUTPUT"

# Expressions (seuils et sources : voir docs/methode.md)
STATUT = """
CASE
  WHEN "dist_eau_m" > 1000 THEN 'hors zone d''étude (> 1 km du rivage)'
  WHEN "surface_m2" < 20 THEN 'exclu : surface < 20 m²'
  WHEN "mnh_median" < 1 THEN 'exclu : absent du LiDAR'
  WHEN "ecart_h_m" IS NOT NULL AND abs("ecart_h_m") > 5 THEN 'exclu : incohérence BD TOPO / LiDAR'
  WHEN "pente_median" > 70 THEN 'exclu : pente non mesurable'
  WHEN "bois_id" IS NOT NULL THEN 'exclu : sous couvert boisé'
  ELSE 'retenu'
END"""
SCORES = {
    "s_pente": 'scale_linear("pente_median", 15, 45, 1, 0.3)',
    "s_hauteur": 'scale_linear("mnh_median", 0, 12, 0, 1)',
    "s_surface": 'scale_linear(ln("surface_m2"), ln(20), ln(500), 0, 1)',
    "s_eau": 'scale_linear("dist_eau_m", 1000, 2000, 1, 0)',
    "s_usage": """CASE
      WHEN "usage_1" = 'Résidentiel' THEN 0.5
      WHEN "usage_1" IN ('Indifférencié', 'Annexe') THEN 0.75
      WHEN "usage_1" IN ('Industriel', 'Commercial et services', 'Agricole', 'Religieux', 'Sportif') THEN 1
      ELSE 0.75 END""",
}
INDICE = """if("statut" = 'retenu',
  round(100 * ("s_pente" + "s_hauteur" + "s_surface" + "s_eau" + "s_usage") / 5, 1), NULL)"""

CHAMPS_CALCULES = ["surface_m2", "emprise_reduite", "pente_count", "pente_median", "mnh_median",
                   "ecart_h_m", "statut", "dist_eau_m", "indice", *SCORES]


# ---------------------------------------------------------------- outils
def run(alg, **params):
    return processing.run(alg, params)["OUTPUT"]


def couche(nom):
    lyr = QgsVectorLayer(f"{GPKG}|layername={nom}", nom, "ogr")
    if not lyr.isValid():
        raise RuntimeError(f"Couche introuvable dans {GPKG.name} : {nom}")
    print(f"  {nom} : {lyr.featureCount()} entités, SCR {lyr.crs().authid()}")
    return lyr


def en_l93(lyr):
    return lyr if lyr.crs() == L93 else run("native:reprojectlayer", INPUT=lyr, TARGET_CRS=L93, OUTPUT=TMP)


def champ(lyr, nom, formule, type_champ=DECIMAL):
    return run("native:fieldcalculator", INPUT=lyr, FIELD_NAME=nom, FIELD_TYPE=type_champ,
               FIELD_LENGTH=0 if type_champ != TEXTE else 80, FIELD_PRECISION=0,
               FORMULA=formule, OUTPUT=TMP)


def supprimer(lyr, noms):
    presents = [n for n in noms if lyr.fields().indexOf(n) >= 0]
    return run("native:deletecolumn", INPUT=lyr, COLUMN=presents, OUTPUT=TMP) if presents else lyr


def reparer(lyr):
    try:
        return run("native:fixgeometries", INPUT=lyr, METHOD=1, OUTPUT=TMP)  # Structure (QGIS >= 3.28)
    except Exception:
        return run("native:fixgeometries", INPUT=lyr, OUTPUT=TMP)


# ---------------------------------------------------------------- traitement
print("1. Lecture et passage en Lambert-93")
for chemin in (RASTER_PENTE, RASTER_MNH):
    r = QgsRasterLayer(str(chemin), chemin.name)
    print(f"  {chemin.name} : valide {r.isValid()}, SCR {r.crs().authid() or r.crs().description()}")
bat = en_l93(reparer(supprimer(couche(COUCHE_BATIMENTS), CHAMPS_CALCULES)))
eau = en_l93(couche(COUCHE_EAU))
n_initial = bat.featureCount()

print("2. Surface et emprise réduite de 1 m")
bat = champ(bat, "surface_m2", "area($geometry)")
bat = champ(bat, "emprise_reduite", "if(area(buffer($geometry, -1, join:='miter')) >= 1, 1, 0)", ENTIER)
reduits = run("native:geometrybyexpression", INPUT=bat, OUTPUT_GEOMETRY=0, WITH_Z=False, WITH_M=False,
              EXPRESSION="if(\"emprise_reduite\" = 1, buffer($geometry, -1, join:='miter'), $geometry)",
              OUTPUT=TMP)
reduits = reparer(reduits)

print("3. Statistiques de zone (pente, hauteur)")
reduits = run("native:zonalstatisticsfb", INPUT=reduits, INPUT_RASTER=str(RASTER_PENTE), RASTER_BAND=1,
              COLUMN_PREFIX="pente_", STATISTICS=[0, 3], OUTPUT=TMP)   # 0 = compte, 3 = médiane
reduits = run("native:zonalstatisticsfb", INPUT=reduits, INPUT_RASTER=str(RASTER_MNH), RASTER_BAND=1,
              COLUMN_PREFIX="mnh_", STATISTICS=[3], OUTPUT=TMP)
bat = run("native:joinattributestable", INPUT=bat, FIELD="cleabs", INPUT_2=reduits, FIELD_2="cleabs",
          FIELDS_TO_COPY=["pente_count", "pente_median", "mnh_median"], METHOD=1,
          DISCARD_NONMATCHING=False, PREFIX="", OUTPUT=TMP)
bat = champ(bat, "ecart_h_m", '"mnh_median" - "hauteur"')

print("4. Distance au trait de côte")
QgsProject.instance().addMapLayer(eau, False)  # couche de travail, non affichée
bat = champ(bat, "dist_eau_m",
            f"distance($geometry, aggregate(layer:='{eau.id()}', aggregate:='collect', expression:=$geometry))")

print("5. Couvert boisé")
if COUCHE_BOIS:
    bois = en_l93(couche(COUCHE_BOIS))
    if FILTRE_BOIS:
        bois = run("native:extractbyexpression", INPUT=bois, EXPRESSION=FILTRE_BOIS, OUTPUT=TMP)
    bois = champ(bois, "bois_id", "@id", ENTIER)
    bat = run("native:joinattributesbylocation", INPUT=bat, PREDICATE=[5], JOIN=bois,   # 5 = à l'intérieur
              JOIN_FIELDS=["bois_id"], METHOD=1, DISCARD_NONMATCHING=False, PREFIX="", OUTPUT=TMP)
else:
    bat = champ(bat, "bois_id", "NULL", ENTIER)

print("6. Statut, scores et indice")
bat = champ(bat, "statut", STATUT, TEXTE)
for nom, formule in SCORES.items():
    bat = champ(bat, nom, formule)
bat = champ(bat, "indice", INDICE)
bat = champ(bat, "classe", """CASE
  WHEN "indice" IS NULL THEN 'Non évalué'
  WHEN "indice" >= 75 THEN 'Très favorable'
  WHEN "indice" >= 60 THEN 'Favorable'
  ELSE 'Peu favorable' END""", TEXTE)
bat = supprimer(bat, ["bois_id"])

print("7. Écriture")
opts = QgsVectorFileWriter.SaveVectorOptions()
opts.driverName = "GPKG"
opts.layerName = COUCHE_SORTIE
opts.actionOnExistingFile = QgsVectorFileWriter.CreateOrOverwriteLayer
res = QgsVectorFileWriter.writeAsVectorFormatV3(bat, str(GPKG), QgsProject.instance().transformContext(), opts)
if res[0] != QgsVectorFileWriter.NoError:
    raise RuntimeError(f"Écriture impossible : {res[1]}")
sortie = QgsVectorLayer(f"{GPKG}|layername={COUCHE_SORTIE}", COUCHE_SORTIE, "ogr")
QgsProject.instance().addMapLayer(sortie)

QgsProject.instance().removeMapLayer(eau.id())
bat = supprimer(bat, ["fid"])  # le GeoPackage attribue ses propres identifiants
if bat.featureCount() != n_initial:
    raise RuntimeError(f"{bat.featureCount()} entités au lieu de {n_initial} : doublons créés")

# ---------------------------------------------------------------- contrôles
def v(x):
    """Valeur Python, ou None si le champ est NULL (QVariant)."""
    return None if x is None or (hasattr(x, "isNull") and x.isNull()) else x


feats = [{n: v(f[n]) for n in ("statut", "indice", "usage_1", "surface_m2", "pente_count",
                                "pente_median", "mnh_median", "dist_eau_m")} for f in sortie.getFeatures()]
print(f"\nBâtiments : {len(feats)} (entrée : {n_initial})  SCR : {sortie.crs().authid()}")

ratios = [f["pente_count"] * 0.25 / f["surface_m2"] for f in feats
          if f["pente_count"] is not None and f["surface_m2"] and f["surface_m2"] > 200]
print(f"Contrôle tampon : emprise réduite / surface (bâtiments > 200 m²), médiane = {statistics.median(ratios):.2f}"
      " (attendu un peu sous 1)")

print("\nStatuts :")
for statut, n in Counter(f["statut"] for f in feats).most_common():
    print(f"  {statut:<40} {n:>6}  ({100 * n / len(feats):.1f} %)")

ind = sorted(f["indice"] for f in feats if f["indice"] is not None)
q = statistics.quantiles(ind, n=4)
print(f"\nIndice : n = {len(ind)}, min {ind[0]}, Q1 {q[0]:.1f}, médiane {q[1]:.1f}, Q3 {q[2]:.1f}, max {ind[-1]}")
print(f"  dont indice = 100 : {sum(1 for v in ind if v == 100)}")

dist = sorted(f["dist_eau_m"] for f in feats if f["dist_eau_m"] is not None)
print(f"Distance à l'eau : médiane {statistics.median(dist):.0f} m, max {dist[-1]:.0f} m")

print("\n10 premiers :")
top = sorted((f for f in feats if f["indice"] is not None), key=lambda f: f["indice"], reverse=True)[:10]
for f in top:
    print(f"  {f['indice']:>5}  {str(f['usage_1']):<24} {f['surface_m2']:>7.0f} m²  pente {f['pente_median']:>5.1f}°"
          f"  h {f['mnh_median']:>5.1f} m  eau {f['dist_eau_m']:>5.0f} m")
