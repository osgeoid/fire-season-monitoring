"""Screenshots of Chapter 5: the DBSCAN and ST-DBSCAN dialogs, the clusters of each on the map over the largest DBSCAN
cluster, and the check by aggregate expressions.
Run with: python qgis/shoot.py ch05

The project starts where Chapter 3 ends (shots_ch03.state() and more_sensors()); the scenario then builds viirs and
viirs_season as section 1 of the chapter does. It also writes figures/raw/ch05-checks.txt.
"""
import os
import sys

sys.path.insert(0, os.environ["SHOT_LIB"])
import processing  # noqa: E402
from qgis.core import (QgsApplication, QgsMarkerSymbol, QgsProperty, QgsRectangle, QgsRuleBasedRenderer,  # noqa: E402
                       QgsSymbolLayer)
from qgis.PyQt.QtWidgets import QAbstractSpinBox, QCheckBox, QComboBox, QLabel, QLineEdit  # noqa: E402
from qgis.utils import iface  # noqa: E402

import shotlib as s  # noqa: E402
import shots_ch02 as c2  # noqa: E402
import shots_ch03 as c3  # noqa: E402

P = c2.P
notes = c2.notes
SEASON = '"kabupaten" IS NOT NULL AND "date_wib" >= to_date(@season_start) AND "date_wib" <= to_date(@season_end)'
HUE = 'color_hsl(("CLUSTER_ID" * 47) % 360, 70, 45)'
GPKG = c2.GPKG
MS_PER_H = 3600 * 1000


def state():
    c3.state()
    c3.more_sensors()
    for key in ("modis",):
        P.removeMapLayer(getattr(c3.s, key).id())


def viirs():
    from qgis.core import QgsProcessingContext, QgsProcessingFeedback

    class Feedback(QgsProcessingFeedback):
        def __init__(self):
            super().__init__()
            self.errors = []

        def reportError(self, error, fatalError=False):
            self.errors.append(error[:200])

        def pushWarning(self, warning):
            self.errors.append("warning: " + warning[:200])

    def n(lay):
        return sum(1 for _ in lay.getFeatures())
    inputs = [c3.s.snpp, c3.s.noaa20]
    notes.append(f"merge inputs: {[(l.name(), l.source(), n(l)) for l in inputs]}")
    fb = Feedback()
    try:
        processing.run("native:mergevectorlayers", {"LAYERS": inputs, "CRS": "EPSG:9489",
                                                    "OUTPUT": f'ogr:dbname=\'{GPKG.as_posix()}\' table="viirs_direct" (geom)'}, feedback=fb)
        d = c2.load("viirs_direct")
        notes.append(f"merge straight into the GeoPackage (GUI): {n(d)} features; feedback {len(fb.errors)} messages, first {fb.errors[:3]}")
        P.removeMapLayer(d.id())
    except Exception as e:
        notes.append(f"merge straight into the GeoPackage (GUI) raised: {str(e)[:300]}; feedback {fb.errors[:3]}")
    mem = processing.run("native:mergevectorlayers", {"LAYERS": inputs, "CRS": "EPSG:9489", "OUTPUT": "memory:"})["OUTPUT"]
    fids = [f["fid"] for f in mem.getFeatures()]
    notes.append(f"merge to a temporary layer (GUI): {mem.featureCount()}; fid values distinct {len(set(fids))}")
    dropped = processing.run("native:deletecolumn", {"INPUT": mem, "COLUMN": ["fid"],
                                                     "OUTPUT": f'ogr:dbname=\'{GPKG.as_posix()}\' table="viirs" (geom)'})
    s.viirs = c2.load("viirs")
    notes.append(f"temporary merge, Drop field(s) fid, into the GeoPackage (GUI): {n(s.viirs)}")
    processing.run("native:extractbyexpression", {"INPUT": s.viirs, "EXPRESSION": SEASON,
                                                  "OUTPUT": f'ogr:dbname=\'{GPKG.as_posix()}\' table="viirs_season" (geom)'})
    s.season = c2.load("viirs_season")
    for lay in (c3.s.snpp, c3.s.noaa20, s.viirs):
        P.layerTreeRoot().findLayer(lay.id()).setItemVisibilityChecked(False)
    notes.append(f"viirs {n(s.viirs)} fields {s.viirs.fields().names()[-3:]}; viirs_season {n(s.season)}")


