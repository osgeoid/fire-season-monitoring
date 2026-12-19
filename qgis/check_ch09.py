"""Measure what Chapter 9 states: virtual rasters of two Sentinel-2 tiles per date, NBR before and after with the
reflectance offset and without it, dNBR and its area by the USGS classes, pyramids, and the burn scars against the
VIIRS detections and the fire events.

Needs the scenes saved by temp/datacheck/s2_get.sh in FIRE_S2 and `viirs_events` in the GeoPackage of FIRE_WORK
(qgis/check_ch05.py).
Run with: python-qgis.bat -u qgis/check_ch09.py
"""
import os
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
from osgeo import gdal
from qgis.core import (QgsApplication, QgsExpression, QgsFeatureRequest, QgsProject, QgsRasterLayer, QgsVectorLayer)
from qgis.analysis import QgsRasterCalculator, QgsRasterCalculatorEntry

gdal.UseExceptions()
app = QgsApplication([], False)
app.initQgis()
sys.path.append(str(Path(QgsApplication.prefixPath()) / "python" / "plugins"))
from processing.core.Processing import Processing  # noqa: E402
import processing  # noqa: E402
Processing.initialize()

S2 = Path(os.environ.get("FIRE_S2", "C:/TEMP/claude/s/022126821517/scratchpad/raw/s2"))
WORK = Path(os.environ.get("FIRE_WORK", Path(tempfile.gettempdir()) / "fire-season-monitoring"))
GPKG = (WORK / "kalteng.gpkg").as_posix()
OUT = WORK / "ch09"
OUT.mkdir(exist_ok=True)
for old in OUT.glob("*"):
    old.unlink()
P = QgsProject.instance()
DATES = {"pre": "20190725", "post": "20191023"}
TILES = ("49MHS", "49MHT")
PIX_KM2 = 20 * 20 / 1e6
CLASSES = [(-0.5, -0.251, "enhanced regrowth, high"), (-0.25, -0.101, "enhanced regrowth, low"),
           (-0.1, 0.099, "unburned"), (0.1, 0.269, "low severity"), (0.27, 0.439, "moderate-low severity"),
           (0.44, 0.659, "moderate-high severity"), (0.66, 1.3, "high severity")]

# --- 1. One virtual raster per band and date -------------------------------------------------------------------------
vrt = {}
for when, day in DATES.items():
    for band in ("B8A", "B12", "SCL"):
        files = [str(S2 / f"S2A_{t}_{day}_1_L2A" / f"{band}.tif") for t in TILES]
        out = str(OUT / f"{band}_{when}.vrt")
        t = time.perf_counter()
        processing.run("gdal:buildvirtualraster", {"INPUT": files, "RESOLUTION": 0, "SEPARATE": False,
                                                   "PROJ_DIFFERENCE": False, "ADD_ALPHA": False, "ASSIGN_CRS": None,
                                                   "RESAMPLING": 0, "SRC_NODATA": "0", "EXTRA": "", "OUTPUT": out})
        vrt[(band, when)] = out
        ds = gdal.Open(out)
        print(f"Build virtual raster {band} {when}: {time.perf_counter() - t:.1f} s, {ds.RasterXSize} x {ds.RasterYSize}, "
              f"{os.path.getsize(out):,} bytes on disk")
ds = gdal.Open(vrt[("B8A", "pre")])
gt, W, H = ds.GetGeoTransform(), ds.RasterXSize, ds.RasterYSize
s_ds = gdal.Open(str(S2 / f"S2A_49MHS_{DATES['pre']}_1_L2A" / "B8A.tif"))
t_ds = gdal.Open(str(S2 / f"S2A_49MHT_{DATES['pre']}_1_L2A" / "B8A.tif"))
overlap_rows = (s_ds.RasterYSize + t_ds.RasterYSize) - H
print(f"tiles overlap by {overlap_rows} rows ({overlap_rows * 20 / 1000:.1f} km); union {W * 20 / 1000:.1f} x {H * 20 / 1000:.1f} km")


def read(band, when):
    return gdal.Open(vrt[(band, when)]).ReadAsArray().astype(np.float64)


n_pre, s_pre, n_post, s_post = read("B8A", "pre"), read("B12", "pre"), read("B8A", "post"), read("B12", "post")
scl_pre, scl_post = read("SCL", "pre"), read("SCL", "post")

# --- 2. NBR and dNBR, with and without the offset ---------------------------------------------------------------------
valid = (n_pre > 0) & (s_pre > 0) & (n_post > 0) & (s_post > 0)
land = np.isin(scl_pre, [4, 5]) & np.isin(scl_post, [4, 5]) & valid
print(f"pixels with data on both dates {valid.sum():,}; kept by the SCL mask (4 or 5 on both dates) {land.sum():,} "
      f"({land.sum() / valid.sum():.1%}), {land.sum() * PIX_KM2:,.0f} km2")
