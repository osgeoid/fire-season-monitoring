"""Measure the tallies of Chapter 7 by the route the chapter gives the reader: Sample raster values, then Statistics by
categories by kabupaten, by fire event and by land cover class.

Needs `viirs_events` in the GeoPackage of FIRE_WORK (qgis/check_ch05.py).
Run with: python-qgis.bat -u qgis/check_ch07_stats.py
"""
import os, sys
from pathlib import Path
from qgis.core import QgsApplication, QgsVectorLayer, QgsRasterLayer
app = QgsApplication([], False); app.initQgis()
sys.path.append(str(Path(QgsApplication.prefixPath()) / "python" / "plugins"))
from processing.core.Processing import Processing
import processing
Processing.initialize()
W = os.environ["FIRE_WORK"]
DATA = Path(__file__).resolve().parent.parent / "sample-data"
ev = QgsVectorLayer(f"{W}/kalteng.gpkg|layername=viirs_events", "ev", "ogr")
peat = QgsRasterLayer(str(DATA / "kalteng_peat_cifor.tif"), "peat")
a = QgsApplication.processingRegistry().algorithmById("qgis:statisticsbycategories")
print(a.displayName(), "|", a.group(), "|", [(p.name(), p.description()) for p in a.parameterDefinitions()])
smp = processing.run("native:rastersampling", {"INPUT": ev, "RASTERCOPY": peat, "COLUMN_PREFIX": "peat_", "OUTPUT": "memory:"})["OUTPUT"]
r = processing.run("qgis:statisticsbycategories", {"INPUT": smp, "VALUES_FIELD_NAME": "peat_1", "CATEGORIES_FIELD_NAME": ["kabupaten"], "OUTPUT": "memory:"})["OUTPUT"]
print("fields", r.fields().names())
for f in sorted(r.getFeatures(), key=lambda f: -f["sum"])[:3]:
    print({k: f[k] for k in ("kabupaten", "count", "sum", "mean")})
e = processing.run("qgis:statisticsbycategories", {"INPUT": smp, "VALUES_FIELD_NAME": "peat_1", "CATEGORIES_FIELD_NAME": ["CLUSTER_ID"], "OUTPUT": "memory:"})["OUTPUT"]
rows = [f for f in e.getFeatures() if f["CLUSTER_ID"] is not None and str(f["CLUSTER_ID"]) != "NULL"]
print("event rows", e.featureCount(), "with an id", len(rows), "mean >= 0.5:", sum(f["mean"] >= 0.5 for f in rows), "sum count", sum(f["count"] for f in rows))
lc = QgsRasterLayer(str(DATA / "kalteng_landcover_2020.tif"), "lc")
s2 = processing.run("native:rastersampling", {"INPUT": smp, "RASTERCOPY": lc, "COLUMN_PREFIX": "lc_", "OUTPUT": "memory:"})["OUTPUT"]
l = processing.run("qgis:statisticsbycategories", {"INPUT": s2, "VALUES_FIELD_NAME": "peat_1", "CATEGORIES_FIELD_NAME": ["lc_1"], "OUTPUT": "memory:"})["OUTPUT"]
print("land cover rows", [(f["lc_1"], f["count"], f["sum"]) for f in sorted(l.getFeatures(), key=lambda f: -f["count"])])
