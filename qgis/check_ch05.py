"""Measure what Chapter 5 states: how far apart neighbouring detections are, how soon a place is seen burning again,
and what DBSCAN and ST-DBSCAN make of the VIIRS detections of the 2019 season in Kalimantan Tengah.

Needs the GeoPackage that qgis/check_ch03.py leaves in FIRE_WORK (default: <temp>/fire-season-monitoring).
Run with: python-qgis.bat -u qgis/check_ch05.py
Leaves the chosen clustering in the GeoPackage as `viirs_events` for qgis/check_ch06.py.
"""
import os
import statistics
import sys
import tempfile
import time
from pathlib import Path

from qgis.core import (QgsApplication, QgsCoordinateTransformContext, QgsExpression, QgsExpressionContextUtils,
                       QgsFeatureRequest, QgsProject, QgsRectangle, QgsSpatialIndex, QgsVectorFileWriter, QgsVectorLayer)

app = QgsApplication([], False)
app.initQgis()
sys.path.append(str(Path(QgsApplication.prefixPath()) / "python" / "plugins"))
from processing.core.Processing import Processing  # noqa: E402
import processing  # noqa: E402
Processing.initialize()

WORK = Path(os.environ.get("FIRE_WORK", Path(tempfile.gettempdir()) / "fire-season-monitoring"))
GPKG = (WORK / "kalteng.gpkg").as_posix()
P = QgsProject.instance()
QgsExpressionContextUtils.setProjectVariable(P, "season_start", "2019-07-01")
QgsExpressionContextUtils.setProjectVariable(P, "season_end", "2019-11-30")
SEASON = '"kabupaten" IS NOT NULL AND "date_wib" >= to_date(@season_start) AND "date_wib" <= to_date(@season_end)'

alg = QgsApplication.processingRegistry().algorithmById("native:stdbscanclustering")
p2 = alg.parameterDefinition("EPS2")
from qgis.core import Qgis  # noqa: E402
print("EPS2 parameter:", type(p2).__name__, "default unit", Qgis.TemporalUnit(p2.defaultUnit()).name)


def layer(name):
    lay = QgsVectorLayer(f"{GPKG}|layername={name}", name, "ogr")
    assert lay.isValid(), name
    P.addMapLayer(lay)
    return lay

print("whole layers (type 0, all of the files' extent):", {n: sum(1 for _ in layer(n).getFeatures()) for n in ("hotspots_snpp", "hotspots_noaa20")})


def pct(v, q):
    v = sorted(v)
    return v[min(len(v) - 1, int(round(q / 100 * (len(v) - 1))))]


# --- the input: VIIRS detections of the season in the province, both satellites in one layer --------------------
parts = []
for name in ("hotspots_snpp", "hotspots_noaa20"):
    ex = processing.run("native:extractbyexpression", {"INPUT": layer(name), "EXPRESSION": SEASON, "OUTPUT": "memory:"})["OUTPUT"]
    print(f"{name} in the season and the province: {ex.featureCount()}")
    parts.append(ex)
t = time.perf_counter()
viirs = processing.run("native:mergevectorlayers", {"LAYERS": parts, "CRS": "EPSG:9489", "OUTPUT": "memory:"})["OUTPUT"]
print(f"merged: {viirs.featureCount()} features, {time.perf_counter() - t:.1f} s; new fields {viirs.fields().names()[-2:]}")
fids = [f["fid"] for f in viirs.getFeatures()]
print(f"  merged fid values: {len(fids)}, distinct {len(set(fids))}")
# as a reader does it: Merge vector layers written straight into the GeoPackage
try:
    r = processing.run("native:mergevectorlayers", {"LAYERS": parts, "CRS": "EPSG:9489",
                                                     "OUTPUT": f"ogr:dbname='{GPKG}' table=\"viirs_test\" (geom)"})
    tl = QgsVectorLayer(f"{GPKG}|layername=viirs_test", "t", "ogr")
    tf = [f["fid"] for f in tl.getFeatures()] if tl.isValid() else []
    print(f"  Merge written into the GeoPackage: valid {tl.isValid()}, {tl.featureCount() if tl.isValid() else 0} features, "
          f"fields {tl.fields().names()[:3] if tl.isValid() else ''}, distinct fid {len(set(tf))}")
except Exception as e:  # noqa: BLE001
    print("  Merge written into the GeoPackage failed:", e)
viirs = processing.run("native:deletecolumn", {"INPUT": viirs, "COLUMN": ["fid"], "OUTPUT": "memory:"})["OUTPUT"]
feats = {f.id(): (f.geometry().asPoint(), f["t_utc"].toSecsSinceEpoch(), f["satellite"]) for f in viirs.getFeatures()}
idx = QgsSpatialIndex(viirs.getFeatures())

# --- 1. how far apart are neighbouring pixels of one pass? ---------------------------------------------------------
same_pass = []
for fid, (pt, ts, sat) in feats.items():
    best = None
    for nid in idx.intersects(QgsRectangle(pt.x() - 2000, pt.y() - 2000, pt.x() + 2000, pt.y() + 2000)):
        if nid == fid:
            continue
        npt, nts, nsat = feats[nid]
        if nts != ts or nsat != sat:
            continue
        d = pt.distance(npt)
        best = d if best is None or d < best else best
    if best is not None:
        same_pass.append(best)
print(f"nearest other detection of the same pass, within 2 km: found for {len(same_pass)} of {len(feats)}; "
      f"median {statistics.median(same_pass):.0f} m, p90 {pct(same_pass, 90):.0f} m, p95 {pct(same_pass, 95):.0f} m, "
      f"p99 {pct(same_pass, 99):.0f} m; share <= 750 m {sum(d <= 750 for d in same_pass) / len(same_pass):.1%}")