for k, lab in ((3, "cloud shadow"), (6, "water"), (8, "cloud medium"), (9, "cloud high"), (10, "thin cirrus")):
    print(f"  removed as {lab} on either date: {((scl_pre == k) | (scl_post == k))[valid].sum() * PIX_KM2:,.0f} km2")


w = (scl_pre == 6) & valid
print(f"water pixels before the fire (SCL 6): median DN B8A {np.median(n_pre[w]):.0f}, B12 {np.median(s_pre[w]):.0f}; "
      f"B12 as reflectance with no offset {np.median(s_pre[w]) * 0.0001:.4f}, with the item's -0.1 offset "
      f"{np.median(s_pre[w]) * 0.0001 - 0.1:.4f}; share of water B12 DN below 1000: {(s_pre[w] < 1000).mean():.1%}")
lv = land
print(f"land pixels kept: B12 DN below 1000 (negative after the offset) {(s_pre[lv] < 1000).mean():.1%} before, "
      f"{(s_post[lv] < 1000).mean():.1%} after")


def nbr(n, s, offset):
    with np.errstate(divide="ignore", invalid="ignore"):
        if offset:
            return ((n * 0.0001 - 0.1) - (s * 0.0001 - 0.1)) / ((n * 0.0001 - 0.1) + (s * 0.0001 - 0.1))
        return (n - s) / (n + s)


dn = {}
for off in (True, False):
    d = nbr(n_pre, s_pre, off) - nbr(n_post, s_post, off)
    d[~land] = np.nan
    dn[off] = d
    v = d[land & np.isfinite(d)]
    print(f"dNBR {'with' if off else 'without'} the offset: median {np.median(v):.4f}, p99 {np.percentile(v, 99):.4f}")
    for lo, hi, name in CLASSES:
        m = (v >= lo) & (v <= hi + 0.0009)
        print(f"  {name} ({lo:+.3f} to {hi:+.3f}): {m.sum() * PIX_KM2:,.1f} km2 ({m.mean():.1%})")
    print(f"  dNBR >= 0.100: {(v >= 0.1).sum() * PIX_KM2:,.1f} km2; >= 0.270: {(v >= 0.27).sum() * PIX_KM2:,.1f} km2")
both = land & np.isfinite(dn[True]) & np.isfinite(dn[False])
a, b = dn[True][both] >= 0.1, dn[False][both] >= 0.1
print(f"burned (>= 0.100) by one route only: with offset only {(a & ~b).sum() * PIX_KM2:.1f} km2, "
      f"without only {(b & ~a).sum() * PIX_KM2:.1f} km2; mean |difference| {np.mean(np.abs(dn[True][both] - dn[False][both])):.4f}")
# the DN of a burned pixel, to show the size of the offset
bp = both & (dn[False] >= 0.44)
print(f"median DN of moderate-high pixels after the fire: B8A {np.median(n_post[bp]):.0f}, B12 {np.median(s_post[bp]):.0f}")

# write dNBR (no offset) for QGIS
drv = gdal.GetDriverByName("GTiff")
dnbr_path = str(OUT / "dnbr.tif")
o = drv.Create(dnbr_path, W, H, 1, gdal.GDT_Float32, ["COMPRESS=DEFLATE", "TILED=YES", "PREDICTOR=3"])
o.SetGeoTransform(gt)
o.SetProjection(ds.GetProjection())
arr = dn[False].astype(np.float32)          # no offset: the DNs are already harmonised (water test above)
arr[~np.isfinite(arr)] = -9999
o.GetRasterBand(1).WriteArray(arr)
o.GetRasterBand(1).SetNoDataValue(-9999)
o = None
print(f"dnbr.tif {os.path.getsize(dnbr_path):,} bytes")

# --- 3. The same NBR with the QGIS raster calculator --------------------------------------------------------------
entries = []
lays = {}
for band, when in (("B8A", "pre"), ("B12", "pre")):
    lay = QgsRasterLayer(vrt[(band, when)], f"{band}_{when}")
    e = QgsRasterCalculatorEntry()
    e.ref, e.raster, e.bandNumber = f"{band}_{when}@1", lay, 1
    entries.append(e)
    lays[band] = lay
expr = '("B8A_pre@1" - "B12_pre@1") / ("B8A_pre@1" + "B12_pre@1")'
calc_path = str(OUT / "nbr_pre_calc.tif")
t = time.perf_counter()
rc = QgsRasterCalculator(expr, calc_path, "GTiff", lays["B8A"].extent(), W, H, entries, P.transformContext())
res = rc.processCalculation()
print(f"Raster calculator NBR before: result {res}, {time.perf_counter() - t:.1f} s")
cds = gdal.Open(calc_path)
c = cds.ReadAsArray().astype(np.float64)
ref = nbr(n_pre, s_pre, False)
ok = valid & np.isfinite(ref)
print(f"  raster calculator against numpy, pixels with data: max |difference| {np.nanmax(np.abs(c[ok] - ref[ok])):.2e}")
nod = cds.GetRasterBand(1).GetNoDataValue()
print(f"  calculator nodata value {nod}; pixels where a band is 0: {(~valid).sum():,}; calculator value there: "
      f"{np.unique(c[~valid])[:5]}")

