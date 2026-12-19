"""Screenshots of Chapter 6: the Aggregate dialog, the fire events as convex hulls, their attribute table, and the
same table by SQL.
Run with: python qgis/shoot.py ch06

The project starts where Chapter 5 ends (shots_ch05: viirs_season and viirs_events with a window of 48 hours).
It also writes figures/raw/ch06-checks.txt.
"""
import os
import sys

sys.path.insert(0, os.environ["SHOT_LIB"])
import processing  # noqa: E402
from qgis.core import (QgsApplication, QgsFeatureRequest, QgsFillSymbol, QgsProperty, QgsSymbolLayer,  # noqa: E402
                       QgsVectorLayer)
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import QLabel, QTableView  # noqa: E402
from qgis.utils import iface  # noqa: E402

import shotlib as s  # noqa: E402
import shots_ch02 as c2  # noqa: E402
import shots_ch03 as c3  # noqa: E402
import shots_ch05 as c5  # noqa: E402  (its run is guarded below by SHOT_NAME)

P = c2.P
notes = c2.notes
GPKG = c2.GPKG
INT, DBL, STR, DATE, DT = 2, 6, 10, 14, 16
AGGS = [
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
SQL = ("SELECT CLUSTER_ID AS event,\n       count(*) AS n,\n       min(t_utc) AS t_start,\n       max(t_utc) AS t_end,\n"
       "       min(date_wib) AS first_day,\n       max(date_wib) AS last_day,\n       count(DISTINCT date_wib) AS days,\n"
       "       ST_Area(ST_ConvexHull(ST_Collect(geometry))) / 1000000 AS km2\nFROM viirs_events\n"
       "WHERE CLUSTER_ID IS NOT NULL\nGROUP BY CLUSTER_ID")


def state():
    c5.state()
    c5.viirs()
    c5.stdbscan_quiet()


def labels():
    for alg in ("native:aggregate", "native:convexhull"):
        a = QgsApplication.processingRegistry().algorithmById(alg)
        notes.append(f"{alg}: '{a.displayName()}' in '{a.group()}'; " +
                     "; ".join(f"{p.name()}='{p.description()}'" for p in a.parameterDefinitions()))


def extract():
    s.only = processing.run("native:extractbyexpression", {"INPUT": c5.s.ev, "EXPRESSION": '"CLUSTER_ID" IS NOT NULL',
                                                           "OUTPUT": "memory:Matching features"})["OUTPUT"]
    P.addMapLayer(s.only)
    notes.append(f"in an event: {s.only.featureCount()}")


def aggregate_dialog():
    dialog = processing.createAlgorithmDialog("native:aggregate", {"INPUT": s.only, "GROUP_BY": '"CLUSTER_ID"', "AGGREGATES": AGGS})
    dialog.setMinimumSize(1200, 820)
    dialog.show()
    c2.settle(10)
    dialog.resize(1200, 820)
    c2.settle(10)
    labels_ = [w.text() for w in dialog.findChildren(QLabel) if w.isVisible() and w.text() and len(w.text()) < 100]
    heads = []
    for tv in dialog.findChildren(QTableView):
        if tv.isVisible() and tv.model() is not None:
            m = tv.model()
            heads.append([m.headerData(c, Qt.Orientation.Horizontal) for c in range(m.columnCount())])
            tv.resizeColumnsToContents()
    from qgis.PyQt.QtWidgets import QAbstractButton
    buttons = [b.toolTip() or b.text() for b in dialog.findChildren(QAbstractButton) if b.isVisible() and (b.toolTip() or b.text())]
    notes.append(f"06-aggregate: labels {labels_}; table headers {heads}; buttons {buttons[:30]}")
    c2.settle(5)
    dialog.grab().save(str(s.OUT / "06-aggregate.png"))
    dialog.close()


def events():
    agg = processing.run("native:aggregate", {"INPUT": s.only, "GROUP_BY": '"CLUSTER_ID"', "AGGREGATES": AGGS, "OUTPUT": "memory:"})["OUTPUT"]
    processing.run("native:convexhull", {"INPUT": agg, "OUTPUT": f'ogr:dbname=\'{GPKG.as_posix()}\' table="fire_events" (geom)'})
    s.fe = c2.load("fire_events")
    for name, expr, ftype in (("span_days", 'day("last_day" - "first_day") + 1', "int"),
                              ("km2", '"area" / 1000000', "double"),
                              ("km2_per_day", 'round("area" / 1000000 / "span_days", 2)', "double")):
        c3.add_field(s.fe, name, expr, ftype)
    sym = QgsFillSymbol.createSimple({"color": "230,85,13,90", "outline_color": "160,40,0,255", "outline_width": "0.3"})
    s.fe.renderer().setSymbol(sym)
    s.fe.triggerRepaint()
    for lay in (s.only, c5.s.ev, c5.s.season):
        node = P.layerTreeRoot().findLayer(lay.id())
        if node:
            node.setItemVisibilityChecked(False)
    iface.layerTreeView().refreshLayerSymbology(s.fe.id())
    iface.mapCanvas().setExtent(c2.s.kab.extent())
    iface.mapCanvas().refresh()
    c2.settle(40, 0.2)
    big = next(s.fe.getFeatures(QgsFeatureRequest().setFilterExpression('"event" = 2139')))
    notes.append(f"fire_events {s.fe.featureCount()}; fields {s.fe.fields().names()}; event 2139: n {big['n']}, span {big['span_days']}, "
                 f"km2 {big['km2']:.1f}, per day {big['km2_per_day']}; sum n {sum(f['n'] for f in s.fe.getFeatures())}")
    s.snap("06-events")


def sort_table():
    cfg = s.fe.attributeTableConfig()
    cfg.setSortExpression('"n"')
    cfg.setSortOrder(Qt.SortOrder.DescendingOrder)
    s.fe.setAttributeTableConfig(cfg)


def virtual():
    s.vl = QgsVectorLayer(f"?layer=ogr:{GPKG.as_posix()}|layername=viirs_events:viirs_events:UTF-8&query={SQL}", "events_sql", "virtual")
    P.addMapLayer(s.vl)
    rows = list(s.vl.getFeatures())
    notes.append(f"events_sql: valid {s.vl.isValid()}, {len(rows)} rows, fields {[(f.name(), f.typeName()) for f in s.vl.fields()]}, "
                 f"sum n {sum(r['n'] for r in rows)}")
    cfg = s.vl.attributeTableConfig()
    cfg.setSortExpression('"n"')
    cfg.setSortOrder(Qt.SortOrder.DescendingOrder)
    s.vl.setAttributeTableConfig(cfg)


def write_notes():
    c2.close_tables()
    P.write(str(c2.HOME / "kalteng.qgz"))
    (s.OUT / "ch06-checks.txt").write_text("\n".join(notes).replace("\u2014", "-") + "\n", encoding="utf-8")


SHOW = ("event", "n", "first_day", "last_day", "days", "kabupaten", "n_kab", "span_days", "km2", "km2_per_day")
if os.environ.get("SHOT_NAME", "ch06") == "ch06":
    s.run("ch06", [s.light, c2.watchdog, state, labels, extract, write_notes, aggregate_dialog, events, write_notes,
                   sort_table, c3.table("06-table", "fe", show=SHOW, size=(1100, 360)), write_notes,
                   virtual, c3.table("06-sql", "vl", size=(1100, 360)), write_notes])
