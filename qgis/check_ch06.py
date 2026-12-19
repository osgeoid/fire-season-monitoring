"""Measure what Chapter 6 states: one row per fire event, with start, end, duration, hull and growth, made with the
Aggregate algorithm and again with a virtual layer.

Needs `viirs_events` in the GeoPackage of FIRE_WORK, left by qgis/check_ch05.py.
Run with: python-qgis.bat -u qgis/check_ch06.py
"""
import os
import statistics
import sys
import tempfile
import time
from pathlib import Path

from qgis.core import (QgsApplication, QgsExpression, QgsExpressionContext, QgsExpressionContextUtils,
                       QgsFeatureRequest, QgsGeometry, QgsProject, QgsVectorLayer)

app = QgsApplication([], False)
app.initQgis()
sys.path.append(str(Path(QgsApplication.prefixPath()) / "python" / "plugins"))
from processing.core.Processing import Processing  # noqa: E402
import processing  # noqa: E402
Processing.initialize()

WORK = Path(os.environ.get("FIRE_WORK", Path(tempfile.gettempdir()) / "fire-season-monitoring"))
GPKG = (WORK / "kalteng.gpkg").as_posix()
P = QgsProject.instance()
ev = QgsVectorLayer(f"{GPKG}|layername=viirs_events", "viirs_events", "ogr")
assert ev.isValid()
P.addMapLayer(ev)
print("viirs_events:", ev.featureCount(), "fields", ev.fields().names())
clustered = sum(1 for _ in ev.getFeatures(QgsFeatureRequest(QgsExpression('"CLUSTER_ID" IS NOT NULL'))))
print("clustered detections:", clustered, "; noise:", ev.featureCount() - clustered)

# --- 1. Aggregate ---------------------------------------------------------------------------------------------------
INT, DBL, STR, DATE, DT = 2, 6, 10, 14, 16
aggs = [
    {"aggregate": "first_value", "input": '"CLUSTER_ID"', "name": "event", "type": INT, "length": 0, "precision": 0},
    {"aggregate": "count", "input": '"fid"', "name": "n", "type": INT, "length": 0, "precision": 0},
    {"aggregate": "minimum", "input": '"t_utc"', "name": "t_start", "type": DT, "length": 0, "precision": 0},
    {"aggregate": "maximum", "input": '"t_utc"', "name": "t_end", "type": DT, "length": 0, "precision": 0},
    {"aggregate": "minimum", "input": '"date_wib"', "name": "first_day", "type": DATE, "length": 0, "precision": 0},
    {"aggregate": "maximum", "input": '"date_wib"', "name": "last_day", "type": DATE, "length": 0, "precision": 0},
    {"aggregate": "count_distinct", "input": '"date_wib"', "name": "days", "type": INT, "length": 0, "precision": 0},
    {"aggregate": "majority", "input": '"kabupaten"', "name": "kabupaten", "type": STR, "length": 0, "precision": 0},
    {"aggregate": "count_distinct", "input": '"kabupaten"', "name": "n_kab", "type": INT, "length": 0, "precision": 0},
]
t = time.perf_counter()
only = processing.run("native:extractbyexpression", {"INPUT": ev, "EXPRESSION": '"CLUSTER_ID" IS NOT NULL', "OUTPUT": "memory:"})["OUTPUT"]
agg = processing.run("native:aggregate", {"INPUT": only, "GROUP_BY": '"CLUSTER_ID"', "AGGREGATES": aggs, "OUTPUT": "memory:"})["OUTPUT"]
print(f"Aggregate: {agg.featureCount()} rows, {time.perf_counter() - t:.1f} s; geometry {agg.wkbType()}; fields {agg.fields().names()}")
t = time.perf_counter()
hull = processing.run("native:convexhull", {"INPUT": agg, "OUTPUT": "memory:"})["OUTPUT"]
print(f"Convex hull: {hull.featureCount()} rows, {time.perf_counter() - t:.1f} s; fields {hull.fields().names()}")

rows = {}
for f in hull.getFeatures():
    g = f.geometry()
    dur_h = (f["t_end"].toSecsSinceEpoch() - f["t_start"].toSecsSinceEpoch()) / 3600
    span = f["first_day"].daysTo(f["last_day"]) + 1
    rows[f["event"]] = dict(n=f["n"], km2=g.area() / 1e6, hours=dur_h, span=span, days=f["days"], kab=f["kabupaten"],
                            n_kab=f["n_kab"], first=f["first_day"].toString("yyyy-MM-dd"), last=f["last_day"].toString("yyyy-MM-dd"),
                            gtype=g.type())
print("sum of n over events:", sum(r["n"] for r in rows.values()), "= clustered:", sum(r["n"] for r in rows.values()) == clustered)
n = [r["n"] for r in rows.values()]
km2 = [r["km2"] for r in rows.values()]
span = [r["span"] for r in rows.values()]
print(f"detections per event: median {statistics.median(n)}, mean {statistics.mean(n):.1f}, max {max(n)}")
print(f"hull km2: median {statistics.median(km2):.2f}, max {max(km2):.1f}, zero area (points in a line) {sum(a == 0 for a in km2)}")
print(f"span in days (first to last WIB day, inclusive): median {statistics.median(span)}, max {max(span)}; one day {sum(s == 1 for s in span)} "
      f"({sum(s == 1 for s in span) / len(span):.1%}); 7 days or more {sum(s >= 7 for s in span)}; 30 or more {sum(s >= 30 for s in span)}")