# --- 4. Pyramids ----------------------------------------------------------------------------------------------------
before = os.path.getsize(dnbr_path)
t = time.perf_counter()
processing.run("gdal:overviews", {"INPUT": dnbr_path, "CLEAN": False, "LEVELS": "2 4 8 16", "RESAMPLING": 0,
                                  "FORMAT": 0, "EXTRA": ""})
ovr = dnbr_path + ".ovr"
print(f"Build overviews (pyramids) 2 4 8 16, format 0 (internal if possible): {time.perf_counter() - t:.1f} s; "
      f".ovr exists {os.path.exists(ovr)}; dnbr.tif {before:,} -> {os.path.getsize(dnbr_path):,} bytes")
rds = gdal.Open(dnbr_path)
r = rds.GetRasterBand(1)
print(f"  overviews now: {[r.GetOverview(i).XSize for i in range(r.GetOverviewCount())]}")

# --- 5. Scars against detections and events -------------------------------------------------------------------------
ev = QgsVectorLayer(f"{GPKG}|layername=viirs_events", "viirs_events", "ogr")
P.addMapLayer(ev)
dl = QgsRasterLayer(dnbr_path, "dnbr")
smp = processing.run("native:rastersampling", {"INPUT": ev, "RASTERCOPY": dl, "COLUMN_PREFIX": "dnbr_",
                                               "OUTPUT": "memory:"})["OUTPUT"]
F = smp.fields().names()[-1]
rows = [(f[F], f["date_wib"].toString("yyyy-MM-dd"), f["CLUSTER_ID"]) for f in smp.getFeatures()]
inside = [r for r in rows if r[0] is not None]
before_post = [r for r in inside if r[1] <= "2019-10-22"]
after_post = [r for r in inside if r[1] >= "2019-10-23"]
print(f"detections on a kept pixel of the two tiles: {len(inside)}; dated up to 2019-10-22 {len(before_post)}, "
      f"from 2019-10-23 {len(after_post)}")
for thr in (0.1, 0.27, 0.44):
    for lab, rr in (("up to 2019-10-22", before_post), ("from 2019-10-23", after_post)):
        if rr:
            k = sum(r[0] >= thr for r in rr)
            print(f"  dNBR >= {thr} under detections {lab}: {k} of {len(rr)} ({k / len(rr):.1%})")
pre_july = [r for r in inside if r[1] <= "2019-07-24"]
print(f"  detections before the first image (up to 2019-07-24) on a kept pixel: {len(pre_july)}")

# events: Aggregate + Convex hull as in Chapter 6 (fire_events), then those that started after the first image
# and ended before the second, so that every detection of the event falls between the two images
only = processing.run("native:extractbyexpression", {"INPUT": ev, "EXPRESSION": '"CLUSTER_ID" IS NOT NULL',
                                                     "OUTPUT": "memory:"})["OUTPUT"]
agg = processing.run("native:aggregate", {"INPUT": only, "GROUP_BY": '"CLUSTER_ID"', "AGGREGATES": [
    {"aggregate": "first_value", "input": '"CLUSTER_ID"', "name": "event", "type": 2, "length": 0, "precision": 0},
    {"aggregate": "count", "input": '"fid"', "name": "n", "type": 2, "length": 0, "precision": 0},
    {"aggregate": "minimum", "input": '"date_wib"', "name": "first_day", "type": 14, "length": 0, "precision": 0},
    {"aggregate": "maximum", "input": '"date_wib"', "name": "last_day", "type": 14, "length": 0, "precision": 0}],
    "OUTPUT": "memory:"})["OUTPUT"]
allhull = processing.run("native:convexhull", {"INPUT": agg, "OUTPUT": "memory:"})["OUTPUT"]
hull = processing.run("native:extractbyexpression", {"INPUT": allhull, "EXPRESSION":
                      '"first_day" >= to_date(\'2019-07-25\') AND "last_day" <= to_date(\'2019-10-22\') AND "area" > 0',
                      "OUTPUT": "memory:"})["OUTPUT"]
print(f"fire_events {allhull.featureCount()}; started 2019-07-25 or later and ended 2019-10-22 or earlier, with area: "
      f"{hull.featureCount()}")