# --- 2. how soon is the same place seen again? ---------------------------------------------------------------------
for eps in (750,):
    gaps = []
    for fid, (pt, ts, sat) in feats.items():
        nxt = None
        for nid in idx.intersects(QgsRectangle(pt.x() - eps, pt.y() - eps, pt.x() + eps, pt.y() + eps)):
            npt, nts, nsat = feats[nid]
            if nts <= ts + 600 or pt.distance(npt) > eps:     # a later pass: more than 10 minutes later
                continue
            nxt = nts - ts if nxt is None or nts - ts < nxt else nxt
        gaps.append(None if nxt is None else nxt / 3600)
    seen = [g for g in gaps if g is not None]
    print(f"next detection within {eps} m on a later pass: {len(seen)} of {len(gaps)} have one; "
          + "; ".join(f"<= {h} h {sum(g <= h for g in seen) / len(gaps):.1%}" for h in (1, 13, 25, 49, 73, 169)))
    hist = {}
    for g in seen:
        b = int(g // 12) * 12 if g < 96 else 96
        hist[b] = hist.get(b, 0) + 1
    print("  gaps in 12-hour bins (hours: count):", dict(sorted(hist.items())))


# --- 3. DBSCAN and ST-DBSCAN ----------------------------------------------------------------------------------------
def summary(out, label, t):
    sizes = {}
    noise = 0
    for f in out.getFeatures():
        c = f["CLUSTER_ID"]
        if c is None or c == QgsExpression("NULL").evaluate():
            noise += 1
        else:
            sizes[c] = sizes.get(c, 0) + 1
    big = sorted(sizes.values(), reverse=True)
    print(f"{label}: {time.perf_counter() - t:.1f} s; {len(sizes)} clusters, {sum(big)} clustered, {noise} noise "
          f"(sum {sum(big) + noise} of {out.featureCount()}); largest {big[:5]}; median size {statistics.median(big) if big else 0}")
    return sizes, noise


results = {}
for eps, minsize in ((750, 5), (750, 3), (1125, 5)):
    t = time.perf_counter()
    out = processing.run("native:dbscanclustering", {"INPUT": viirs, "MIN_SIZE": minsize, "EPS": eps, "DBSCAN*": False,
                                                     "FIELD_NAME": "CLUSTER_ID", "SIZE_FIELD_NAME": "CLUSTER_SIZE",
                                                     "OUTPUT": "memory:"})["OUTPUT"]
    results[("dbscan", eps, minsize)] = (out, summary(out, f"DBSCAN eps {eps} m, min {minsize}", t))
# EPS2 through processing.run is in milliseconds, whatever unit the dialog shows (tested on three points 1 m apart,
# 0, 1 and 30 hours apart: 3,599,999 leaves them apart, 3,600,000 joins the first two, 108,000,000 all three)
MS = 3600 * 1000
for eps2 in (12, 24, 48, 72, 10000):          # hours
    t = time.perf_counter()
    out = processing.run("native:stdbscanclustering", {"INPUT": viirs, "DATETIME_FIELD": "t_utc", "MIN_SIZE": 5, "EPS": 750,
                                                       "EPS2": eps2 * MS, "DBSCAN*": False, "FIELD_NAME": "CLUSTER_ID",
                                                       "SIZE_FIELD_NAME": "CLUSTER_SIZE", "OUTPUT": "memory:"})["OUTPUT"]
    results[("st", eps2)] = (out, summary(out, f"ST-DBSCAN eps 750 m, eps2 {eps2} h, min 5", t))


def partition(out):
    groups = {}
    for f in out.getFeatures():
        key = (round(f.geometry().asPoint().x(), 2), round(f.geometry().asPoint().y(), 2), f["t_utc"].toSecsSinceEpoch(), f["satellite"])
        groups.setdefault(f["CLUSTER_ID"], set()).add(key)
    return {frozenset(v) for k, v in groups.items() if k is not None and k == k}


same = partition(results[("dbscan", 750, 5)][0]) == partition(results[("st", 10000)][0])
print("ST-DBSCAN with eps2 10000 h gives the same clusters as DBSCAN (eps 750, min 5):", same)

# durations of the ST-DBSCAN events, for the choice of window
for eps2 in (12, 24, 48, 72):
    out = results[("st", eps2)][0]
    span = {}
    for f in out.getFeatures():
        c = f["CLUSTER_ID"]
        if c is None or c != c:
            continue
        s = f["t_utc"].toSecsSinceEpoch()
        a, b = span.get(c, (s, s))
        span[c] = (min(a, s), max(b, s))
    days = sorted((b - a) / 86400 for a, b in span.values())
    print(f"  eps2 {eps2} h: event length median {statistics.median(days):.2f} d, p90 {pct(days, 90):.1f} d, max {days[-1]:.1f} d; "
          f"events of one pass only {sum(d == 0 for d in days)}")

# keep the chosen one for Chapter 6 (set after reading the gaps above)
CHOSEN = int(os.environ.get("FIRE_EPS2_H", "48"))
chosen = results[("st", CHOSEN)][0]
o = QgsVectorFileWriter.SaveVectorOptions()
o.driverName = "GPKG"
o.layerName = "viirs_events"
o.actionOnExistingFile = QgsVectorFileWriter.ActionOnExistingFile.CreateOrOverwriteLayer
err = QgsVectorFileWriter.writeAsVectorFormatV3(chosen, GPKG, QgsCoordinateTransformContext(), o)
print("saved viirs_events:", err[0], chosen.featureCount())
