"""A follow-up to check_ch17.py: which aggregate of the event table costs the time.

The event table of fire_season_script.py at sizes B (Kalimantan Tengah, July to November 2019) and C (the five
provinces of Kalimantan, 2019): all nine aggregates, then each alone, with the temporary layers of the run before
released each time; and the counts of Statistics by categories for comparison.

Plain Python with PyQGIS: python-qgis.bat -u qgis/check_ch17_agg.py. Needs FIRE_WORK (kalteng.gpkg of Chapter 3).
"""
import gc
import os
import sys
import tempfile
import time
from pathlib import Path

from qgis.core import (QgsApplication, QgsProcessingContext, QgsProcessingFeedback, QgsProcessingUtils, QgsProject,
                       QgsVectorLayer)

app = QgsApplication([], False)
app.initQgis()
sys.path.append(str(Path(QgsApplication.prefixPath()) / "python" / "plugins"))
from processing.core.Processing import Processing  # noqa: E402
import processing  # noqa: E402

Processing.initialize()
HERE = Path(sys.argv[0]).resolve().parent
DATA = HERE.parent / "sample-data"
WORK = Path(os.environ.get("FIRE_WORK", Path(tempfile.gettempdir()) / "fire-season-monitoring"))
fb = QgsProcessingFeedback()
AGGS = [("first_value", '"CLUSTER_ID"', "event", 2), ("count", '"CLUSTER_ID"', "n", 2),
        ("minimum", '"t_utc"', "t_start", 16), ("maximum", '"t_utc"', "t_end", 16),
        ("minimum", '"date_wib"', "first_day", 14), ("maximum", '"date_wib"', "last_day", 14),
        ("count_distinct", '"date_wib"', "days", 2),
        ("majority", '"kabupaten"', "kabupaten", 10), ("count_distinct", '"kabupaten"', "n_kab", 2)]

work = WORK / "kalteng.gpkg"
snpp = QgsVectorLayer(f"{work.as_posix()}|layername=hotspots_snpp", "hotspots_snpp", "ogr")
noaa = QgsVectorLayer(f"{work.as_posix()}|layername=hotspots_noaa20", "hotspots_noaa20", "ogr")
kab = QgsVectorLayer(str(DATA / "kalteng_boundaries.gpkg") + "|layername=kabupaten", "kabupaten", "ogr")
kalimantan = QgsVectorLayer(str(DATA / "kalteng_boundaries.gpkg") +
                            "|layername=provinsi|subset=\"provinsi\" LIKE 'Kalimantan%'", "kalimantan", "ogr")
OUT = WORK / "ch17"
OUT.mkdir(parents=True, exist_ok=True)


def events_file(tag, area, start, end):
    """The detections in events, as fire_season_script.py makes them, saved to a GeoPackage."""
    ctx = QgsProcessingContext()
    ctx.setProject(QgsProject.instance())
    expr = f'"date_wib" >= to_date(\'{start}\') AND "date_wib" <= to_date(\'{end}\')'

    def run(alg, params):
        return processing.run(alg, params, context=ctx, feedback=fb, is_child_algorithm=True)["OUTPUT"]

    ins = [run("native:extractbyexpression", {"INPUT": l, "EXPRESSION": expr, "OUTPUT": "TEMPORARY_OUTPUT"})
           for l in (snpp, noaa)]
    m = run("native:mergevectorlayers", {"LAYERS": ins, "CRS": "EPSG:9489", "OUTPUT": "TEMPORARY_OUTPUT"})
    d = run("native:extractbylocation", {"INPUT": m, "PREDICATE": [6], "INTERSECT": area, "OUTPUT": "TEMPORARY_OUTPUT"})
    d = run("native:deletecolumn", {"INPUT": d, "COLUMN": ["fid"], "OUTPUT": "TEMPORARY_OUTPUT"})
    cl = run("native:stdbscanclustering", {"INPUT": d, "DATETIME_FIELD": "t_utc", "MIN_SIZE": 5, "EPS": 750,
                                           "EPS2": 48 * 3600000, "DBSCAN*": False, "FIELD_NAME": "CLUSTER_ID",
                                           "SIZE_FIELD_NAME": "CLUSTER_SIZE", "OUTPUT": "TEMPORARY_OUTPUT"})
    path = OUT / f"in_events_{tag}.gpkg"
    run("native:extractbyexpression", {"INPUT": cl, "EXPRESSION": '"CLUSTER_ID" IS NOT NULL', "OUTPUT": str(path)})
    return path


def timed(alg, params):
    """One algorithm on a freshly opened layer, in a context of its own, so nothing is left from the run before."""
    gc.collect()
    ctx = QgsProcessingContext()
    ctx.setProject(QgsProject.instance())
    t = time.perf_counter()
    r = processing.run(alg, params, context=ctx, feedback=fb, is_child_algorithm=True)
    took = time.perf_counter() - t
    n = QgsProcessingUtils.mapLayerFromString(r["OUTPUT"], ctx).featureCount()
    ctx.temporaryLayerStore().removeAllMapLayers()
    return took, n


for tag, area, start, end in (("B", kab, "2019-07-01", "2019-11-30"), ("C", kalimantan, "2019-01-01", "2019-12-31")):
    path = events_file(tag, area, start, end)
    src = QgsVectorLayer(str(path), "in events", "ogr")
    print(f"\n{tag}: {src.featureCount():,} detections in events", flush=True)

    def agg(aggs):
        return timed("native:aggregate", {"INPUT": QgsVectorLayer(str(path), "in events", "ogr"),
                                          "GROUP_BY": '"CLUSTER_ID"', "OUTPUT": "TEMPORARY_OUTPUT",
                                          "AGGREGATES": [{"aggregate": a, "input": i, "name": nm, "type": t,
                                                          "length": 0, "precision": 0} for a, i, nm, t in aggs]})

    for i in range(2):
        took, n = agg(AGGS)
        print(f"  all nine, run {i + 1}: {took:.2f} s, {n:,} events", flush=True)
    for a in AGGS:
        took, n = agg([a])
        print(f"  {a[0]:<15} of {a[1]:<14}: {took:.2f} s", flush=True)
    took, n = timed("qgis:statisticsbycategories", {"INPUT": QgsVectorLayer(str(path), "in events", "ogr"),
                                                    "VALUES_FIELD_NAME": "", "CATEGORIES_FIELD_NAME": ["CLUSTER_ID"],
                                                    "OUTPUT": "TEMPORARY_OUTPUT"})
    print(f"  Statistics by categories, the count by CLUSTER_ID: {took:.2f} s, {n:,} rows", flush=True)
