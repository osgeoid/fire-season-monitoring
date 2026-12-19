"""Measure the grid trap of Chapter 7: whether Clip raster by mask layer and Clip raster by extent keep the cells of the
peat raster where they were, and the polygon route against the raster route once the polygons come from cells on the
source grid.

Needs `kabupaten` and `viirs_events` in the GeoPackage of FIRE_WORK (qgis/check_ch05.py).
Run with: python-qgis.bat -u qgis/check_ch07_grid.py
"""
import os
import sys
import tempfile
import time
from pathlib import Path

from osgeo import gdal
from qgis.core import QgsApplication, QgsProject, QgsRasterLayer, QgsVectorLayer

gdal.UseExceptions()
app = QgsApplication([], False)
app.initQgis()
sys.path.append(str(Path(QgsApplication.prefixPath()) / "python" / "plugins"))
from processing.core.Processing import Processing  # noqa: E402
import processing  # noqa: E402
Processing.initialize()

DATA = Path(__file__).resolve().parent.parent / "sample-data"
WORK = Path(os.environ.get("FIRE_WORK", Path(tempfile.gettempdir()) / "fire-season-monitoring"))
GPKG = (WORK / "kalteng.gpkg").as_posix()
OUT = WORK / "ch07grid"
OUT.mkdir(exist_ok=True)
for old in OUT.glob("*"):
    old.unlink()
P = QgsProject.instance()
kab = QgsVectorLayer(f"{GPKG}|layername=kabupaten", "kabupaten", "ogr")
ev = QgsVectorLayer(f"{GPKG}|layername=viirs_events", "viirs_events", "ogr")
P.addMapLayers([kab, ev])
SRC = str(DATA / "kalteng_peat_cifor.tif")
src = gdal.Open(SRC).GetGeoTransform()


def offsets(path, label):
    g = gdal.Open(path).GetGeoTransform()
    dc, dr = (g[0] - src[0]) / src[1], (g[3] - src[3]) / src[5]
    print(f"{label}: origin {g[0]:.6f}, {g[3]:.6f}; offset from the source grid {dc:.3f} columns, {dr:.3f} rows; "
          f"cell {g[1]:.10f} (source {src[1]:.10f})")


mask = str(OUT / "clip_mask.tif")
processing.run("gdal:cliprasterbymasklayer", {"INPUT": SRC, "MASK": kab, "NODATA": 255, "CROP_TO_CUTLINE": True,
                                              "KEEP_RESOLUTION": True, "OUTPUT": mask})
offsets(mask, "Clip raster by mask layer, keep resolution")
mask2 = str(OUT / "clip_mask_nocrop.tif")
processing.run("gdal:cliprasterbymasklayer", {"INPUT": SRC, "MASK": kab, "NODATA": 255, "CROP_TO_CUTLINE": False,
                                              "KEEP_RESOLUTION": True, "OUTPUT": mask2})
offsets(mask2, "Clip raster by mask layer, keep resolution, crop to cutline off")
ext = str(OUT / "clip_extent.tif")
e = kab.extent()
from qgis.core import QgsCoordinateTransform, QgsCoordinateReferenceSystem  # noqa: E402
tr = QgsCoordinateTransform(kab.crs(), QgsCoordinateReferenceSystem("EPSG:4326"), P)
e4326 = tr.transformBoundingBox(e)
processing.run("gdal:cliprasterbyextent", {"INPUT": SRC, "PROJWIN": f"{e4326.xMinimum()},{e4326.xMaximum()},{e4326.yMinimum()},"
                                           f"{e4326.yMaximum()} [EPSG:4326]", "NODATA": None, "OUTPUT": ext})
offsets(ext, "Clip raster by extent (province box)")

# raster route on each grid
fld = {}
for label, path in (("source", SRC), ("clip by mask", mask), ("clip by extent", ext)):
    smp = processing.run("native:rastersampling", {"INPUT": ev, "RASTERCOPY": QgsRasterLayer(path, label),
                                                   "COLUMN_PREFIX": "p_", "OUTPUT": "memory:"})["OUTPUT"]
    f = smp.fields().names()[-1]
    fld[label] = {x["fid"]: x[f] for x in smp.getFeatures()}
    print(f"Sample raster values on {label}: on peat {sum(v == 1 for v in fld[label].values())}")
base = fld["source"]
for label in ("clip by mask", "clip by extent"):
    diff = sum(1 for k, v in fld[label].items() if (v == 1) != (base[k] == 1))
    print(f"  {label} against the source: {diff} detections change side")

# polygon route from the clip by extent
poly = str(OUT / "peat_poly.gpkg")
processing.run("gdal:polygonize", {"INPUT": ext, "BAND": 1, "FIELD": "DN", "EIGHT_CONNECTEDNESS": False, "OUTPUT": poly})
only = processing.run("native:extractbyattribute", {"INPUT": QgsVectorLayer(poly, "p", "ogr"), "FIELD": "DN", "OPERATOR": 0,
                                                    "VALUE": 1, "OUTPUT": "memory:"})["OUTPUT"]
only = processing.run("native:reprojectlayer", {"INPUT": only, "TARGET_CRS": "EPSG:9489", "OUTPUT": "memory:"})["OUTPUT"]
sub = processing.run("native:subdivide", {"INPUT": only, "MAX_NODES": 256, "OUTPUT": "memory:"})["OUTPUT"]
sub = processing.run("native:multiparttosingleparts", {"INPUT": sub, "OUTPUT": "memory:"})["OUTPUT"]
v = processing.run("qgis:checkvalidity", {"INPUT_LAYER": sub, "METHOD": 2, "VALID_OUTPUT": "memory:",
                                          "INVALID_OUTPUT": "memory:", "ERROR_OUTPUT": "memory:"})
print(f"polygons from the clip by extent: {only.featureCount()}; subdivided {sub.featureCount()}, invalid (GEOS) {v['INVALID_COUNT']}")
sub = processing.run("native:fixgeometries", {"INPUT": sub, "METHOD": 1, "OUTPUT": "memory:"})["OUTPUT"]
processing.run("native:createspatialindex", {"INPUT": sub})
t = time.perf_counter()
j = processing.run("native:joinattributesbylocation", {"INPUT": ev, "PREDICATE": [0], "JOIN": sub, "JOIN_FIELDS": [],
                                                        "METHOD": 2, "DISCARD_NONMATCHING": True, "PREFIX": "",
                                                        "OUTPUT": "memory:"})["OUTPUT"]
inpoly = {x["fid"] for x in j.getFeatures()}
onr = {k for k, v in base.items() if v == 1}
print(f"Join by location on these polygons: {len(inpoly)} on peat, {time.perf_counter() - t:.1f} s; "
      f"raster only {len(onr - inpoly)}, polygons only {len(inpoly - onr)}")