burn = str(OUT / "burned.tif")
THR = float(os.environ.get("DNBR_THR", "0.27"))
print(f"burned threshold: dNBR >= {THR}")
b = (dn[False] >= THR).astype(np.uint8)
b[~land] = 255
o = drv.Create(burn, W, H, 1, gdal.GDT_Byte, ["COMPRESS=DEFLATE", "TILED=YES"])
o.SetGeoTransform(gt); o.SetProjection(ds.GetProjection())
o.GetRasterBand(1).WriteArray(b); o.GetRasterBand(1).SetNoDataValue(255); o = None
zs = processing.run("native:zonalstatisticsfb", {"INPUT": hull, "INPUT_RASTER": QgsRasterLayer(burn, "burned"),
                                                 "RASTER_BAND": 1, "COLUMN_PREFIX": "b_", "STATISTICS": [0, 1, 2],
                                                 "OUTPUT": "memory:"})["OUTPUT"]
cov = [(f["event"], f["n"], f["b_count"], f["b_mean"], f.geometry().area() / 1e6) for f in zs.getFeatures()]
covered = [c for c in cov if c[2] and c[2] * PIX_KM2 >= 0.5 * c[4] and c[4] > 0]
print(f"events between the images: {len(cov)}; hulls at least half on kept pixels of the two tiles: {len(covered)}")
for share in (0.0, 0.25, 0.5):
    k = sum(c[3] > share for c in covered) if share else sum((c[3] or 0) > 0 for c in covered)
    print(f"  of those, burned share inside the hull > {share:.0%}: {k} ({k / len(covered):.1%})")
for lim in (100, 1000):
    big = [c for c in covered if c[1] >= lim]
    print(f"  events of {lim}+ detections covered: {len(big)}; median burned share {np.median([c[3] for c in big]):.1%}")
for eid in (2139, 572):
    c = [c for c in cov if c[0] == eid]
    if c:
        c = c[0]
        print(f"  event {eid}: hull {c[4]:.1f} km2, kept pixels {c[2] * PIX_KM2:.1f} km2, burned share {c[3]:.1%}")

# scars: burned pixels as polygons, sieved, against detections
sieve = str(OUT / "burned_sieved.tif")
processing.run("gdal:sieve", {"INPUT": burn, "THRESHOLD": 25, "EIGHT_CONNECTEDNESS": False, "NO_MASK": False,
                              "MASK_LAYER": None, "OUTPUT": sieve})
sv = gdal.Open(sieve).ReadAsArray()
print(f"Sieve, 25 pixels (1 ha): burned before {(b == 1).sum() * PIX_KM2:,.1f} km2, after {(sv == 1).sum() * PIX_KM2:,.1f} km2")
poly = str(OUT / "scars.gpkg")
processing.run("gdal:polygonize", {"INPUT": sieve, "BAND": 1, "FIELD": "DN", "EIGHT_CONNECTEDNESS": False, "OUTPUT": poly})
sc = processing.run("native:extractbyattribute", {"INPUT": QgsVectorLayer(poly, "scars", "ogr"), "FIELD": "DN",
                                                  "OPERATOR": 0, "VALUE": 1, "OUTPUT": "memory:"})["OUTPUT"]
sc = processing.run("native:reprojectlayer", {"INPUT": sc, "TARGET_CRS": "EPSG:9489", "OUTPUT": "memory:"})["OUTPUT"]
areas = sorted((f.geometry().area() / 1e6 for f in sc.getFeatures()), reverse=True)
print(f"scars: {len(areas)} polygons, {sum(areas):,.1f} km2; largest {areas[:3]}")
win = processing.run("native:extractbyexpression", {"INPUT": ev, "EXPRESSION":
                     '"date_wib" >= to_date(\'2019-07-25\') AND "date_wib" <= to_date(\'2019-10-22\')',
                     "OUTPUT": "memory:"})["OUTPUT"]
print(f"VIIRS detections 2019-07-25 to 2019-10-22 (events and noise): {win.featureCount()}")
near = processing.run("native:extractbylocation", {"INPUT": sc, "PREDICATE": [0], "INTERSECT": processing.run(
    "native:buffer", {"INPUT": win, "DISTANCE": 375, "SEGMENTS": 5, "DISSOLVE": False, "OUTPUT": "memory:"})["OUTPUT"],
    "OUTPUT": "memory:"})["OUTPUT"]
na = [f.geometry().area() / 1e6 for f in near.getFeatures()]
print(f"scars within 375 m of a detection between the images: {len(na)} of {len(areas)} polygons, "
      f"{sum(na):,.1f} of {sum(areas):,.1f} km2 ({sum(na) / sum(areas):.1%} of scar area)")
for lim in (1, 10):
    big = [a for a in areas if a >= lim]
    bn = [a for a in na if a >= lim]
    print(f"  scars of {lim}+ km2: {len(big)}, with a detection {len(bn)}")
