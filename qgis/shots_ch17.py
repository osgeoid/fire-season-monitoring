"""Screenshots of Chapter 17: the dialog of Geometry by expression with the expression that makes every event outline
a polygon, a map of event 2150, the event of two detections whose hull is a line, and the model fire_events of
Chapter 12 in the Model Designer with that step added. It also writes
figures/raw/ch17-checks.txt.
Run with: SHOT_TIMEOUT=500 python qgis/shoot.py ch17
Needs FIRE_WORK/ch17 from qgis/check_ch17_more.py (C_fire_events.gpkg, C_detections_with_peat.gpkg) and
qgis/check_ch17_agg.py (in_events_B.gpkg).
"""
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, os.environ["SHOT_LIB"])
import processing  # noqa: E402
from qgis.core import (QgsApplication, QgsCoordinateReferenceSystem, QgsCoordinateTransform,  # noqa: E402
                       QgsPalLayerSettings, QgsProject, QgsRectangle, QgsTextBufferSettings, QgsTextFormat,
                       QgsVectorLayer, QgsVectorLayerSimpleLabeling)
from qgis.PyQt.QtGui import QColor  # noqa: E402
from qgis.PyQt.QtWidgets import QApplication, QLabel, QLineEdit  # noqa: E402
from qgis.utils import iface  # noqa: E402

import shotlib as s  # noqa: E402

HERE = Path(os.environ["SHOT_LIB"])
sys.path.insert(0, str(HERE))
from fire_season_script import SAFE_HULL  # noqa: E402

P = QgsProject.instance()
notes = []
CH17 = Path(os.environ["FIRE_WORK"]) / "ch17"
DATA = HERE.parent / "sample-data"


def save_notes():
    (s.OUT / "ch17-checks.txt").write_text("\n".join(notes) + "\n", encoding="utf-8")


def settle(n=20):
    for _ in range(n):
        QApplication.processEvents()
        time.sleep(0.1)


def start():
    s.light()
    P.clear()
    P.setCrs(QgsCoordinateReferenceSystem("EPSG:9489"))
    settle(5)


def hull():
    """The event table as the script makes it (Aggregate, two values are enough to show), then the dialog."""
    src = QgsVectorLayer(str(CH17 / "in_events_B.gpkg"), "in events", "ogr")
    agg = processing.run("native:aggregate", {
        "INPUT": src, "GROUP_BY": '"CLUSTER_ID"', "OUTPUT": "memory:",
        "AGGREGATES": [{"aggregate": "first_value", "input": '"CLUSTER_ID"', "name": "event", "type": 2, "length": 0,
                        "precision": 0},
                       {"aggregate": "count", "input": '"CLUSTER_ID"', "name": "n", "type": 2, "length": 0,
                        "precision": 0}]})["OUTPUT"]
    agg.setName("Aggregated")
    P.addMapLayer(agg)
    settle(10)
    alg = QgsApplication.processingRegistry().algorithmById("native:geometrybyexpression")
    d = processing.createAlgorithmDialog(alg, {"INPUT": agg.id(), "OUTPUT_GEOMETRY": 0, "WITH_Z": False,
                                               "WITH_M": False, "EXPRESSION": SAFE_HULL})
    d.show()
    settle(5)
    d.resize(1100, 560)
    settle(10)
    for le in d.findChildren(QLineEdit):
        if "with_variable" in le.text():
            le.setCursorPosition(0)  # show the start of the expression, not its end
    settle(5)
    notes.append(f"17-hull: '{d.windowTitle()}'; input {agg.featureCount():,} features, geometry type "
                 f"{agg.geometryType()}; labels "
                 f"{[l.text() for l in d.findChildren(QLabel) if l.isVisible() and l.text() and len(l.text()) < 60]}")
    d.grab().save(str(s.OUT / "17-hull.png"))
    d.close()
    save_notes()


def label(layer, expression, colour):
    st = QgsPalLayerSettings()
    st.fieldName = expression
    st.isExpression = True
    fmt = QgsTextFormat()
    fmt.setSize(11)
    fmt.setColor(QColor(colour))
    buf = QgsTextBufferSettings()
    buf.setEnabled(True)
    buf.setSize(1.2)
    fmt.setBuffer(buf)
    st.setFormat(fmt)
    layer.setLabeling(QgsVectorLayerSimpleLabeling(st))
    layer.setLabelsEnabled(True)


