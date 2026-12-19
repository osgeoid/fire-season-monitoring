"""Follow-ups to check_ch17.py.

1. Join attributes by location of the S-NPP detections of July to November onto the kabupaten, as Chapters 2 and 3 do
   it (are within, first matching feature only), against the kabupaten as they are and simplified as a coverage;
   and the same with "largest overlap" for comparison.
2. Subdivide gives multipart features: split them with Multipart to singleparts, extract the detections of 2019 in
   Kalimantan against the pieces, and look at the detections that differ.
3. The file formats of check_ch17.py, timed from opening the layer.
4. Where the time of Aggregate goes: with and without the points, against Statistics by categories and Minimum
   bounding geometry.
5. The fire season script with the safe hull: Kalimantan Tengah July to November against Chapter 13, row by row, and
   the five provinces of Kalimantan for 2019; event 2150.

Plain Python with PyQGIS: python-qgis.bat -u qgis/check_ch17_more.py. Needs FIRE_WORK (kalteng.gpkg of Chapter 3).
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


def vertices(lyr):
    return sum(f.geometry().constGet().nCoordinates() for f in lyr.getFeatures())


work = WORK / "kalteng.gpkg"
snpp = QgsVectorLayer(f"{work.as_posix()}|layername=hotspots_snpp", "hotspots_snpp", "ogr")
noaa = QgsVectorLayer(f"{work.as_posix()}|layername=hotspots_noaa20", "hotspots_noaa20", "ogr")
kab = QgsVectorLayer(str(DATA / "kalteng_boundaries.gpkg") + "|layername=kabupaten", "kabupaten", "ogr")
kalimantan = QgsVectorLayer(str(DATA / "kalteng_boundaries.gpkg") +
                            "|layername=provinsi|subset=\"provinsi\" LIKE 'Kalimantan%'", "kalimantan", "ogr")
B_EXPR = '"date_wib" >= to_date(\'2019-07-01\') AND "date_wib" <= to_date(\'2019-11-30\')'

# --- 1. the join ----------------------------------------------------------------------------------------------------
pts = run("native:extractbyexpression", {"INPUT": snpp, "EXPRESSION": B_EXPR + ' AND "kabupaten" IS NOT NULL',
                                         "OUTPUT": "TEMPORARY_OUTPUT"})[0]["OUTPUT"]
areas = [("the kabupaten as they are", kab)]
for tol in (100, 1000):
    areas.append((f"simplified as a coverage, about {tol} m", run("native:coveragesimplify", {
        "INPUT": kab, "TOLERANCE": tol / 111320.0, "PRESERVE_BOUNDARY": False, "OUTPUT": "TEMPORARY_OUTPUT"})[0]["OUTPUT"]))
for label, area in areas:
    for method, name in ((1, "first matching"), (2, "largest overlap")):
        if method == 2 and not label.startswith("the kabupaten"):
            continue
        r, took = run("native:joinattributesbylocation", {"INPUT": pts, "JOIN": area, "PREDICATE": [5],
                                                          "JOIN_FIELDS": ["kabupaten"], "METHOD": method, "PREFIX": "j_",
                                                          "DISCARD_NONMATCHING": False, "OUTPUT": "TEMPORARY_OUTPUT"})
        jl = lay(r["OUTPUT"])
        diff = sum(1 for f in jl.getFeatures() if f["j_kabupaten"] != f["kabupaten"])
        none = sum(1 for f in jl.getFeatures() if f["j_kabupaten"] is None or f["j_kabupaten"] == "")
        a = area if not isinstance(area, str) else lay(area)
        print(f"Join attributes by location, are within, {name}: {jl.featureCount():,} S-NPP detections of July to "
              f"November onto {label} ({vertices(a):,} vertices): {took:.2f} s; kabupaten different from Chapter 3 "
              f"{diff:,}, of them without a kabupaten {none:,}", flush=True)

# --- 2. subdivide ---------------------------------------------------------------------------------------------------
season = '"date_wib" >= to_date(\'2019-01-01\') AND "date_wib" <= to_date(\'2019-12-31\')'
ins = [run("native:extractbyexpression", {"INPUT": l, "EXPRESSION": season, "OUTPUT": "TEMPORARY_OUTPUT"})[0]["OUTPUT"]
       for l in (snpp, noaa)]
merged = run("native:mergevectorlayers", {"LAYERS": ins, "CRS": "EPSG:9489", "OUTPUT": "TEMPORARY_OUTPUT"})[0]["OUTPUT"]
base, took = run("native:extractbylocation", {"INPUT": merged, "PREDICATE": [6], "INTERSECT": kalimantan,
                                              "OUTPUT": "TEMPORARY_OUTPUT"})
print(f"\nExtract by location, are within, the five provinces ({vertices(kalimantan):,} vertices): {took:.2f} s, "
      f"{lay(base['OUTPUT']).featureCount():,}")


def key(f):
    return (f["t_utc"].toString("yyyy-MM-ddThh:mm"), round(f["latitude"], 5), round(f["longitude"], 5), f["satellite"])


base_keys = {key(f) for f in lay(base["OUTPUT"]).getFeatures()}
sub, t1 = run("native:subdivide", {"INPUT": kalimantan, "MAX_NODES": 256, "OUTPUT": "TEMPORARY_OUTPUT"})
single, t2 = run("native:multiparttosingleparts", {"INPUT": sub["OUTPUT"], "OUTPUT": "TEMPORARY_OUTPUT"})
sl = lay(single["OUTPUT"])
print(f"Subdivide, 256 vertices: {t1:.2f} s, {lay(sub['OUTPUT']).featureCount()} features; Multipart to singleparts "
      f"{t2:.2f} s, {sl.featureCount():,} polygons, the largest {max(f.geometry().constGet().nCoordinates() for f in sl.getFeatures())} vertices")
for label, area in (("the subdivided multipart polygons", sub["OUTPUT"]), ("the single pieces", single["OUTPUT"])):
    r, took = run("native:extractbylocation", {"INPUT": merged, "PREDICATE": [6], "INTERSECT": area,
                                               "OUTPUT": "TEMPORARY_OUTPUT"})
    ks = {key(f): f for f in lay(r["OUTPUT"]).getFeatures()}
    lost = base_keys - set(ks)
    lost_all = lost_all | lost if "lost_all" in globals() else set(lost)
    print(f"  against {label}: {took:.2f} s, {len(ks):,}; lost {len(lost)}, gained {len(set(ks) - base_keys)}", flush=True)
mlay = lay(merged)
src_crs = mlay.crs()
cut = [f.geometry() for f in sl.getFeatures()]
from qgis.core import QgsCoordinateTransform  # noqa: E402
tr = QgsCoordinateTransform(src_crs, sl.crs(), QgsProject.instance())
for f in mlay.getFeatures():
    if key(f) in lost_all:
        g = QgsGeometry(f.geometry())
        g.transform(tr)
        d_piece = min(QgsGeometry(c.constGet().boundary().clone()).distance(g) for c in cut
                      if c.boundingBox().buffered(0.01).contains(g.boundingBox()))
        print(f"  lost: {key(f)}; in EPSG:4326 {g.asPoint().x():.10f}, {g.asPoint().y():.10f}; distance to the edge of a "
              f"piece {d_piece:.3e} degrees")

# --- 3. the file formats, timed from opening the layer ---------------------------------------------------------------
ctx.temporaryLayerStore().removeAllMapLayers()  # each section starts with the memory of the one before released
print("\nThe formats of check_ch17.py, timed from opening the layer to the last feature read", flush=True)
CH17 = WORK / "ch17"
for name, make in (("GPKG", lambda: QgsVectorLayer(str(CH17 / "snpp.gpkg"), "g", "ogr")),
                   ("FlatGeobuf", lambda: QgsVectorLayer(str(CH17 / "snpp.fgb"), "f", "ogr")),
                   ("CSV, field types detected", lambda: QgsVectorLayer(
                       f"file:///{(CH17 / 'snpp.csv').as_posix()}?delimiter=,&xField=X&yField=Y&crs=EPSG:9489&detectTypes=yes",
                       "c", "delimitedtext"))):
    for i in range(2):
        t = time.perf_counter()
        lyr = make()
        t_open = time.perf_counter() - t
        n = sum(1 for _ in lyr.getFeatures())
        print(f"  {name}, run {i + 1}: opened in {t_open:.2f} s, {n:,} features read, {time.perf_counter() - t:.2f} s "
              f"in all", flush=True)

# --- 4. where the time of Aggregate goes ------------------------------------------------------------------------------
ctx.temporaryLayerStore().removeAllMapLayers()
print("\nAggregate by CLUSTER_ID at size B (Kalimantan Tengah, July to November)", flush=True)
ins = [run("native:extractbyexpression", {"INPUT": l, "EXPRESSION": B_EXPR, "OUTPUT": "TEMPORARY_OUTPUT"})[0]["OUTPUT"]
       for l in (snpp, noaa)]
m = run("native:mergevectorlayers", {"LAYERS": ins, "CRS": "EPSG:9489", "OUTPUT": "TEMPORARY_OUTPUT"})[0]["OUTPUT"]
d = run("native:extractbylocation", {"INPUT": m, "PREDICATE": [6], "INTERSECT": kab, "OUTPUT": "TEMPORARY_OUTPUT"})[0]["OUTPUT"]
d = run("native:deletecolumn", {"INPUT": d, "COLUMN": ["fid"], "OUTPUT": "TEMPORARY_OUTPUT"})[0]["OUTPUT"]
cl = run("native:stdbscanclustering", {"INPUT": d, "DATETIME_FIELD": "t_utc", "MIN_SIZE": 5, "EPS": 750, "EPS2": 48 * 3600000,
                                       "DBSCAN*": False, "FIELD_NAME": "CLUSTER_ID", "SIZE_FIELD_NAME": "CLUSTER_SIZE",
                                       "OUTPUT": "TEMPORARY_OUTPUT"})[0]["OUTPUT"]
inev = run("native:extractbyexpression", {"INPUT": cl, "EXPRESSION": '"CLUSTER_ID" IS NOT NULL',
                                          "OUTPUT": "TEMPORARY_OUTPUT"})[0]["OUTPUT"]
AGG = {"GROUP_BY": '"CLUSTER_ID"', "OUTPUT": "TEMPORARY_OUTPUT", "AGGREGATES": [
    {"aggregate": "count", "input": '"CLUSTER_ID"', "name": "n", "type": 2, "length": 0, "precision": 0}]}
r, took = run("native:aggregate", dict(AGG, INPUT=inev))
print(f"  {lay(inev).featureCount():,} detections in events; Aggregate (count only), with the points: {took:.2f} s, "
      f"{lay(r['OUTPUT']).featureCount():,} rows", flush=True)
nogeo = run("native:dropgeometries", {"INPUT": inev, "OUTPUT": "TEMPORARY_OUTPUT"})[0]["OUTPUT"]
r, took = run("native:aggregate", dict(AGG, INPUT=nogeo))
print(f"  the same on the detections with their geometry dropped: {took:.2f} s, {lay(r['OUTPUT']).featureCount():,} rows",
      flush=True)
r, took = run("qgis:statisticsbycategories", {"INPUT": inev, "VALUES_FIELD_NAME": "", "CATEGORIES_FIELD_NAME": ["CLUSTER_ID"],
                                              "OUTPUT": "TEMPORARY_OUTPUT"})
print(f"  Statistics by categories on CLUSTER_ID: {took:.2f} s, {lay(r['OUTPUT']).featureCount():,} rows", flush=True)
r, took = run("native:minimumboundinggeometry", {"INPUT": inev, "FIELD": "CLUSTER_ID", "TYPE": 3, "OUTPUT": "TEMPORARY_OUTPUT"})
print(f"  Minimum bounding geometry, convex hull by CLUSTER_ID: {took:.2f} s, {lay(r['OUTPUT']).featureCount():,} rows",
      flush=True)
sizes = sorted((f["n"] for f in lay(run("native:aggregate", dict(AGG, INPUT=nogeo))[0]["OUTPUT"]).getFeatures()), reverse=True)
print(f"  the largest events: {sizes[:5]}; events of 1,000 detections or more {sum(1 for x in sizes if x >= 1000)}")


# --- 5. the fire season script with the safe hull ------------------------------------------------------------------
ctx.temporaryLayerStore().removeAllMapLayers()
print("\nThe fire season script with the safe hull", flush=True)
from qgis.core import QgsFeatureRequest, QgsProcessingOutputLayerDefinition, QgsRasterLayer  # noqa: E402
sys.path.insert(0, str(HERE))
from fire_season_script import FireSeason  # noqa: E402
CH13 = WORK / "ch13"
OUT = WORK / "ch17"
peat = QgsRasterLayer(str(DATA / "kalteng_peat_cifor.tif"), "peat")


def script(area, start, end, tag):
    p = {"detections": [snpp, noaa], "area": area, "season_start": start, "season_end": end, "peat": peat}
    for k in ("fire_events", "events_on_peat", "events_off_peat", "detections_with_peat"):
        p[k] = QgsProcessingOutputLayerDefinition(str(OUT / f"{tag}_{k}.gpkg"))
    t = time.perf_counter()
    r = processing.run(FireSeason(), p, context=ctx, feedback=fb)
    print(f"  {tag}: {time.perf_counter() - t:.1f} s; " + ", ".join(
        f"{k} {QgsVectorLayer(str(v), 'x', 'ogr').featureCount():,}" for k, v in sorted(r.items())), flush=True)
    return r


r = script(kab, "2019-07-01", "2019-11-30", "B")
keys = ["event", "n", "t_start", "t_end", "first_day", "last_day", "days", "kabupaten", "n_kab", "area", "perimeter"]
for mine, theirs, flds in (("fire_events", "fire_events_province", keys),
                           ("events_on_peat", "events_on_peat_province", keys + ["peat_mean"]),
                           ("events_off_peat", "events_off_peat_province", keys + ["peat_mean"]),
                           ("detections_with_peat", "detections_with_peat_province", ["t_utc", "CLUSTER_ID", "peat_1"])):
    la, lb = QgsVectorLayer(str(r[mine]), "a", "ogr"), QgsVectorLayer(str(CH13 / f"{theirs}.gpkg"), "b", "ogr")
    ra = sorted(tuple(str(f[k]) for k in flds) for f in la.getFeatures())
    rb = sorted(tuple(str(f[k]) for k in flds) for f in lb.getFeatures())
    extra = ""
    if mine == "fire_events":
        ga = {f["event"]: f.geometry().asWkt(3) for f in la.getFeatures()}
        gb = {f["event"]: f.geometry().asWkt(3) for f in lb.getFeatures()}
        extra = f"; outlines equal to 3 decimals {sum(ga[k] == gb.get(k) for k in ga):,} of {len(ga):,}"
    print(f"    {mine}: {len(ra):,} rows, Chapter 13 {len(rb):,}, identical {ra == rb}{extra}")
small = [f["n"] for f in QgsVectorLayer(str(r["fire_events"]), "e", "ogr").getFeatures() if f["n"] < 5]
print(f"    events with fewer than 5 detections: {len(small)}, smallest {min(small) if small else ''}")
ctx.temporaryLayerStore().removeAllMapLayers()
r = script(kalimantan, "2019-01-01", "2019-12-31", "C")
ev = QgsVectorLayer(str(r["fire_events"]), "e", "ogr")
for f in ev.getFeatures('"event" = 2150'):
    print(f"    event 2150: {f['n']} detections, {f['days']} day, outline {f.geometry().area():,.1f} m2, kabupaten {f['kabupaten']}")
det = QgsVectorLayer(str(r["detections_with_peat"]), "d", "ogr")
for f in det.getFeatures('"CLUSTER_ID" = 2150'):
    g, t = f.geometry(), f["t_utc"]
    nb = [h["CLUSTER_ID"] for h in det.getFeatures(QgsFeatureRequest().setFilterRect(g.boundingBox().buffered(750)))
          if h.geometry().distance(g) <= 750 and abs(h["t_utc"].secsTo(t)) <= 48 * 3600]
    print(f"    a detection of 2150, {t.toString('yyyy-MM-dd hh:mm')} UTC, {f['longitude']:.4f} E {f['latitude']:.4f}: "
          f"{len(nb)} within 750 m and 48 h, itself included, in events {sorted(nb)}")
