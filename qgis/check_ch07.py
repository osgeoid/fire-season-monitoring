"""Measure what Chapter 7 states: the peat map prepared for overlay, peat area per kabupaten by two routes, VIIRS
detections and fire events on peat by sampling the raster and again through peat polygons (whole and subdivided),
and land cover at the detections.

Needs `kabupaten` and `viirs_events` in the GeoPackage of FIRE_WORK (qgis/check_ch01.py to qgis/check_ch05.py).
Run with: python-qgis.bat -u qgis/check_ch07.py
"""
import os
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

from qgis.core import (QgsApplication, QgsDistanceArea, QgsExpression, QgsFeatureRequest, QgsProject, QgsRasterLayer,
                       QgsVectorLayer)

app = QgsApplication([], False)
app.initQgis()
sys.path.append(str(Path(QgsApplication.prefixPath()) / "python" / "plugins"))
from processing.core.Processing import Processing  # noqa: E402
import processing  # noqa: E402
Processing.initialize()

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "sample-data"
WORK = Path(os.environ.get("FIRE_WORK", Path(tempfile.gettempdir()) / "fire-season-monitoring"))
GPKG = (WORK / "kalteng.gpkg").as_posix()
OUT = WORK / "ch07"
OUT.mkdir(exist_ok=True)
for old in OUT.glob("*"):          # outputs of an earlier run: Polygonize appends to an existing GeoPackage
    old.unlink()
P = QgsProject.instance()


def layer(name):
    lay = QgsVectorLayer(f"{GPKG}|layername={name}", name, "ogr")
    assert lay.isValid(), name
    P.addMapLayer(lay)
    return lay


def n(lay, expr=None):
    req = QgsFeatureRequest(QgsExpression(expr)) if expr else QgsFeatureRequest()
    return sum(1 for _ in lay.getFeatures(req))


def timed(label, alg, params):
    t = time.perf_counter()
    r = processing.run(alg, params)
    print(f"  {label}: {time.perf_counter() - t:.1f} s")
    return r


kab = layer("kabupaten")
ev = layer("viirs_events")
print("kabupaten", kab.featureCount(), kab.crs().authid(), "; viirs_events", n(ev), ev.crs().authid())

# --- 1. The peat map as it comes ---------------------------------------------------------------------------------
peat_src = QgsRasterLayer(str(DATA / "kalteng_peat_cifor.tif"), "peat")
dp = peat_src.dataProvider()
print(f"peat raster: {peat_src.width()} x {peat_src.height()}, {peat_src.crs().authid()}, cell "
      f"{peat_src.rasterUnitsPerPixelX():.7f} deg, type {dp.dataType(1)}, nodata {dp.sourceNoDataValue(1)}")

# cut to the province box on the source grid: Clip raster by extent keeps whole cells (Clip raster by mask layer moves
# the grid by a fraction of a cell, qgis/check_ch07_grid.py)
clip = str(OUT / "peat_kalteng.tif")
from qgis.core import QgsCoordinateReferenceSystem, QgsCoordinateTransform  # noqa: E402
e = QgsCoordinateTransform(kab.crs(), QgsCoordinateReferenceSystem("EPSG:4326"), P).transformBoundingBox(kab.extent())
timed("Clip raster by extent (province box, EPSG:4326)", "gdal:cliprasterbyextent",
      {"INPUT": peat_src, "PROJWIN": f"{e.xMinimum()},{e.xMaximum()},{e.yMinimum()},{e.yMaximum()} [EPSG:4326]",
       "NODATA": None, "OUTPUT": clip})
peat = QgsRasterLayer(clip, "peat_kalteng")
print(f"clipped: {peat.width()} x {peat.height()}, {peat.crs().authid()}")
hist = processing.run("native:rasterlayeruniquevaluesreport", {"INPUT": peat, "BAND": 1,
                                                                "OUTPUT_TABLE": "memory:"})
print("unique values report fields:", hist["OUTPUT_TABLE"].fields().names())
vals = {f[0]: tuple(f.attributes()[1:]) for f in hist["OUTPUT_TABLE"].getFeatures()}
print("unique values (value: other columns):", vals)

# warp to the project CRS for an equal-size cell, nearest neighbour
warp = str(OUT / "peat_kalteng_9489.tif")
timed("Warp (reproject) to EPSG:9489, 125 m, nearest", "gdal:warpreproject",
      {"INPUT": clip, "SOURCE_CRS": None, "TARGET_CRS": "EPSG:9489", "RESAMPLING": 0, "NODATA": 255,
       "TARGET_RESOLUTION": 125, "DATA_TYPE": 0, "OUTPUT": warp})
