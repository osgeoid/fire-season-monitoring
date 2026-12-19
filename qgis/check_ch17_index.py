"""A third follow-up to check_ch17.py: Subdivide and the spatial index.

1. Are the five Kalimantan provinces valid geometries? Does the union of Subdivide's pieces cover them?
2. Extract by location of the 2019 detections against the 5 provinces and against the 880 pieces, with and without a
   spatial index on the detections.

Plain Python with PyQGIS: python-qgis.bat -u qgis/check_ch17_index.py. Needs FIRE_WORK (kalteng.gpkg of Chapter 3).
"""
import os
import sys
import tempfile
import time
from pathlib import Path

from qgis.core import (QgsApplication, QgsGeometry, QgsProcessingContext, QgsProcessingFeedback, QgsProcessingUtils,
                       QgsProject, QgsVectorLayer)

app = QgsApplication([], False)
app.initQgis()
sys.path.append(str(Path(QgsApplication.prefixPath()) / "python" / "plugins"))
from processing.core.Processing import Processing  # noqa: E402
import processing  # noqa: E402

Processing.initialize()
HERE = Path(sys.argv[0]).resolve().parent
DATA = HERE.parent / "sample-data"
WORK = Path(os.environ.get("FIRE_WORK", Path(tempfile.gettempdir()) / "fire-season-monitoring"))
ctx = QgsProcessingContext()
ctx.setProject(QgsProject.instance())
fb = QgsProcessingFeedback()


def run(alg, params):
    t = time.perf_counter()
    r = processing.run(alg, params, context=ctx, feedback=fb, is_child_algorithm=True)
    return r, time.perf_counter() - t


def lay(out):
    return QgsProcessingUtils.mapLayerFromString(out, ctx)


kalimantan = QgsVectorLayer(str(DATA / "kalteng_boundaries.gpkg") +
                            "|layername=provinsi|subset=\"provinsi\" LIKE 'Kalimantan%'", "kalimantan", "ogr")
for f in kalimantan.getFeatures():
    g = f.geometry()
    errs = g.validateGeometry()
    print(f"{f['provinsi']}: GEOS valid {g.isGeosValid()}, {len(errs)} errors"
          f"{', first: ' + errs[0].what() if errs else ''}; parts {g.constGet().numGeometries()}")
sub = run("native:subdivide", {"INPUT": kalimantan, "MAX_NODES": 256, "OUTPUT": "TEMPORARY_OUTPUT"})[0]["OUTPUT"]
pieces = run("native:multiparttosingleparts", {"INPUT": sub, "OUTPUT": "TEMPORARY_OUTPUT"})[0]["OUTPUT"]
orig = QgsGeometry.unaryUnion([f.geometry().makeValid() for f in kalimantan.getFeatures()])
cut = QgsGeometry.unaryUnion([f.geometry() for f in lay(pieces).getFeatures()])
print(f"area, degrees²: the provinces (made valid) {orig.area():.6f}, the pieces {cut.area():.6f}; "
      f"in the provinces and not in the pieces {orig.difference(cut).area():.8f}; in the pieces and not in the "
      f"provinces {cut.difference(orig).area():.8f}")

work = WORK / "kalteng.gpkg"
snpp = QgsVectorLayer(f"{work.as_posix()}|layername=hotspots_snpp", "hotspots_snpp", "ogr")
noaa = QgsVectorLayer(f"{work.as_posix()}|layername=hotspots_noaa20", "hotspots_noaa20", "ogr")
season = '"date_wib" >= to_date(\'2019-01-01\') AND "date_wib" <= to_date(\'2019-12-31\')'
ins = [run("native:extractbyexpression", {"INPUT": l, "EXPRESSION": season, "OUTPUT": "TEMPORARY_OUTPUT"})[0]["OUTPUT"]
       for l in (snpp, noaa)]
merged = run("native:mergevectorlayers", {"LAYERS": ins, "CRS": "EPSG:9489", "OUTPUT": "TEMPORARY_OUTPUT"})[0]["OUTPUT"]
for label, area in (("the 5 provinces", kalimantan), (f"the {lay(pieces).featureCount()} pieces", pieces)):
    r, took = run("native:extractbylocation", {"INPUT": merged, "PREDICATE": [6], "INTERSECT": area,
                                               "OUTPUT": "TEMPORARY_OUTPUT"})
    print(f"Extract by location, no spatial index, against {label}: {took:.2f} s, {lay(r['OUTPUT']).featureCount():,}",
          flush=True)
r, t_idx = run("native:createspatialindex", {"INPUT": merged})
print(f"Create spatial index on the {lay(merged).featureCount():,} detections: {t_idx:.2f} s")
for label, area in (("the 5 provinces", kalimantan), (f"the {lay(pieces).featureCount()} pieces", pieces)):
    r, took = run("native:extractbylocation", {"INPUT": merged, "PREDICATE": [6], "INTERSECT": area,
                                               "OUTPUT": "TEMPORARY_OUTPUT"})
    print(f"Extract by location, with the spatial index, against {label}: {took:.2f} s, "
          f"{lay(r['OUTPUT']).featureCount():,}", flush=True)
