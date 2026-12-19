"""Measure what Chapter 11 says: the wind at each fire event, wedges downwind, and the people inside them.

1. Fire events of 100 detections or more (Chapter 6), one centroid per event.
2. The wind netCDF opened as two rasters (u10, v10: 612 bands, one per time), Sample raster values at the centroids,
   then the mean wind over each event's days with one Field Calculator expression; checked against numpy and against
   the mesh's own interpolation.
3. Create wedge buffers downwind: azimuth from the mean wind, width and radius fixed in advance.
4. People inside: Zonal statistics (sum) per wedge and on the dissolved wedges; a second route by rasterizing the
   dissolved wedges on the population grid. Sensitivity to radius and width.

Needs `viirs_events` in FIRE_WORK/kalteng.gpkg (qgis/check_ch05.py).
Run with: python-qgis.bat -u qgis/check_ch11.py
"""
import datetime as dt
import math
import os
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
from osgeo import gdal
from qgis.core import (QgsApplication, QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsGeometry,
                       QgsMeshDatasetIndex, QgsMeshLayer, QgsWkbTypes, QgsPointXY, QgsProject, QgsProperty, QgsRasterLayer,
                       QgsVectorLayer)

gdal.UseExceptions()
app = QgsApplication([], False)
app.initQgis()
sys.path.append(str(Path(QgsApplication.prefixPath()) / "python" / "plugins"))
from processing.core.Processing import Processing  # noqa: E402
import processing  # noqa: E402

Processing.initialize()
ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "sample-data"
WORK = Path(os.environ.get("FIRE_WORK", Path(tempfile.gettempdir()) / "fire-season-monitoring"))
GPKG = WORK / "kalteng.gpkg"
OUT = WORK / "ch11"
OUT.mkdir(parents=True, exist_ok=True)
for f in OUT.glob("*"):
    f.unlink()
WIND = DATA / "kalteng_era5_wind_2019.nc"
POP = DATA / "kalteng_population_2019.tif"
RADIUS, WIDTH, MIN_N = 50000, 45, 100
P = QgsProject.instance()

# --- 1. Events ------------------------------------------------------------------------------------------------------
ev = QgsVectorLayer(f"{GPKG.as_posix()}|layername=viirs_events", "viirs_events", "ogr")
only = processing.run("native:extractbyexpression", {"INPUT": ev, "EXPRESSION": '"CLUSTER_ID" IS NOT NULL',
                                                     "OUTPUT": "memory:"})["OUTPUT"]
agg = processing.run("native:aggregate", {"INPUT": only, "GROUP_BY": '"CLUSTER_ID"', "AGGREGATES": [
    {"aggregate": "first_value", "input": '"CLUSTER_ID"', "name": "event", "type": 2, "length": 0, "precision": 0},
    {"aggregate": "count", "input": '"fid"', "name": "n", "type": 2, "length": 0, "precision": 0},
    {"aggregate": "minimum", "input": '"date_wib"', "name": "first_day", "type": 14, "length": 0, "precision": 0},
    {"aggregate": "maximum", "input": '"date_wib"', "name": "last_day", "type": 14, "length": 0, "precision": 0},
    {"aggregate": "majority", "input": '"kabupaten"', "name": "kabupaten", "type": 10, "length": 0, "precision": 0}],
    "OUTPUT": "memory:"})["OUTPUT"]
hull = processing.run("native:convexhull", {"INPUT": agg, "OUTPUT": "memory:"})["OUTPUT"]
big = processing.run("native:extractbyexpression", {"INPUT": hull, "EXPRESSION": f'"n" >= {MIN_N}',
                                                    "OUTPUT": "memory:"})["OUTPUT"]
pts = processing.run("native:centroids", {"INPUT": big, "ALL_PARTS": False, "OUTPUT": "memory:"})["OUTPUT"]
print(f"fire events {hull.featureCount()}; with {MIN_N}+ detections {big.featureCount()}, holding "
      f"{sum(f['n'] for f in big.getFeatures()):,} detections; centroids {pts.featureCount()}")