peat9489 = QgsRasterLayer(warp, "peat_9489")
hist2 = processing.run("native:rasterlayeruniquevaluesreport", {"INPUT": peat9489, "BAND": 1, "OUTPUT_TABLE": "memory:"})
vals2 = {f[0]: tuple(f.attributes()[1:]) for f in hist2["OUTPUT_TABLE"].getFeatures()}
print("unique values in EPSG:9489 (value: other columns):", vals2)

# --- 2. Peat area per kabupaten, two routes ------------------------------------------------------------------------
t = time.perf_counter()
zh = processing.run("native:zonalhistogram", {"INPUT_RASTER": peat9489, "RASTER_BAND": 1, "INPUT_VECTOR": kab,
                                              "COLUMN_PREFIX": "HISTO_", "OUTPUT": "memory:"})["OUTPUT"]
print(f"Zonal histogram on the EPSG:9489 raster: {time.perf_counter() - t:.1f} s; fields {zh.fields().names()[-3:]}")
cell_km2 = 125 * 125 / 1e6
raster_km2 = {}
for f in zh.getFeatures():
    p1 = f["HISTO_1"] or 0
    p0 = f["HISTO_0"] or 0
    raster_km2[f["kabupaten"]] = (p1 * cell_km2, (p0 + p1) * cell_km2)

poly = str(OUT / "peat_polygons.gpkg")
timed("Polygonize (raster to vector), source grid", "gdal:polygonize",
      {"INPUT": clip, "BAND": 1, "FIELD": "DN", "EIGHT_CONNECTEDNESS": False, "OUTPUT": poly})
pl = QgsVectorLayer(poly, "peat_polygons", "ogr")
print("polygons:", pl.featureCount(), "; DN values", Counter(f["DN"] for f in pl.getFeatures()))
only = processing.run("native:extractbyattribute", {"INPUT": pl, "FIELD": "DN", "OPERATOR": 0, "VALUE": 1,
                                                    "OUTPUT": "memory:"})["OUTPUT"]
only9489 = processing.run("native:reprojectlayer", {"INPUT": only, "TARGET_CRS": "EPSG:9489", "OUTPUT": "memory:"})["OUTPUT"]
verts = sum(f.geometry().constGet().nCoordinates() for f in only9489.getFeatures())
print(f"peat polygons (DN 1): {only9489.featureCount()}, vertices {verts}")
inter = processing.run("native:intersection", {"INPUT": only9489, "OVERLAY": kab, "INPUT_FIELDS": ["DN"],
                                               "OVERLAY_FIELDS": ["kabupaten"], "OUTPUT": "memory:"})["OUTPUT"]
da = QgsDistanceArea()
da.setSourceCrs(inter.crs(), P.transformContext())
da.setEllipsoid("EPSG:7019")
poly_km2, ell_km2 = Counter(), Counter()
for f in inter.getFeatures():
    poly_km2[f["kabupaten"]] += f.geometry().area() / 1e6
    ell_km2[f["kabupaten"]] += da.measureArea(f.geometry()) / 1e6
print("peat km2 per kabupaten: raster cells (EPSG:9489, 125 m) | polygons planar EPSG:9489 | polygons ellipsoidal | share of kabupaten (raster)")
for k in sorted(raster_km2, key=lambda k: -raster_km2[k][0]):
    r, tot = raster_km2[k]
    print(f"  {k}: {r:.0f} | {poly_km2[k]:.0f} | {ell_km2[k]:.0f} | {r / tot:.1%}")
tr = sum(v[0] for v in raster_km2.values())
tt = sum(v[1] for v in raster_km2.values())
print(f"  province: {tr:.0f} | {sum(poly_km2.values()):.0f} | {sum(ell_km2.values()):.0f} | {tr / tt:.1%} of {tt:.0f} km2")

# --- 3. Detections on peat by sampling the raster ------------------------------------------------------------------
t = time.perf_counter()
smp = processing.run("native:rastersampling", {"INPUT": ev, "RASTERCOPY": peat_src, "COLUMN_PREFIX": "peat_",
                                               "OUTPUT": "memory:"})["OUTPUT"]
print(f"Sample raster values (source peat raster in EPSG:4326, points in EPSG:9489): {time.perf_counter() - t:.1f} s; "
      f"new field {smp.fields().names()[-1]}")