print(f"active days vs span: events with a gap day {sum(r['days'] < r['span'] for r in rows.values())}")
print(f"events in more than one kabupaten: {sum(r['n_kab'] > 1 for r in rows.values())}")
top = sorted(rows.items(), key=lambda kv: -kv[1]["n"])[:5]
for k, r in top:
    print(f"  event {k}: n {r['n']}, {r['km2']:.1f} km2, {r['first']} to {r['last']} ({r['span']} days, {r['days']} active), {r['kab']}, n_kab {r['n_kab']}")
by_kab = {}
for r in rows.values():
    by_kab[r["kab"]] = by_kab.get(r["kab"], 0) + 1
print("events by majority kabupaten:", sorted(by_kab.items(), key=lambda kv: -kv[1]))
starts = {}
for r in rows.values():
    starts[r["first"][:7]] = starts.get(r["first"][:7], 0) + 1
print("events by month of first day:", dict(sorted(starts.items())))

# growth: km2 per day of span, and the hull of the largest event day by day
for r in rows.values():
    r["km2_day"] = r["km2"] / r["span"]
g = sorted(r["km2_day"] for r in rows.values())
print(f"km2 per day (hull / span): median {statistics.median(g):.2f}, max {g[-1]:.1f}")
big = top[0][0]
pts = [(f["date_wib"].toString("yyyy-MM-dd"), f.geometry()) for f in ev.getFeatures(QgsFeatureRequest(QgsExpression(f'"CLUSTER_ID" = {big}')))]
days = sorted({d for d, _ in pts})
series = []
for d in days:
    gs = [geom for dd, geom in pts if dd <= d]
    series.append((d, sum(1 for dd, _ in pts if dd == d), round(QgsGeometry.collectGeometry(gs).convexHull().area() / 1e6, 1)))
print(f"largest event {big}, day by day (WIB date, new detections, hull km2 so far):", series)

# --- 2. virtual layer ------------------------------------------------------------------------------------------------
q = ("SELECT CLUSTER_ID AS event, count(*) AS n, min(t_utc) AS t_start, max(t_utc) AS t_end, "
     "min(date_wib) AS first_day, max(date_wib) AS last_day, count(DISTINCT date_wib) AS days, "
     "ST_Area(ST_ConvexHull(ST_Collect(geometry))) / 1000000 AS km2 "
     "FROM viirs_events WHERE CLUSTER_ID IS NOT NULL GROUP BY CLUSTER_ID")
t = time.perf_counter()
vl = QgsVectorLayer(f"?query={q}", "events_sql", "virtual")
vrows = {f["event"]: f for f in vl.getFeatures()}
print(f"virtual layer: valid {vl.isValid()}, {len(vrows)} rows, {time.perf_counter() - t:.1f} s; fields {vl.fields().names()}; "
      f"types {[vl.fields().field(i).typeName() for i in range(vl.fields().count())]}")
mism_n = [k for k, f in vrows.items() if f["n"] != rows[k]["n"]]
mism_a = [k for k, f in vrows.items() if abs((f["km2"] or 0) - rows[k]["km2"]) > 1e-6]
mism_d = [k for k, f in vrows.items() if f["days"] != rows[k]["days"]]
print(f"agree with Aggregate: n differs {len(mism_n)}, km2 differs {len(mism_a)}, days differs {len(mism_d)}; "
      f"sum n {sum(f['n'] for f in vrows.values())}")
f0 = vrows[big]
print("virtual row of the largest event:", [f0[k] for k in ("event", "n", "t_start", "t_end", "first_day", "last_day", "days", "km2")])

# --- 3. the expressions of the chapter, on the hull layer -----------------------------------------------------------
P.addMapLayer(hull)
ctx = QgsExpressionContext(QgsExpressionContextUtils.globalProjectLayerScopes(hull))
fb = next(hull.getFeatures(QgsFeatureRequest(QgsExpression(f'"event" = {big}'))))
ctx.setFeature(fb)
for ex in ('day("last_day" - "first_day") + 1', '"last_day" - "first_day"', 'hour("t_end" - "t_start")',
           '"area" / 1000000', 'round("area" / 1000000 / (day("last_day" - "first_day") + 1), 2)', 'num_points($geometry)',
           'area($geometry) / 1000000'):
    e = QgsExpression(ex)
    print(f"  {ex} on event {big}: {e.evaluate(ctx)!r}{' ERROR ' + e.evalErrorString() if e.hasEvalError() else ''}")
for ex in ('count("CLUSTER_ID")', 'count_missing("CLUSTER_ID")', 'count_distinct("CLUSTER_ID")', 'maximum("CLUSTER_SIZE")'):
    c2 = QgsExpressionContext(QgsExpressionContextUtils.globalProjectLayerScopes(ev))
    e = QgsExpression(ex)
    print(f"  on viirs_events {ex}: {e.evaluate(c2)!r}")
# a virtual layer with column types given
q2 = ("SELECT CLUSTER_ID AS event, min(t_utc) AS t_start /*:datetime*/, min(date_wib) AS first_day /*:date*/, "
      "count(*) AS n /*:int*/ FROM viirs_events WHERE CLUSTER_ID IS NOT NULL GROUP BY CLUSTER_ID")
v2 = QgsVectorLayer(f"?query={q2}", "typed", "virtual")
r2 = next(v2.getFeatures())
print("typed virtual layer:", v2.isValid(), [(fl.name(), fl.typeName()) for fl in v2.fields()], [r2[i] for i in range(4)])
print("sum of km2: hull", round(sum(r["km2"] for r in rows.values()), 2), "virtual", round(sum(f["km2"] for f in vrows.values()), 2))