spans = [(f["last_day"].toPyDate() - f["first_day"].toPyDate()).days + 1 for f in pts.getFeatures()]
print(f"  span in days: median {np.median(spans):.0f}, min {min(spans)}, max {max(spans)}; first day from "
      f"{min(f['first_day'].toPyDate() for f in pts.getFeatures())} to {max(f['first_day'].toPyDate() for f in pts.getFeatures())}")

# --- 2. Wind at each event --------------------------------------------------------------------------------------------
lay = {}
for var in ("u10", "v10"):
    lay[var] = QgsRasterLayer(f'NETCDF:"{WIND.as_posix()}":{var}', var, "gdal")
    print(f"raster {var}: valid {lay[var].isValid()}, {lay[var].crs().authid()}, {lay[var].bandCount()} bands; "
          f"band 1 '{lay[var].bandName(1)}', band 612 '{lay[var].bandName(612)}'")
t = time.perf_counter()
s1 = processing.run("native:rastersampling", {"INPUT": pts, "RASTERCOPY": lay["u10"], "COLUMN_PREFIX": "u_",
                                              "OUTPUT": "memory:"})["OUTPUT"]
s2 = processing.run("native:rastersampling", {"INPUT": s1, "RASTERCOPY": lay["v10"], "COLUMN_PREFIX": "v_",
                                              "OUTPUT": "memory:"})["OUTPUT"]
print(f"Sample raster values, twice: {time.perf_counter() - t:.1f} s; fields {len(s2.fields())}: "
      f"{s2.fields().names()[:8]} ... {s2.fields().names()[-2:]}")
SERIES = ("generate_series(day(\"first_day\" - to_date('2019-07-01')) * 4 + 1, "
          "day(\"last_day\" - to_date('2019-07-01')) * 4 + 4)")
EXPR = {
    "u_mean": f"array_mean(array_foreach({SERIES}, attribute(@feature, 'u_' || @element)))",
    "v_mean": f"array_mean(array_foreach({SERIES}, attribute(@feature, 'v_' || @element)))",
    "speed": f"array_mean(array_foreach({SERIES}, sqrt(attribute(@feature, 'u_' || @element) ^ 2 + "
             f"attribute(@feature, 'v_' || @element) ^ 2)))",
}
for k, e in EXPR.items():
    print(f"expression {k}: {e}")
cur = s2
t = time.perf_counter()
for name, e in EXPR.items():
    cur = processing.run("native:fieldcalculator", {"INPUT": cur, "FIELD_NAME": name, "FIELD_TYPE": 0, "FIELD_LENGTH": 0,
                                                    "FIELD_PRECISION": 0, "FORMULA": e, "OUTPUT": "memory:"})["OUTPUT"]
cur = processing.run("native:fieldcalculator", {"INPUT": cur, "FIELD_NAME": "toward", "FIELD_TYPE": 0, "FIELD_LENGTH": 0,
                                                "FIELD_PRECISION": 0,
                                                "FORMULA": 'degrees(azimuth(make_point(0, 0), make_point("u_mean", "v_mean")))',
                                                "OUTPUT": "memory:"})["OUTPUT"]
cur = processing.run("native:fieldcalculator", {"INPUT": cur, "FIELD_NAME": "steady", "FIELD_TYPE": 0, "FIELD_LENGTH": 0,
                                                "FIELD_PRECISION": 0,
                                                "FORMULA": 'sqrt("u_mean" ^ 2 + "v_mean" ^ 2) / "speed"',
                                                "OUTPUT": "memory:"})["OUTPUT"]
print(f"Field Calculator, five fields: {time.perf_counter() - t:.1f} s")
wind = processing.run("native:retainfields", {"INPUT": cur, "FIELDS": ["event", "n", "first_day", "last_day", "kabupaten",
                                                                      "u_mean", "v_mean", "speed", "toward", "steady"],
                                              "OUTPUT": "memory:"})["OUTPUT"]