FLD = smp.fields().names()[-1]
c = Counter(f[FLD] for f in smp.getFeatures())
total = smp.featureCount()
print(f"detections by peat value: {dict(c)}; on peat {c[1]} of {total} ({c[1] / total:.1%})")
bykab = Counter()
onkab = Counter()
for f in smp.getFeatures():
    bykab[f["kabupaten"]] += 1
    if f[FLD] == 1:
        onkab[f["kabupaten"]] += 1
print("detections on peat per kabupaten (on / all, share):")
for k, v in bykab.most_common():
    print(f"  {k}: {onkab[k]} / {v} ({onkab[k] / v:.1%})")

# --- 4. The same count through polygons: whole, then subdivided ------------------------------------------------------
val = processing.run("qgis:checkvalidity", {"INPUT_LAYER": only9489, "METHOD": 2, "VALID_OUTPUT": "memory:",
                                            "INVALID_OUTPUT": "memory:", "ERROR_OUTPUT": "memory:"})
print(f"peat polygons as polygonized: valid {val['VALID_COUNT']}, invalid {val['INVALID_COUNT']} (GEOS)")
t = time.perf_counter()
dis = processing.run("native:dissolve", {"INPUT": only9489, "FIELD": [], "OUTPUT": "memory:"})["OUTPUT"]
g = next(dis.getFeatures()).geometry()
print(f"dissolved peat: {time.perf_counter() - t:.1f} s, 1 feature, {g.constGet().numGeometries()} parts, "
      f"{g.constGet().nCoordinates()} vertices, valid {g.isGeosValid()}")
dis = processing.run("native:fixgeometries", {"INPUT": dis, "METHOD": 1, "OUTPUT": "memory:"})["OUTPUT"]
g = next(dis.getFeatures()).geometry()
print(f"dissolved and fixed: {g.constGet().numGeometries()} parts, valid {g.isGeosValid()}, area {g.area() / 1e6:.0f} km2")
t = time.perf_counter()
sub0 = processing.run("native:subdivide", {"INPUT": only9489, "MAX_NODES": 256, "OUTPUT": "memory:"})["OUTPUT"]
sub = processing.run("native:multiparttosingleparts", {"INPUT": sub0, "OUTPUT": "memory:"})["OUTPUT"]
print(f"Subdivide (max 256 vertices) then Multipart to singleparts: {sub0.featureCount()} -> {sub.featureCount()} features, "
      f"{time.perf_counter() - t:.1f} s; largest vertex count {max(f.geometry().constGet().nCoordinates() for f in sub.getFeatures())}")
for name, lay in (("subdivided", sub), ("polygonized", only9489)):
    for m, label in ((1, "QGIS"), (2, "GEOS")):
        v = processing.run("qgis:checkvalidity", {"INPUT_LAYER": lay, "METHOD": m, "VALID_OUTPUT": "memory:",
                                                  "INVALID_OUTPUT": "memory:", "ERROR_OUTPUT": "memory:"})
        print(f"  {name}: invalid by the {label} method {v['INVALID_COUNT']}")
sub = processing.run("native:fixgeometries", {"INPUT": sub, "METHOD": 1, "OUTPUT": "memory:"})["OUTPUT"]
only_fixed = processing.run("native:fixgeometries", {"INPUT": only9489, "METHOD": 1, "OUTPUT": "memory:"})["OUTPUT"]
print(f"  after Fix geometries: subdivided {sub.featureCount()}, polygonized {only_fixed.featureCount()}")
print(f"  largest polygon as polygonized: {max(f.geometry().constGet().nCoordinates() for f in only_fixed.getFeatures())} vertices")
processing.run("native:createspatialindex", {"INPUT": sub})
t = time.perf_counter()
jsub = processing.run("native:joinattributesbylocation", {"INPUT": ev, "PREDICATE": [0], "JOIN": sub, "JOIN_FIELDS": [],
                                                          "METHOD": 2, "DISCARD_NONMATCHING": True, "PREFIX": "",
                                                          "OUTPUT": "memory:"})["OUTPUT"]
print(f"  Join attributes by location, intersect, subdivided singleparts, fixed: {jsub.featureCount()} detections on peat, "
      f"{time.perf_counter() - t:.1f} s")
P.addMapLayer(sub)
sub.setName("peat_sub")
t = time.perf_counter()
ov = n(ev, "overlay_intersects('peat_sub')")
print(f"  overlay_intersects('peat_sub') as a filter: {ov}, {time.perf_counter() - t:.1f} s")