def labels():
    for alg in ("native:mergevectorlayers", "native:extractbyexpression", "native:dbscanclustering",
                "native:stdbscanclustering"):
        a = QgsApplication.processingRegistry().algorithmById(alg)
        notes.append(f"{alg}: '{a.displayName()}' in '{a.group()}'; " +
                     "; ".join(f"{p.name()}='{p.description()}'" for p in a.parameterDefinitions()) +
                     "; outputs " + ", ".join(f"{o.name()}='{o.description()}'" for o in a.outputDefinitions()))


def dialog_shot(name, alg, params, size=(1000, 760)):
    def step():
        dialog = processing.createAlgorithmDialog(alg, params)
        dialog.setMinimumSize(*size)
        dialog.show()
        c2.settle(10)
        dialog.resize(*size)
        c2.settle(10)
        vis = [w for w in dialog.findChildren(QLabel) if w.isVisible() and w.text() and len(w.text()) < 100]
        spins = [(w.objectName(), w.text()) for w in dialog.findChildren(QAbstractSpinBox) if w.isVisible()]
        combos = [c.currentText() for c in dialog.findChildren(QComboBox) if c.isVisible()]
        lines = [w.text() for w in dialog.findChildren(QLineEdit) if w.isVisible() and w.text()]
        checks = [(c.text(), c.isChecked()) for c in dialog.findChildren(QCheckBox) if c.isVisible() and c.text()]
        notes.append(f"{name}: labels {[w.text() for w in vis]}; spin boxes {spins}; combos {combos}; lines {lines}; checks {checks}")
        dialog.grab().save(str(s.OUT / f"{name}.png"))
        dialog.close()
    step.__name__ = "dialog_" + name.replace("-", "_")
    return step


def style(layer):
    sym = QgsMarkerSymbol.createSimple({"name": "circle", "size": "1.6", "outline_style": "no"})
    sym.symbolLayer(0).setDataDefinedProperty(QgsSymbolLayer.Property.FillColor, QgsProperty.fromExpression(HUE))
    noise = QgsMarkerSymbol.createSimple({"name": "circle", "size": "1.0", "color": "150,150,150,160", "outline_style": "no"})
    root = QgsRuleBasedRenderer.Rule(None)
    r1 = QgsRuleBasedRenderer.Rule(sym, filterExp='"CLUSTER_ID" IS NOT NULL', label="in a cluster")
    r0 = QgsRuleBasedRenderer.Rule(noise, filterExp='"CLUSTER_ID" IS NULL', label="noise")
    root.appendChild(r0)
    root.appendChild(r1)
    layer.setRenderer(QgsRuleBasedRenderer(root))
    layer.triggerRepaint()
    iface.layerTreeView().refreshLayerSymbology(layer.id())


def dbscan():
    s.db = processing.run("native:dbscanclustering", {"INPUT": s.season, "MIN_SIZE": 5, "EPS": 750, "DBSCAN*": False,
                                                       "FIELD_NAME": "CLUSTER_ID", "SIZE_FIELD_NAME": "CLUSTER_SIZE",
                                                       "OUTPUT": "memory:Clusters"})["OUTPUT"]
    s.db.setName("Clusters (DBSCAN)")
    P.addMapLayer(s.db)
    P.layerTreeRoot().findLayer(s.season.id()).setItemVisibilityChecked(False)
    style(s.db)
    sizes = {}
    for f in s.db.getFeatures():
        if f["CLUSTER_ID"] is not None:
            sizes[f["CLUSTER_ID"]] = sizes.get(f["CLUSTER_ID"], 0) + 1
    big = max(sizes, key=sizes.get)
    box = QgsRectangle()
    for f in s.db.getFeatures(f'"CLUSTER_ID" = {big}'):
        box.combineExtentWith(f.geometry().boundingBox())
    box.grow(3000)
    s.view_box = box
    iface.mapCanvas().setExtent(box)
    iface.mapCanvas().refresh()
    c2.settle(40, 0.2)
    kab = {f["kabupaten"] for f in s.db.getFeatures(f'"CLUSTER_ID" = {big}')}
    days = sorted({f["date_wib"] for f in s.db.getFeatures(f'"CLUSTER_ID" = {big}')})
    notes.append(f"DBSCAN: {len(sizes)} clusters, largest {big} with {sizes[big]}, kabupaten {kab}, "
                 f"WIB days {days[0].toString('yyyy-MM-dd')} to {days[-1].toString('yyyy-MM-dd')} ({len(days)} with a detection); "
                 f"view {box.width():.0f} x {box.height():.0f} m")
    s.snap("05-dbscan-map")


