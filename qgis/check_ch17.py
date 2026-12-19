"""Measure what Chapter 17 says about speed.

1. What a qgis_process call costs before it does any work, and what the steps of the chain cost inside one process.
2. The steps of fire_season_script.py, one at a time, at three sizes: Kalimantan Tengah to 14 September (the chain of
   Chapter 14), Kalimantan Tengah July to November (Chapter 13), and the five provinces of Kalimantan for all of 2019.
3. Speed-ups, each on the step it is for, at the largest size: reading less (a filter on load, with and without an
   attribute index), a spatial index, subdivided and simplified area polygons, the file format of the detections.
Where Aggregate spends its time, the join onto simplified kabupaten and the safe hull: qgis/check_ch17_more.py.

Plain Python with PyQGIS: python-qgis.bat -u qgis/check_ch17.py. Needs FIRE_WORK (kalteng.gpkg of Chapter 3) and
FIRE_DAILY (a run of qgis/daily.py for 2019-09-14).
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

T_START = time.perf_counter()
from qgis.core import (QgsApplication, QgsFeatureRequest, QgsProcessingContext, QgsProcessingFeedback,  # noqa: E402
                       QgsProcessingUtils, QgsProject, QgsRasterLayer, QgsVectorFileWriter, QgsVectorLayer,
                       QgsCoordinateTransformContext)

app = QgsApplication([], False)
app.initQgis()
sys.path.append(str(Path(QgsApplication.prefixPath()) / "python" / "plugins"))
from processing.core.Processing import Processing  # noqa: E402
import processing  # noqa: E402

Processing.initialize()
HERE0 = Path(sys.argv[0]).resolve().parent
sys.path.insert(0, str(HERE0))
from fire_season_script import SAFE_HULL  # noqa: E402
print(f"start of this script: QGIS and Processing ready after {time.perf_counter() - T_START:.1f} s", flush=True)
HERE = Path(sys.argv[0]).resolve().parent
ROOT = HERE.parent
DATA = ROOT / "sample-data"
WORK = Path(os.environ.get("FIRE_WORK", Path(tempfile.gettempdir()) / "fire-season-monitoring"))
DAILY = Path(os.environ["FIRE_DAILY"])
OUT = WORK / "ch17"
if OUT.exists():
    shutil.rmtree(OUT)
OUT.mkdir(parents=True)
QP = os.environ.get("QGIS_PROCESS", r"C:\Users\benny\AppData\Local\Programs\OSGeo4W\bin\qgis_process-qgis.bat")
P = QgsProject.instance()
ctx = QgsProcessingContext()
ctx.setProject(P)


class FB(QgsProcessingFeedback):
    def __init__(self):
        super().__init__()
        self.warn = []

    def pushWarning(self, w):
        self.warn.append(w)


def count(out):
    return QgsProcessingUtils.mapLayerFromString(out, ctx).featureCount() if isinstance(out, str) else out.featureCount()


def run(alg, params):
    fb = FB()
    t = time.perf_counter()
    r = processing.run(alg, params, context=ctx, feedback=fb, is_child_algorithm=True)
    return r, time.perf_counter() - t, fb.warn


# --- 1. a qgis_process call before any work ---------------------------------------------------------------------
today = DAILY / "today"
for i in range(3):
    t = time.perf_counter()
    p = subprocess.run([QP, "run", "qgis:statisticsbycategories", "-"], input=json.dumps({"inputs": {
        "INPUT": (today / "per_day.gpkg").as_posix(), "VALUES_FIELD_NAME": "count", "CATEGORIES_FIELD_NAME": ["date_wib"],
        "OUTPUT": (OUT / f"tiny_{i}.gpkg").as_posix()}}), capture_output=True, text=True)
    print(f"qgis_process run on a table of 75 rows: exit {p.returncode}, {time.perf_counter() - t:.1f} s", flush=True)
det_today = QgsVectorLayer(f"{(today / 'detections.gpkg').as_posix()}", "detections", "ogr")
for name, cats in (("detections per day", ["date_wib"]), ("detections per day and kabupaten", ["date_wib", "kabupaten"])):
    r, took, _ = run("qgis:statisticsbycategories", {"INPUT": det_today, "VALUES_FIELD_NAME": "peat_1",
                                                     "CATEGORIES_FIELD_NAME": cats, "OUTPUT": "TEMPORARY_OUTPUT"})
    print(f"in this process, {name}: {took:.2f} s, {count(r['OUTPUT'])} rows", flush=True)
P.read(str(DAILY / "bulletin.qgz"))
t = time.perf_counter()
processing.run("native:atlaslayouttopdf", {"LAYOUT": "Daily bulletin", "COVERAGE_LAYER": P.mapLayersByName("per_day")[0],
                                           "FILTER_EXPRESSION": "\"date_wib\" = to_date('2019-09-14')", "DPI": 200,
                                           "TEXT_FORMAT": 1, "OUTPUT": str(OUT / "bulletin.pdf")}, context=ctx,
               feedback=FB())
print(f"in this process, the bulletin: {time.perf_counter() - t:.1f} s, {(OUT / 'bulletin.pdf').stat().st_size:,} bytes",
      flush=True)
P.clear()

# --- 2. the steps at three sizes -----------------------------------------------------------------------------------
work = WORK / "kalteng.gpkg"
snpp = QgsVectorLayer(f"{work.as_posix()}|layername=hotspots_snpp", "hotspots_snpp", "ogr")
noaa = QgsVectorLayer(f"{work.as_posix()}|layername=hotspots_noaa20", "hotspots_noaa20", "ogr")
kab = QgsVectorLayer(str(DATA / "kalteng_boundaries.gpkg") + "|layername=kabupaten", "kabupaten", "ogr")
kalimantan = QgsVectorLayer(str(DATA / "kalteng_boundaries.gpkg") + "|layername=provinsi|subset=\"provinsi\" LIKE 'Kalimantan%'",
                            "kalimantan", "ogr")
peat = QgsRasterLayer(str(DATA / "kalteng_peat_cifor.tif"), "peat")


def vertices(lyr):
    return sum(f.geometry().constGet().nCoordinates() for f in lyr.getFeatures())


print(f"area layers: kabupaten {kab.featureCount()} polygons, {vertices(kab):,} vertices; Kalimantan "
      f"{kalimantan.featureCount()} provinces, {vertices(kalimantan):,} vertices", flush=True)
AGGS = [("first_value", '"CLUSTER_ID"', "event", 2), ("count", '"CLUSTER_ID"', "n", 2),
        ("minimum", '"t_utc"', "t_start", 16), ("maximum", '"t_utc"', "t_end", 16),
        ("minimum", '"date_wib"', "first_day", 14), ("maximum", '"date_wib"', "last_day", 14),
        ("count_distinct", '"date_wib"', "days", 2),
        ("majority", '"kabupaten"', "kabupaten", 10), ("count_distinct", '"kabupaten"', "n_kab", 2)]


def agg_params(src, aggs):
    return {"INPUT": src, "GROUP_BY": '"CLUSTER_ID"', "OUTPUT": "TEMPORARY_OUTPUT",
            "AGGREGATES": [{"aggregate": a, "input": i, "name": nm, "type": t, "length": 0, "precision": 0}
                           for a, i, nm, t in aggs]}


def profile(label, layers, area, start, end):
    times, notes = {}, {}

    def step(name, alg, params):
        r, took, warn = run(alg, params)
        times[name] = times.get(name, 0) + took
        if warn:
            notes[name] = warn
        return r

    t0 = time.perf_counter()
    season = f'"date_wib" >= to_date(\'{start}\') AND "date_wib" <= to_date(\'{end}\')'
    ins = [step("extract season", "native:extractbyexpression", {"INPUT": l, "EXPRESSION": season,
                                                                 "OUTPUT": "TEMPORARY_OUTPUT"})["OUTPUT"] for l in layers]
    merged = step("merge", "native:mergevectorlayers", {"LAYERS": ins, "CRS": "EPSG:9489", "OUTPUT": "TEMPORARY_OUTPUT"})["OUTPUT"]
    n_merged = count(merged)
    r = step("extract by location", "native:extractbylocation", {"INPUT": merged, "PREDICATE": [6], "INTERSECT": area,
                                                                  "OUTPUT": "TEMPORARY_OUTPUT"})
    det = step("delete fid", "native:deletecolumn", {"INPUT": r["OUTPUT"], "COLUMN": ["fid"], "OUTPUT": "TEMPORARY_OUTPUT"})["OUTPUT"]
    n_det = count(det)
    cl = step("ST-DBSCAN", "native:stdbscanclustering", {"INPUT": det, "DATETIME_FIELD": "t_utc", "MIN_SIZE": 5, "EPS": 750,
                                                         "EPS2": 48 * 3600000, "DBSCAN*": False, "FIELD_NAME": "CLUSTER_ID",
                                                         "SIZE_FIELD_NAME": "CLUSTER_SIZE", "OUTPUT": "TEMPORARY_OUTPUT"})["OUTPUT"]
    inev = step("extract clustered", "native:extractbyexpression", {"INPUT": cl, "EXPRESSION": '"CLUSTER_ID" IS NOT NULL',
                                                                     "OUTPUT": "TEMPORARY_OUTPUT"})["OUTPUT"]
    ag = step("aggregate", "native:aggregate", agg_params(inev, AGGS))["OUTPUT"]
    safe = step("convex hull", "native:geometrybyexpression", {"INPUT": ag, "OUTPUT_GEOMETRY": 0, "WITH_Z": False,
                                                                "WITH_M": False, "EXPRESSION": SAFE_HULL,
                                                                "OUTPUT": "TEMPORARY_OUTPUT"})["OUTPUT"]
    ev = step("convex hull", "native:convexhull", {"INPUT": safe, "OUTPUT": "TEMPORARY_OUTPUT"})["OUTPUT"]
    wp = step("raster sampling", "native:rastersampling", {"INPUT": cl, "RASTERCOPY": peat, "COLUMN_PREFIX": "peat_",
                                                           "OUTPUT": "TEMPORARY_OUTPUT"})["OUTPUT"]
    st = step("statistics, join, split", "qgis:statisticsbycategories", {
        "INPUT": wp, "VALUES_FIELD_NAME": "peat_1", "CATEGORIES_FIELD_NAME": ["CLUSTER_ID"], "OUTPUT": "TEMPORARY_OUTPUT"})["OUTPUT"]
    j = step("statistics, join, split", "native:joinattributestable", {
        "INPUT": ev, "FIELD": "event", "INPUT_2": st, "FIELD_2": "CLUSTER_ID", "FIELDS_TO_COPY": ["mean"], "METHOD": 1,
        "DISCARD_NONMATCHING": False, "PREFIX": "peat_", "OUTPUT": "TEMPORARY_OUTPUT"})["OUTPUT"]
    step("statistics, join, split", "native:extractbyexpression", {"INPUT": j, "EXPRESSION": '"peat_mean" >= 0.5',
                                                                   "OUTPUT": "TEMPORARY_OUTPUT", "FAIL_OUTPUT": "TEMPORARY_OUTPUT"})
    total = time.perf_counter() - t0
    print(f"{label}: {n_merged:,} detections in the dates, {n_det:,} in the area, {count(ev):,} events; {total:.1f} s",
          flush=True)
    for k, v in times.items():
        print(f"    {k:26s} {v:6.2f} s  {v / total:5.1%}  {notes.get(k, '')}", flush=True)
    return times, det, inev, merged


profile("A. Kalimantan Tengah, 2019-07-01 to 2019-09-14", [snpp, noaa], kab, "2019-07-01", "2019-09-14")
profile("B. Kalimantan Tengah, 2019-07-01 to 2019-11-30", [snpp, noaa], kab, "2019-07-01", "2019-11-30")
_, det_c, inev_c, merged_c = profile("C. Kalimantan, five provinces, 2019-01-01 to 2019-12-31", [snpp, noaa], kalimantan,
                                     "2019-01-01", "2019-12-31")

# --- 3. speed-ups at size C -----------------------------------------------------------------------------------------
print("\nReading less: the season of B from hotspots_snpp", flush=True)
B_EXPR = '"date_wib" >= to_date(\'2019-07-01\') AND "date_wib" <= to_date(\'2019-11-30\')'
B_SQL = "\"date_wib\" >= '2019-07-01' AND \"date_wib\" <= '2019-11-30'"


def timed_count(lyr, request=None):
    t = time.perf_counter()
    n = sum(1 for _ in lyr.getFeatures(request or QgsFeatureRequest()))
    return n, time.perf_counter() - t


copy = OUT / "hotspots.gpkg"
o = QgsVectorFileWriter.SaveVectorOptions()
o.driverName, o.layerName = "GPKG", "hotspots_snpp"
QgsVectorFileWriter.writeAsVectorFormatV3(snpp, str(copy), QgsCoordinateTransformContext(), o)
DAY_EXPR = '"date_wib" = to_date(\'2019-09-14\')'
DAY_SQL = "\"date_wib\" = '2019-09-14'"


def reading(label):
    full = QgsVectorLayer(f"{copy.as_posix()}|layername=hotspots_snpp", "c", "ogr")
    for name, expr, sql in (("July to November", B_EXPR, B_SQL), ("14 September", DAY_EXPR, DAY_SQL)):
        r, t1, _ = run("native:extractbyexpression", {"INPUT": full, "EXPRESSION": expr, "OUTPUT": "TEMPORARY_OUTPUT"})
        sub = QgsVectorLayer(f"{copy.as_posix()}|layername=hotspots_snpp|subset={sql}", "sub", "ogr")
        n, t2 = timed_count(sub)
        print(f"  {label}, {name}: Extract by expression {t1:.2f} s ({count(r['OUTPUT']):,}); filter on load "
              f"(subset string), reading {n:,} in {t2:.2f} s", flush=True)


print(f"  hotspots_snpp: {snpp.featureCount():,} rows")
reading("no attribute index")
r, took, _ = run("native:createattributeindex", {"INPUT": QgsVectorLayer(f"{copy.as_posix()}|layername=hotspots_snpp", "c", "ogr"),
                                                 "FIELD": "date_wib"})
print(f"  Create attribute index on date_wib: {took:.2f} s")
reading("with the attribute index")

print("\nThe spatial index and the area polygons, size C (merged detections of 2019)", flush=True)
mlay = QgsProcessingUtils.mapLayerFromString(merged_c, ctx)
print(f"  merged layer: {mlay.featureCount():,} features, spatial index {mlay.hasSpatialIndex()}")
base, took, warn = run("native:extractbylocation", {"INPUT": merged_c, "PREDICATE": [6], "INTERSECT": kalimantan,
                                                    "OUTPUT": "TEMPORARY_OUTPUT"})
print(f"  as in the script: {took:.2f} s, {count(base['OUTPUT']):,}, warning {warn}")
r, t_idx, _ = run("native:createspatialindex", {"INPUT": merged_c})
print(f"  spatial index now {mlay.hasSpatialIndex()}")
r, took, warn = run("native:extractbylocation", {"INPUT": merged_c, "PREDICATE": [6], "INTERSECT": kalimantan,
                                                 "OUTPUT": "TEMPORARY_OUTPUT"})
print(f"  after Create spatial index ({t_idx:.2f} s): {took:.2f} s, {count(r['OUTPUT']):,}, warning {warn}")


def ids(out):
    lyr = QgsProcessingUtils.mapLayerFromString(out, ctx)
    return {(f["t_utc"].toString("yyyy-MM-ddThh:mm"), round(f["latitude"], 5), round(f["longitude"], 5), f["satellite"])
            for f in lyr.getFeatures()}


base_ids = ids(base["OUTPUT"])
r, t_sub, _ = run("native:subdivide", {"INPUT": kalimantan, "MAX_NODES": 256, "OUTPUT": "TEMPORARY_OUTPUT"})
subd = r["OUTPUT"]
print(f"  Subdivide, 256 vertices: {t_sub:.2f} s, {count(subd):,} polygons")
for label, area in (("subdivided (multipart, see check_ch17_more.py)", subd),):
    r, took, _ = run("native:extractbylocation", {"INPUT": merged_c, "PREDICATE": [6], "INTERSECT": area,
                                                  "OUTPUT": "TEMPORARY_OUTPUT"})
    s = ids(r["OUTPUT"])
    print(f"  against the {label} polygons: {took:.2f} s, {len(s):,}, identical set {s == base_ids}")
for tol in (100, 1000):
    r, t_simp, _ = run("native:coveragesimplify", {"INPUT": kalimantan, "TOLERANCE": tol / 111320.0,
                                                   "PRESERVE_BOUNDARY": False, "OUTPUT": "TEMPORARY_OUTPUT"})
    simp = r["OUTPUT"]
    r, took, _ = run("native:extractbylocation", {"INPUT": merged_c, "PREDICATE": [6], "INTERSECT": simp,
                                                  "OUTPUT": "TEMPORARY_OUTPUT"})
    s = ids(r["OUTPUT"])
    print(f"  Simplify coverage, tolerance about {tol} m ({tol / 111320.0:.5f} degrees): {t_simp:.2f} s, "
          f"{vertices(QgsProcessingUtils.mapLayerFromString(simp, ctx)):,} vertices; then {took:.2f} s, {len(s):,}; "
          f"lost {len(base_ids - s):,}, gained {len(s - base_ids):,}")
# the kabupaten of each detection on simplified kabupaten: qgis/check_ch17_more.py

print("\nThe file format of the detections: hotspots_snpp, every row", flush=True)
fmts = {}
for drv, ext in (("GPKG", "gpkg"), ("FlatGeobuf", "fgb"), ("CSV", "csv")):
    path = OUT / f"snpp.{ext}"
    o = QgsVectorFileWriter.SaveVectorOptions()
    o.driverName = drv
    if drv == "CSV":
        o.layerOptions = ["GEOMETRY=AS_XY"]
    t = time.perf_counter()
    QgsVectorFileWriter.writeAsVectorFormatV3(snpp, str(path), QgsCoordinateTransformContext(), o)
    fmts[drv] = (path, time.perf_counter() - t)
csvl = QgsVectorLayer(f"file:///{fmts['CSV'][0].as_posix()}?delimiter=,&xField=X&yField=Y&crs=EPSG:9489&detectTypes=yes",
                      "csv", "delimitedtext")
layers = {"GPKG": QgsVectorLayer(str(fmts["GPKG"][0]), "g", "ogr"), "FlatGeobuf": QgsVectorLayer(str(fmts["FlatGeobuf"][0]), "f", "ogr"),
          "CSV": csvl}
for k, lyr in layers.items():
    n, t_read = timed_count(lyr)
    r, took, _ = run("native:extractbyexpression", {"INPUT": lyr, "EXPRESSION": B_EXPR, "OUTPUT": "TEMPORARY_OUTPUT"})
    fd = lyr.fields()
    print(f"  {k:10s}: written {fmts[k][1]:.1f} s, {fmts[k][0].stat().st_size:,} bytes; read {n:,} features "
          f"{t_read:.2f} s; season of B {took:.2f} s, {count(r['OUTPUT']):,}; date_wib {fd.field('date_wib').typeName()}, "
          f"t_utc {fd.field('t_utc').typeName()}", flush=True)

# the aggregates and the fire season script with the safe hull: qgis/check_ch17_more.py