# which detections differ between the raster sample and the polygon join?
j = processing.run("native:joinattributesbylocation", {"INPUT": smp, "PREDICATE": [0], "JOIN": sub, "JOIN_FIELDS": [],
                                                        "METHOD": 2, "DISCARD_NONMATCHING": False, "PREFIX": "",
                                                        "NON_MATCHING": "memory:", "OUTPUT": "memory:"})
inpoly = {f["fid"] for f in j["OUTPUT"].getFeatures()} - {f["fid"] for f in j["NON_MATCHING"].getFeatures()}
onr = {f["fid"] for f in smp.getFeatures() if f[FLD] == 1}
print(f"  on peat by raster only {len(onr - inpoly)}, by polygons only {len(inpoly - onr)}")

# --- 5. Fire events on peat ------------------------------------------------------------------------------------------
share = {}
for f in smp.getFeatures():
    cid = f["CLUSTER_ID"]
    if cid is None:
        continue
    a, b = share.get(cid, (0, 0))
    share[cid] = (a + (f[FLD] == 1), b + 1)
ev_peat = {k for k, (a, b) in share.items() if a / b >= 0.5}
det_in_peat_ev = sum(share[k][1] for k in ev_peat)
print(f"events: {len(share)}; with at least half their detections on peat: {len(ev_peat)} ({len(ev_peat) / len(share):.1%}), "
      f"holding {det_in_peat_ev} of {sum(b for a, b in share.values())} detections in events")
for lim in (1000, 100):
    big = [k for k, (a, b) in share.items() if b >= lim]
    print(f"  events of {lim}+ detections: {len(big)}, on peat {sum(k in ev_peat for k in big)}")
allp = sum(1 for k, (a, b) in share.items() if a == b)
nonep = sum(1 for k, (a, b) in share.items() if a == 0)
print(f"  all detections on peat {allp}; none on peat {nonep}; mixed {len(share) - allp - nonep}")
noise_on = sum(1 for f in smp.getFeatures() if f["CLUSTER_ID"] is None and f[FLD] == 1)
noise = sum(1 for f in smp.getFeatures() if f["CLUSTER_ID"] is None)
print(f"  noise on peat: {noise_on} of {noise} ({noise_on / noise:.1%})")
for cid in (2139, 572, 2690, 22, 653):
    a, b = share[cid]
    print(f"  event {cid}: {a} of {b} on peat ({a / b:.1%})")

# --- 6. Land cover at the detections ------------------------------------------------------------------------------
lc = QgsRasterLayer(str(DATA / "kalteng_landcover_2020.tif"), "landcover")
t = time.perf_counter()
s2 = processing.run("native:rastersampling", {"INPUT": smp, "RASTERCOPY": lc, "COLUMN_PREFIX": "lc_",
                                              "OUTPUT": "memory:"})["OUTPUT"]
print(f"Sample raster values, land cover: {time.perf_counter() - t:.1f} s")
LC = s2.fields().names()[-1]
NAMES = {10: "tree cover", 20: "shrubland", 30: "grassland", 40: "cropland", 50: "built-up", 60: "bare",
         80: "permanent water", 90: "herbaceous wetland", 95: "mangroves", 0: "no data"}
cc = Counter((f[LC], f[FLD] == 1) for f in s2.getFeatures())
print("detections by land cover (all | on peat | off peat):")
for cls in sorted({k[0] for k in cc}, key=lambda c: -(cc[(c, True)] + cc[(c, False)])):
    on, off = cc[(cls, True)], cc[(cls, False)]
    print(f"  {cls} {NAMES.get(cls, '?')}: {on + off} ({(on + off) / total:.1%}) | {on} | {off}")

# --- 7. The slow routes, last: whole polygons as polygonized, and one dissolved feature --------------------------------
if os.environ.get("CH07_SLOW") == "1":
    for name, lay in (("polygons as polygonized, fixed", only_fixed), ("dissolved, one feature", dis)):
        processing.run("native:createspatialindex", {"INPUT": lay})
        print(f"  starting the join with {name} at {time.strftime('%H:%M:%S')}", flush=True)
        t = time.perf_counter()
        try:
            j = processing.run("native:joinattributesbylocation", {"INPUT": ev, "PREDICATE": [0], "JOIN": lay,
                                                                    "JOIN_FIELDS": [], "METHOD": 2, "DISCARD_NONMATCHING": True,
                                                                    "PREFIX": "", "OUTPUT": "memory:"})["OUTPUT"]
            print(f"  Join attributes by location, intersect, {name}: {j.featureCount()} detections on peat, "
                  f"{time.perf_counter() - t:.1f} s")
        except Exception as e:
            print(f"  join with {name} failed: {str(e)[:200]}")