def stdbscan():
    s.ev = processing.run("native:stdbscanclustering", {"INPUT": s.season, "DATETIME_FIELD": "t_utc", "MIN_SIZE": 5,
                                                         "EPS": 750, "EPS2": 48 * MS_PER_H, "DBSCAN*": False,
                                                         "FIELD_NAME": "CLUSTER_ID", "SIZE_FIELD_NAME": "CLUSTER_SIZE",
                                                         "OUTPUT": f'ogr:dbname=\'{GPKG.as_posix()}\' table="viirs_events" (geom)'})["OUTPUT"]
    s.ev = c2.load("viirs_events")
    P.layerTreeRoot().findLayer(s.db.id()).setItemVisibilityChecked(False)
    style(s.ev)
    iface.mapCanvas().setExtent(s.view_box)
    iface.mapCanvas().refresh()
    c2.settle(40, 0.2)
    from qgis.core import QgsFeatureRequest
    req = QgsFeatureRequest().setFilterRect(s.view_box)
    ids = {f["CLUSTER_ID"] for f in s.ev.getFeatures(req) if f["CLUSTER_ID"] is not None}
    notes.append(f"ST-DBSCAN 48 h: viirs_events {s.ev.featureCount()}; events with a detection in the view: {len(ids)}")
    s.snap("05-stdbscan-map")


def stdbscan_quiet():
    """Chapter 5's result for the next chapter, without pictures."""
    processing.run("native:stdbscanclustering", {"INPUT": s.season, "DATETIME_FIELD": "t_utc", "MIN_SIZE": 5, "EPS": 750,
                                                 "EPS2": 48 * MS_PER_H, "DBSCAN*": False, "FIELD_NAME": "CLUSTER_ID",
                                                 "SIZE_FIELD_NAME": "CLUSTER_SIZE",
                                                 "OUTPUT": f'ogr:dbname=\'{GPKG.as_posix()}\' table="viirs_events" (geom)'})
    s.ev = c2.load("viirs_events")


def write_notes():
    c2.close_tables()
    P.write(str(c2.HOME / "kalteng.qgz"))
    (s.OUT / "ch05-checks.txt").write_text("\n".join(notes).replace("\u2014", "-") + "\n", encoding="utf-8")


if os.environ.get("SHOT_NAME", "ch05") == "ch05":
  s.run("ch05", [s.light, c2.watchdog, state, viirs, labels, write_notes,
               dialog_shot("05-dbscan", "native:dbscanclustering",
                           {"INPUT": "viirs_season", "MIN_SIZE": 5, "EPS": 750, "DBSCAN*": False}, size=(1000, 700)),
               dbscan, write_notes,
               dialog_shot("05-stdbscan", "native:stdbscanclustering",
                           {"INPUT": "viirs_season", "DATETIME_FIELD": "t_utc", "MIN_SIZE": 5, "EPS": 750,
                            "EPS2": 48 * MS_PER_H, "DBSCAN*": False}, size=(1000, 800)),
               stdbscan, write_notes,
               c3.calculator("05-check", "ev", 'count_distinct("CLUSTER_ID")'), write_notes])