def event2150():
    for lyr in P.mapLayersByName("Aggregated"):
        P.removeMapLayer(lyr.id())
    iface.messageBar().clearWidgets()
    prov = QgsVectorLayer(str(DATA / "kalteng_boundaries.gpkg") + "|layername=provinsi", "provinsi", "ogr")
    ev = QgsVectorLayer(str(CH17 / "C_fire_events.gpkg") + '|subset="event" IN (1521, 2150)', "fire events", "ogr")
    det = QgsVectorLayer(str(CH17 / "C_detections_with_peat.gpkg") + '|subset="CLUSTER_ID" IN (1521, 2150)',
                         "detections", "ogr")
    for lyr in (prov, ev, det):
        P.addMapLayer(lyr)
    prov.renderer().symbol().setColor(QColor("#f2efe6"))
    prov.renderer().symbol().symbolLayer(0).setStrokeColor(QColor("#888888"))
    ev.renderer().symbol().setColor(QColor(230, 85, 13, 90))
    ev.renderer().symbol().symbolLayer(0).setStrokeColor(QColor("#e6550d"))
    det.renderer().symbol().setColor(QColor("#7a0177"))
    det.renderer().symbol().setSize(2.2)
    label(ev, "'event ' || \"event\" || ', ' || \"n\" || ' detections'", "#a63603")
    for lyr in (prov, ev, det):
        lyr.triggerRepaint()
    for f in ev.getFeatures():
        notes.append(f"event {f['event']}: n {f['n']}, days {f['days']}, area {f.geometry().area():,.1f} m2, "
                     f"bounding box {f.geometry().boundingBox().toString(5)}")
    notes.append(f"detections of 1521 and 2150: {sum(1 for _ in det.getFeatures())}")
    box = QgsRectangle()
    for f in ev.getFeatures():
        box.combineExtentWith(f.geometry().boundingBox())
    box = box.buffered(max(box.width(), box.height()) * 0.15)
    tr = QgsCoordinateTransform(ev.crs(), P.crs(), P)
    iface.mapCanvas().setExtent(tr.transformBoundingBox(box))
    settle(40)
    notes.append(f"17-event2150: canvas scale 1:{iface.mapCanvas().scale():,.0f}, extent "
                 f"{iface.mapCanvas().extent().toString(5)}")
    s.snap("17-event2150")
    save_notes()


def model():
    """fire_events as qgis/model_ch12.py builds it now, with the Geometry by expression step before the hull."""
    from qgis.core import QgsProcessingModelAlgorithm
    from qgis.gui import QgsMessageBar, QgsModelDesignerDialog
    from qgis.PyQt.QtCore import Qt
    from qgis.PyQt.QtWidgets import QGraphicsView
    import model_ch12 as mc
    folder = CH17 / "models"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "fire_events.model3"
    assert mc.build_inner().toFile(str(path))
    m = QgsProcessingModelAlgorithm()
    assert m.fromFile(str(path))
    d = QgsModelDesignerDialog(s.window())
    d.setModel(m)
    d.resize(1400, 1000)
    d.show()
    settle(20)
    for bar in d.findChildren(QgsMessageBar):
        bar.clearWidgets()
    settle(5)
    view = d.findChild(QGraphicsView)
    view.fitInView(view.scene().itemsBoundingRect().adjusted(-30, -30, 30, 30), Qt.AspectRatioMode.KeepAspectRatio)
    settle(20)
    d.grab().save(str(s.OUT / "17-model.png"))
    notes.append(f"17-model: '{d.windowTitle()}'; steps " + "; ".join(
        f"{c.description()} ({c.algorithmId()})" for c in sorted(m.childAlgorithms().values(), key=lambda c: c.position().y())))
    d.hide()
    d.deleteLater()
    save_notes()


if os.environ.get("SHOT_NAME", "ch17") == "ch17":
    s.run("ch17", [start, hull, event2150, model])