# numpy reference: the cell (node) under each point, the same bands
u = gdal.Open(f'NETCDF:"{WIND}":u10').ReadAsArray().astype(float)
v = gdal.Open(f'NETCDF:"{WIND}":v10').ReadAsArray().astype(float)
to4326 = QgsCoordinateTransform(pts.crs(), QgsCoordinateReferenceSystem("EPSG:4326"), P)
M = QgsMeshLayer(str(WIND), "wind", "mdal")
M.updateTriangularMesh(QgsCoordinateTransform())
d_np, d_mesh, ang = 0.0, [], []
recs = []
for f in wind.getFeatures():
    p = to4326.transform(f.geometry().asPoint())
    c, r = int((p.x() - 107.875) // 0.25), int((4.125 - p.y()) // 0.25)
    b0 = (f["first_day"].toPyDate() - dt.date(2019, 7, 1)).days * 4
    b1 = (f["last_day"].toPyDate() - dt.date(2019, 7, 1)).days * 4 + 4
    um, vm = u[b0:b1, r, c].mean(), v[b0:b1, r, c].mean()
    d_np = max(d_np, abs(um - f["u_mean"]), abs(vm - f["v_mean"]))
    mu = np.mean([M.datasetValue(QgsMeshDatasetIndex(0, i), p, 0.0).x() for i in range(b0, b1)])
    mv = np.mean([M.datasetValue(QgsMeshDatasetIndex(0, i), p, 0.0).y() for i in range(b0, b1)])
    a1 = math.degrees(math.atan2(mu, mv)) % 360
    da = abs((a1 - f["toward"] + 180) % 360 - 180)
    ang.append(da)
    d_mesh.append(math.hypot(mu - f["u_mean"], mv - f["v_mean"]))
    recs.append((f["event"], f["n"], f["first_day"].toPyDate(), f["last_day"].toPyDate(), f["kabupaten"], f["u_mean"],
                 f["v_mean"], f["speed"], f["toward"], f["steady"]))
print(f"event means against numpy on the same cell: max |difference| {d_np:.2e} m/s")
print(f"against the mesh's interpolation at the exact point: vector difference median {np.median(d_mesh):.3f}, "
      f"max {max(d_mesh):.3f} m/s; direction difference median {np.median(ang):.1f}, p90 {np.percentile(ang, 90):.1f}, "
      f"max {max(ang):.1f} deg")
tow = np.array([r[8] for r in recs]); st = np.array([r[9] for r in recs]); sp = np.array([r[7] for r in recs])
names = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
sec = ((tow + 22.5) // 45 % 8).astype(int)
print("events by the direction the wind blew toward: " + ", ".join(f"{names[k]} {np.sum(sec == k)}" for k in range(8)))
print(f"mean speed over each event's days: median {np.median(sp):.2f}, min {sp.min():.2f}, max {sp.max():.2f} m/s")
print(f"steadiness |mean vector| / mean speed: median {np.median(st):.2f}; below 0.5: {np.sum(st < 0.5)} events")
for e in (2139, 572):
    r = [x for x in recs if x[0] == e][0]
    print(f"  event {e} ({r[2]} to {r[3]}, {r[4]}): u {r[5]:.2f} v {r[6]:.2f}, toward {r[8]:.0f} deg, mean speed "
          f"{r[7]:.2f} m/s, steadiness {r[9]:.2f}")

# --- 3. Wedges --------------------------------------------------------------------------------------------------------
def wedges(width, radius, name):
    w = processing.run("native:wedgebuffers", {"INPUT": wind, "AZIMUTH": QgsProperty.fromField("toward"),
                                               "WIDTH": width, "OUTER_RADIUS": radius, "INNER_RADIUS": 0,
                                               "OUTPUT": "memory:"})["OUTPUT"]
    w.setName(name)
    return w
t = time.perf_counter()
W0 = wedges(WIDTH, RADIUS, "wedges")
g = next(W0.getFeatures()).geometry()
print(f"Create wedge buffers ({WIDTH} deg, {RADIUS / 1000:.0f} km): {time.perf_counter() - t:.2f} s, {W0.featureCount()} "
      f"wedges, geometry {g.wkbType().name if hasattr(g.wkbType(), 'name') else g.wkbType()}, area of one "
      f"{g.area() / 1e6:.1f} km2 (pi r2 x {WIDTH}/360 = {math.pi * (RADIUS / 1000) ** 2 * WIDTH / 360:.1f})")
f0 = next(W0.getFeatures())
c0 = [x for x in wind.getFeatures() if x["event"] == f0["event"]][0].geometry().asPoint()
cen = f0.geometry().centroid().asPoint()
print(f"  check: wedge of event {f0['event']} points toward {math.degrees(math.atan2(cen.x() - c0.x(), cen.y() - c0.y())) % 360:.1f} deg, "
      f"field toward {f0['toward']:.1f}")

# --- 4. People --------------------------------------------------------------------------------------------------------
pop = QgsRasterLayer(str(POP), "population")
ext = pop.extent()
popext = QgsGeometry.fromRect(ext)
w4326 = processing.run("native:reprojectlayer", {"INPUT": W0, "TARGET_CRS": "EPSG:4326", "OUTPUT": "memory:"})["OUTPUT"]
outside = sum(1 for f in w4326.getFeatures() if not popext.contains(f.geometry()))
print(f"population raster {pop.width()} x {pop.height()}, extent {ext.toString(3)}; wedges not wholly inside it: {outside}")

def people(wl, label):
    t = time.perf_counter()
    zs = processing.run("native:zonalstatisticsfb", {"INPUT": wl, "INPUT_RASTER": pop, "RASTER_BAND": 1,
                                                     "COLUMN_PREFIX": "pop_", "STATISTICS": [0, 1], "OUTPUT": "memory:"})["OUTPUT"]
    per = sum((f["pop_sum"] or 0) for f in zs.getFeatures())
    t1 = time.perf_counter() - t
    dis = processing.run("native:dissolve", {"INPUT": wl, "FIELD": [], "OUTPUT": "memory:"})["OUTPUT"]
    zd = processing.run("native:zonalstatisticsfb", {"INPUT": dis, "INPUT_RASTER": pop, "RASTER_BAND": 1,
                                                     "COLUMN_PREFIX": "pop_", "STATISTICS": [0, 1], "OUTPUT": "memory:"})["OUTPUT"]
    once = next(zd.getFeatures())["pop_sum"]
    area = next(dis.getFeatures()).geometry().area() / 1e6
    print(f"{label}: per wedge summed {per:,.0f} ({t1:.1f} s); dissolved {once:,.0f}; ratio {per / once:.2f}; "
          f"dissolved area {area:,.0f} km2")
    return zs, dis, per, once

zs, dis, per, once = people(W0, f"wedges {WIDTH} deg {RADIUS / 1000:.0f} km")
top = sorted(zs.getFeatures(), key=lambda f: -(f["pop_sum"] or 0))[:5]
print("  wedges with the most people: " + "; ".join(f"event {f['event']} ({f['kabupaten']}, toward {f['toward']:.0f}) "
                                                     f"{f['pop_sum']:,.0f}" for f in top))
# second route: rasterize the dissolved wedges on the population grid, multiply, sum
d4326 = processing.run("native:reprojectlayer", {"INPUT": dis, "TARGET_CRS": "EPSG:4326", "OUTPUT": "memory:"})["OUTPUT"]
cpath = str(OUT / "wedges_dissolved_curved.gpkg")
processing.run("native:savefeatures", {"INPUT": d4326, "OUTPUT": cpath})
processing.run("gdal:rasterize", {"INPUT": cpath, "FIELD": None, "BURN": 1, "USE_Z": False, "UNITS": 0,
                                  "WIDTH": pop.width(), "HEIGHT": pop.height(), "EXTENT": ext, "NODATA": None,
                                  "INIT": 0, "INVERT": False, "DATA_TYPE": 0, "OUTPUT": str(OUT / "mask_curved.tif")})
cm = gdal.Open(str(OUT / "mask_curved.tif"))
print(f"rasterize on the curved wedges ({QgsWkbTypes.displayString(next(d4326.getFeatures()).geometry().wkbType())}): "
      f"cells burned {int((cm.ReadAsArray() == 1).sum())}")
cm = None
seg = processing.run("native:segmentizebymaxangle", {"INPUT": d4326, "ANGLE": 1, "OUTPUT": "memory:"})["OUTPUT"]
print(f"Segmentize by maximum angle (1 deg): {QgsWkbTypes.displayString(next(seg.getFeatures()).geometry().wkbType())}, "
      f"{next(seg.getFeatures()).geometry().constGet().nCoordinates()} vertices")
dpath = str(OUT / "wedges_dissolved.gpkg")
processing.run("native:savefeatures", {"INPUT": seg, "OUTPUT": dpath})
mask = str(OUT / "wedge_mask.tif")
t = time.perf_counter()
processing.run("gdal:rasterize", {"INPUT": dpath, "FIELD": None, "BURN": 1, "USE_Z": False, "UNITS": 0,
                                  "WIDTH": pop.width(), "HEIGHT": pop.height(), "EXTENT": ext, "NODATA": None,
                                  "INIT": 0, "INVERT": False, "DATA_TYPE": 0, "OUTPUT": mask})
pds, mds = gdal.Open(str(POP)), gdal.Open(mask)          # keep the datasets: their bands die with them
pa = pds.ReadAsArray().astype(np.float64)
ma = mds.ReadAsArray()
nd = pds.GetRasterBand(1).GetNoDataValue()
valid = pa != nd
r2 = pa[valid & (ma == 1)].sum()
print(f"rasterize route: {time.perf_counter() - t:.1f} s; mask cells {int((ma == 1).sum()):,}; people {r2:,.0f}; "
      f"difference from Zonal statistics {r2 - once:+,.0f}")
# the same through QGIS's Raster Calculator and Raster layer statistics
from qgis.analysis import QgsRasterCalculator, QgsRasterCalculatorEntry  # noqa: E402
ml = QgsRasterLayer(mask, "mask")
ents = []
for ref, l in (("population@1", pop), ("mask@1", ml)):
    e = QgsRasterCalculatorEntry(); e.ref, e.raster, e.bandNumber = ref, l, 1; ents.append(e)
prod = str(OUT / "pop_in_wedges.tif")
rc = QgsRasterCalculator('"population@1" * "mask@1"', prod, "GTiff", pop.extent(), pop.width(), pop.height(), ents,
                         P.transformContext())
print(f"Raster Calculator population x mask: result {rc.processCalculation()}")
st_ = processing.run("native:rasterlayerstatistics", {"INPUT": prod, "BAND": 1})
print(f"Raster layer statistics SUM {st_['SUM']:,.0f}")

kab = QgsVectorLayer(str(DATA / "kalteng_boundaries.gpkg") + "|layername=kabupaten", "kabupaten", "ogr")
provg = QgsGeometry.unaryUnion([f.geometry() for f in kab.getFeatures()])
inprov = pa[valid & (ma == 1)]
# people in wedges by kabupaten
zk = processing.run("native:zonalstatisticsfb", {"INPUT": kab, "INPUT_RASTER": prod, "RASTER_BAND": 1,
                                                 "COLUMN_PREFIX": "w_", "STATISTICS": [1], "OUTPUT": "memory:"})["OUTPUT"]
zt = processing.run("native:zonalstatisticsfb", {"INPUT": kab, "INPUT_RASTER": pop, "RASTER_BAND": 1,
                                                 "COLUMN_PREFIX": "p_", "STATISTICS": [1], "OUTPUT": "memory:"})["OUTPUT"]
tot = {f["kabupaten"]: f["p_sum"] for f in zt.getFeatures()}
rows = sorted(((f["kabupaten"], f["w_sum"] or 0, tot[f["kabupaten"]]) for f in zk.getFeatures()), key=lambda x: -x[1])
inside = sum(x[1] for x in rows)
print(f"people in the wedges inside the province {inside:,.0f} of {sum(tot.values()):,.0f} "
      f"({inside / sum(tot.values()):.1%}); outside the province {once - inside:,.0f}")
for k, w, a in rows:
    print(f"  {k}: {w:,.0f} of {a:,.0f} ({w / a:.1%})")

# sensitivity
for width, radius in ((45, 25000), (45, 100000), (30, 50000), (90, 50000)):
    people(wedges(width, radius, "w"), f"wedges {width} deg {radius / 1000:.0f} km")
processing.run("native:savefeatures", {"INPUT": W0, "OUTPUT": str(OUT / "wedges.gpkg")})
processing.run("native:savefeatures", {"INPUT": wind, "OUTPUT": str(OUT / "event_wind.gpkg")})
