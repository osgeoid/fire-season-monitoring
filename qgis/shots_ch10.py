"""Screenshots of Chapter 10: the Mesh page of the Data Source Manager, the Symbology pages of the wind mesh, the wind
as streamlines over the province at one time step with the Temporal Controller, the Mesh Calculator with a dasarian
sum, the rain of Oct III, and the dialog of Export time series values from points of a mesh dataset.
Run with: python qgis/shoot.py ch10   (SHOT_ONLY=crash runs only the test of the time series export on the wind)

Needs work2/ch10/rain_oct3.dat from qgis/check_ch10.py and the kabupaten in FIRE_WORK/kalteng.gpkg.
It also writes figures/raw/ch10-checks.txt.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, os.environ["SHOT_LIB"])
import processing  # noqa: E402
from qgis.core import (Qgis, QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsDateTimeRange,  # noqa: E402
                       QgsFillSymbol, QgsGeometry, QgsInterval, QgsMeshDatasetIndex, QgsMeshLayer,
                       QgsMeshRendererVectorSettings, QgsPointXY, QgsProject, QgsVectorLayer)
from qgis.PyQt.QtCore import QDate, QDateTime, QTime, QTimeZone  # noqa: E402
from qgis.PyQt.QtWidgets import (QApplication, QComboBox, QDockWidget, QLabel, QLineEdit, QPlainTextEdit,  # noqa: E402
                                 QTabWidget, QTextEdit)
from qgis.utils import iface  # noqa: E402

import shotlib as s  # noqa: E402
import shots_ch05 as c5  # noqa: E402  (its run is guarded by SHOT_NAME)

P = QgsProject.instance()
notes = []
WORK = Path(os.environ["FIRE_WORK"])
GPKG = WORK / "kalteng.gpkg"
ROOT = Path(os.environ["SHOT_LIB"]).parent          # QGIS --code runs the file without __file__
WIND = ROOT / "sample-data" / "kalteng_era5_wind_2019.nc"
RAIN = ROOT / "sample-data" / "kalteng_era5_rain_2019.nc"
UTC = QTimeZone.utc()


def save_notes():
    (s.OUT / ("ch10-crash-checks.txt" if os.environ.get("SHOT_ONLY") == "crash" else "ch10-checks.txt")).write_text("\n".join(notes).replace("\u2014", "-") + "\n", encoding="utf-8")


def settle(n=20):
    import time
    for _ in range(n):
        QApplication.processEvents()
        time.sleep(0.1)


def visible_text(d):
    labels = [w.text() for w in d.findChildren(QLabel) if w.isVisible() and w.text() and len(w.text()) < 90]
    combos = [c.currentText() for c in d.findChildren(QComboBox) if c.isVisible()]
    tabs = [[t.tabText(i) for i in range(t.count())] for t in d.findChildren(QTabWidget) if t.isVisible()]
    return f"labels {labels}; combos {combos}; tabs {tabs}"


def province_extent(buffer=25000):
    tr = QgsCoordinateTransform(s.kab.crs(), P.crs(), P)
    return tr.transformBoundingBox(s.kab.extent()).buffered(buffer)


def start():
    s.light()
    P.setCrs(QgsCoordinateReferenceSystem("EPSG:9489"))
    s.kab = QgsVectorLayer(f"{GPKG.as_posix()}|layername=kabupaten", "kabupaten", "ogr")
    s.kab.renderer().setSymbol(QgsFillSymbol.createSimple({"style": "no", "outline_color": "40,40,40,255", "outline_width": "0.35"}))
    P.addMapLayer(s.kab)
    notes.append(f"kabupaten {s.kab.featureCount()} {s.kab.crs().authid()}")
    save_notes()


def source_manager():
    iface.openDataSourceManagerPage("mesh")
    settle(15)
    dlg = [w for w in QApplication.topLevelWidgets() if w.isVisible() and "Data Source" in w.windowTitle()]
    d = dlg[0]
    d.resize(1000, 640)
    from qgis.PyQt.QtWidgets import QListWidget
    for lw in d.findChildren(QListWidget):
        for i in range(lw.count()):
            if lw.item(i).text() == "Mesh":
                lw.setCurrentRow(i)
    settle(10)
    for e in d.findChildren(QLineEdit):
        if e.isVisible() and e.isEnabled():
            e.setText(str(WIND))
            break
    settle(10)
    notes.append(f"10-add-mesh: '{d.windowTitle()}' {visible_text(d)}")
    d.grab().save(str(s.OUT / "10-add-mesh.png"))
    d.hide()
    save_notes()


def add_meshes():
    s.wind = QgsMeshLayer(str(WIND), "kalteng_era5_wind_2019", "mdal")
    s.rain = QgsMeshLayer(str(RAIN), "kalteng_era5_rain_2019", "mdal")
    P.addMapLayers([s.rain, s.wind])
    P.setCrs(QgsCoordinateReferenceSystem("EPSG:9489"))
    root = P.layerTreeRoot()
    node = root.findLayer(s.kab.id())
    root.insertChildNode(0, node.clone())
    node.parent().removeChildNode(node)
    root.findLayer(s.rain.id()).setItemVisibilityChecked(False)
    for lay in (s.wind, s.rain):
        dp = lay.dataProvider()
        groups = [(i, lay.datasetGroupMetadata(QgsMeshDatasetIndex(i)).name(), dp.datasetCount(i)) for i in range(dp.datasetGroupCount())]
        tp = lay.temporalProperties()
        notes.append(f"{lay.name()}: valid {lay.isValid()}, crs {lay.crs().authid()}, groups {groups}; temporal active "
                     f"{tp.isActive()}, extent {tp.timeExtent().begin().toString('yyyy-MM-dd HH:mm t')} to "
                     f"{tp.timeExtent().end().toString('yyyy-MM-dd HH:mm t')}, reference "
                     f"{tp.referenceTime().toString('yyyy-MM-dd HH:mm t')}")
    # wind: magnitude in colour, streamlines on top
    rs = s.wind.rendererSettings()
    rs.setActiveScalarDatasetGroup(0)
    rs.setActiveVectorDatasetGroup(0)
    sc = rs.scalarSettings(0)
    sc.setClassificationMinimumMaximum(0, 6)
    shader = sc.colorRampShader()
    shader.setMinimumValue(0)
    shader.setMaximumValue(6)
    from qgis.core import QgsStyle
    shader.setSourceColorRamp(QgsStyle.defaultStyle().colorRamp("YlGnBu"))
    shader.classifyColorRamp(7, -1)
    sc.setColorRampShader(shader)
    sc.setOpacity(0.85)
    rs.setScalarSettings(0, sc)
    vs = rs.vectorSettings(0)
    vs.setSymbology(QgsMeshRendererVectorSettings.Symbology.Arrows)
    from qgis.PyQt.QtGui import QColor
    vs.setColor(QColor(30, 30, 30))
    vs.setLineWidth(0.5)
    vs.setOnUserDefinedGrid(True)
    vs.setUserGridCellWidth(28)
    vs.setUserGridCellHeight(28)
    arrows = vs.arrowSettings()
    notes.append(f"arrow settings: shaft method {arrows.shaftLengthMethod()}, min {arrows.minShaftLength()} max {arrows.maxShaftLength()}, "
                 f"head {arrows.arrowHeadWidthRatio()} x {arrows.arrowHeadLengthRatio()}")
    rs.setVectorSettings(0, vs)
    s.wind.setRendererSettings(rs)
    s.wind.triggerRepaint()
    # the temporal controller: 6-hour steps over the season; frame 301 is 2019-09-14 06:00 UTC
    tc = iface.mapCanvas().temporalController()
    tc.setTemporalExtents(QgsDateTimeRange(QDateTime(QDate(2019, 7, 1), QTime(0, 0), UTC),
                                           QDateTime(QDate(2019, 12, 1), QTime(0, 0), UTC)))
    tc.setFrameDuration(QgsInterval(6, Qgis.TemporalUnit.Hours))
    tc.setNavigationMode(Qgis.TemporalNavigationMode.Animated)
    tc.setCurrentFrameNumber(301)
    for dock in s.window().findChildren(QDockWidget):
        if "emporal" in dock.objectName() or "emporal" in dock.windowTitle():
            dock.show()
            notes.append(f"temporal dock '{dock.objectName()}' '{dock.windowTitle()}'")
    iface.mapCanvas().setExtent(province_extent())
    iface.mapCanvas().refresh()
    save_notes()


def wind_snap():
    iface.messageBar().clearWidgets()
    r = iface.mapCanvas().temporalRange()
    notes.append(f"10-wind-map: canvas time {r.begin().toString('yyyy-MM-dd HH:mm t')} to {r.end().toString('yyyy-MM-dd HH:mm t')}; "
                 f"temporal on {iface.mapCanvas().mapSettings().isTemporal()}")
    for dock in s.window().findChildren(QDockWidget):
        if "emporal" in dock.objectName():
            notes.append(f"  temporal dock {visible_text(dock)}")
    s.snap("10-wind-map")
    save_notes()


def identify():
    """What the Identify tool reports for the wind at the node 114.00 E, 2.25 S, at frame 301."""
    from qgis.gui import QgsMapToolIdentify
    t = QgsMapToolIdentify(iface.mapCanvas())
    pt = QgsCoordinateTransform(QgsCoordinateReferenceSystem("EPSG:4326"), P.crs(), P).transform(QgsPointXY(114.0, -2.25))
    from qgis.core import QgsIdentifyContext
    ctx = QgsIdentifyContext()
    ctx.setTemporalRange(iface.mapCanvas().temporalRange())     # what the Identify tool takes from the canvas
    res = t.identify(QgsGeometry.fromPointXY(pt), QgsMapToolIdentify.IdentifyMode.TopDownAll, [s.wind],
                     QgsMapToolIdentify.Type.MeshLayer, ctx)
    for r in res:
        notes.append(f"identify {r.mLayer.name()}: label '{r.mLabel}' attributes {dict(r.mAttributes)} derived {dict(r.mDerivedAttributes)}")
    if not res:
        notes.append("identify: no result")
    docks = [d.windowTitle() for d in s.window().findChildren(QDockWidget) if "dentify" in d.windowTitle()]
    notes.append(f"identify tool action '{iface.actionIdentify().text()}'; docks {docks}")
    save_notes()


def props(name, tab_index, tab_word):
    def prep(d):
        d.resize(1000, 760)
        settle(10)
        tips = []
        for t in d.findChildren(QTabWidget):
            if t.isVisible() and t.count() == 5:
                tips = [t.tabToolTip(i) for i in range(t.count())]
                t.setCurrentIndex(tab_index)
        settle(10)
        notes.append(f"{name}: '{d.windowTitle()}' tab tooltips {tips}; {visible_text(d)}")
        save_notes()

    def step():
        s.snap_dialog(name, lambda: iface.showLayerProperties(s.wind, "mOptsPage_Style"), prep)
    step.__name__ = f"props_{tab_word}"
    return step


def mesh_calc():
    menus = [m for m in s.window().menuBar().actions() if m.text().replace("&", "") == "Mesh"]
    acts = [a for m in menus for a in m.menu().actions() if a.text().replace("&", "").startswith("Mesh Calculator")]
    notes.append(f"Mesh menu: {[a.text() for m in menus for a in m.menu().actions()]}")
    iface.setActiveLayer(s.rain)

    def prep(d):
        d.resize(1000, 1000)
        settle(10)
        for e in d.findChildren(QTextEdit) + d.findChildren(QPlainTextEdit):
            if e.isVisible():
                e.setPlainText('sum_aggr("Total precipitation of the UTC day")')
        combos = [c for c in d.findChildren(QComboBox)]
        notes.append("10-mesh-calc combos: " + str([(c.objectName(), [c.itemText(i) for i in range(min(c.count(), 12))], c.count())
                                                   for c in combos]))
        for c in combos:
            items = [c.itemText(i) for i in range(c.count())]
            if "ASCII" in " ".join(items) or "DAT" in " ".join(items):
                hit = [i for i, t in enumerate(items) if "ASCII" in t and "DAT" in t.upper() or t.startswith("DAT")]
                if hit:
                    c.setCurrentIndex(hit[0])
            if "2019-10-21 00:00:00" in items and "2019-11-30 00:00:00" in items:
                c.setCurrentIndex(items.index("2019-10-21 00:00:00") if "art" in c.objectName() or c.currentIndex() == 0
                                  else items.index("2019-10-31 00:00:00"))
        edits = [e for e in d.findChildren(QLineEdit) if e.isVisible() and e.isEnabled()]
        notes.append("10-mesh-calc line edits: " + str([(e.objectName(), e.text()) for e in edits]))
        for e in edits:
            if e.objectName() == "mOutputGroupNameLineEdit" or ("roup" in e.objectName() and "ame" in e.objectName()):
                e.setText("rain_oct3")
            elif e.text() == "" and e.objectName() == "":           # the line of the Output file widget
                e.setText(str(WORK / "ch10" / "rain_oct3_gui.dat"))
        from qgis.PyQt.QtWidgets import QScrollArea
        for sa in d.findChildren(QScrollArea):
            sa.verticalScrollBar().setValue(sa.verticalScrollBar().maximum())
        settle(10)
        notes.append(f"10-mesh-calc: '{d.windowTitle()}' {visible_text(d)}")
        save_notes()
    s.snap_dialog("10-mesh-calc", acts[0].trigger, prep)


def rain_map():
    ok = s.rain.addDatasets(str(WORK / "ch10" / "rain_oct3.dat"))
    dp = s.rain.dataProvider()
    gi = dp.datasetGroupCount() - 1
    meta = s.rain.datasetGroupMetadata(QgsMeshDatasetIndex(gi))
    dm = s.rain.datasetMetadata(QgsMeshDatasetIndex(gi, 0))
    notes.append(f"rain_oct3 added {ok}: group {gi} '{meta.name()}', {dp.datasetCount(gi)} dataset(s), min {meta.minimum():.1f} "
                 f"max {meta.maximum():.1f}, time {dm.time()} h")
    rs = s.rain.rendererSettings()
    rs.setActiveScalarDatasetGroup(gi)
    sc = rs.scalarSettings(gi)
    shader = sc.colorRampShader()
    from qgis.core import QgsStyle
    shader.setMinimumValue(0)
    shader.setMaximumValue(200)
    shader.setSourceColorRamp(QgsStyle.defaultStyle().colorRamp("Blues"))
    shader.classifyColorRamp(9, -1)
    sc.setClassificationMinimumMaximum(0, 200)
    sc.setColorRampShader(shader)
    rs.setScalarSettings(gi, sc)
    s.rain.setRendererSettings(rs)
    root = P.layerTreeRoot()
    root.findLayer(s.wind.id()).setItemVisibilityChecked(False)
    root.findLayer(s.rain.id()).setItemVisibilityChecked(True)
    iface.mapCanvas().temporalController().setCurrentFrameNumber(4 * 116 + 2)      # 2019-10-25 12:00 UTC, inside Oct III
    s.rain.triggerRepaint()
    iface.mapCanvas().refresh()
    save_notes()


def rain_snap():
    iface.messageBar().clearWidgets()
    r = iface.mapCanvas().temporalRange()
    notes.append(f"10-rain-map: canvas time {r.begin().toString('yyyy-MM-dd HH:mm t')}")
    s.snap("10-rain-map")
    save_notes()


def export_dialog():
    pts = processing.run("native:pointonsurface", {"INPUT": s.kab, "ALL_PARTS": False, "OUTPUT": "memory:kabupaten_points"})["OUTPUT"]
    pts.setName("kabupaten_points")
    P.addMapLayer(pts)
    step = c5.dialog_shot("10-export-dialog", "native:meshexporttimeseries",
                          {"INPUT": s.rain, "DATASET_GROUPS": [0],
                           "STARTING_TIME": {"type": "dataset-time-step", "value": [0, 0]},
                           "FINISHING_TIME": {"type": "dataset-time-step", "value": [0, 152]},
                           "TIME_STEP": 24, "INPUT_POINTS": pts, "COORDINATES_DIGITS": 3, "DATASET_DIGITS": 2},
                          size=(1000, 760))
    step()


def crash_test():
    """Export time series values on the wind (a vector group), in the QGIS window. Headless it crashed QGIS."""
    notes.append("crash test: starting Export time series values on the wind group")
    save_notes()
    pts = processing.run("native:pointonsurface", {"INPUT": s.kab, "ALL_PARTS": False, "OUTPUT": "memory:"})["OUTPUT"]
    out = WORK / "ch10" / "wind_points_gui.csv"
    r = processing.run("native:meshexporttimeseries", {
        "INPUT": s.wind, "DATASET_GROUPS": [0],
        "STARTING_TIME": {"type": "dataset-time-step", "value": [0, 0]},
        "FINISHING_TIME": {"type": "dataset-time-step", "value": [0, 3]},
        "TIME_STEP": 6, "INPUT_POINTS": pts, "COORDINATES_DIGITS": 3, "DATASET_DIGITS": 2, "OUTPUT": str(out)})
    notes.append(f"crash test: finished, {r}; {out.read_text(encoding='utf-8').splitlines()[:3] if out.exists() else 'no file'}")
    save_notes()


def done():
    notes.extend(n for n in c5.notes if n.startswith("10-"))
    save_notes()


if os.environ.get("SHOT_NAME", "ch10") == "ch10":
    if os.environ.get("SHOT_ONLY") == "crash":
        s.run("ch10-crash", [start, add_meshes, crash_test])
    else:
        s.run("ch10", [start, source_manager, add_meshes, lambda: None, lambda: None, wind_snap, identify,
                       props("10-symbology-datasets", 0, "Datasets"), props("10-symbology-vectors", 2, "Vectors"),
                       mesh_calc, rain_map, lambda: None, lambda: None, rain_snap, export_dialog, done])
