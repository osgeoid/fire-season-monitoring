"""Screenshots of Chapter 4: the layer made temporal, the temporal controller on 14 September, the animation export,
the heatmap renderer, kernel density, and hexagons per day.
Run with: python qgis/shoot.py ch04

The project starts where Chapter 3 ends (hotspots_snpp with date_wib; shots_ch03.state()).
The scenario also writes figures/raw/ch04-checks.txt.
"""
import os
import sys

sys.path.insert(0, os.environ["SHOT_LIB"])
import processing  # noqa: E402
from qgis.core import (Qgis, QgsDateTimeRange, QgsExpression, QgsFeatureRequest, QgsGradientColorRamp,  # noqa: E402
                       QgsHeatmapRenderer, QgsInterval, QgsRasterLayer, QgsRectangle, QgsSingleBandPseudoColorRenderer,
                       QgsStyle, QgsUnitTypes)
from qgis.gui import QgsAttributeTableFilterModel  # noqa: E402
from qgis.PyQt.QtCore import QDate, QDateTime, Qt, QTime  # noqa: E402
from qgis.PyQt.QtWidgets import QAbstractButton, QCheckBox, QComboBox, QDockWidget, QLabel, QToolButton  # noqa: E402
from qgis.utils import iface  # noqa: E402

import shotlib as s  # noqa: E402
import shots_ch02 as c2  # noqa: E402
import shots_ch03 as c3  # noqa: E402

P = c2.P
notes = c2.notes
KAL = '"kabupaten" IS NOT NULL'
SEASON = f'{KAL} AND "date_wib" >= to_date(@season_start) AND "date_wib" <= to_date(@season_end)'
EXTENT = QgsRectangle(330000, 9560000, 1090000, 10130000)


def kab():
    r = QgsRectangle(c2.s.kab.extent())
    r.grow(10000)
    return r


def state():
    c3.state()
    s.snpp = c2.s.hs
    s.snpp.setSubsetString(KAL)                     # the chapter's first step: only the province
    notes.append(f"hotspots_snpp filtered to the province: {s.snpp.featureCount()}")
    iface.mapCanvas().setExtent(EXTENT)
    iface.mapCanvas().refresh()
    c2.settle(20, 0.2)


def temporal_props():
    tp = s.snpp.temporalProperties()
    tp.setIsActive(True)
    tp.setMode(Qgis.VectorTemporalMode.FeatureDateTimeInstantFromField)
    tp.setStartField("date_wib")
    tp.setFixedDuration(1)
    tp.setDurationUnits(Qgis.TemporalUnit.Days)

    def look(dialog):
        dialog.resize(1000, 640)
        c2.settle(10)
        labels = [w.text() for w in dialog.findChildren(QLabel) if w.isVisible() and w.text() and len(w.text()) < 80]
        combos = [c.currentText() for c in dialog.findChildren(QComboBox) if c.isVisible()]
        checks = [(c.text(), c.isChecked()) for c in dialog.findChildren(QCheckBox) if c.isVisible() and c.text()]
        notes.append(f"04-temporal: labels {labels}; combos {combos}; checks {checks}")
    s.snap_dialog("04-temporal", lambda: iface.showLayerProperties(s.snpp, "mOptsPage_Temporal"), look)


def dock():
    for d in iface.mainWindow().findChildren(QDockWidget):
        if d.metaObject().className() == "QgsTemporalControllerDockWidget" or "emporal" in d.windowTitle():
            return d
    return None


def set_range(nav):
    """As a reader types it into the two boxes, which hold UTC (shots_probe_ch04_range.py)."""
    nav.setTemporalExtents(QgsDateTimeRange(QDateTime(QDate(2019, 7, 1), QTime(0, 0), Qt.TimeSpec.UTC),
                                            QDateTime(QDate(2019, 12, 1), QTime(0, 0), Qt.TimeSpec.UTC)))
    nav.setFrameDuration(QgsInterval(1, Qgis.TemporalUnit.Days))


def controller():
    d = dock()
    if d is None:
        iface.mainWindow().findChild(QAbstractButton, "mActionTemporalController")
    for a in iface.mainWindow().findChildren(type(iface.actionPan())):
        if a.objectName() == "mActionTemporalController" and not a.isChecked():
            a.trigger()
    c2.settle(10)
    d = dock()
    nav = iface.mapCanvas().temporalController()
    nav.setNavigationMode(Qgis.TemporalNavigationMode.Animated)
    set_range(nav)
    c2.settle(10)
    nav.setCurrentFrameNumber(75)
    from qgis.core import QgsMarkerSymbol
    s.snpp.renderer().setSymbol(QgsMarkerSymbol.createSimple({"name": "circle", "size": "1.4", "color": "215,25,28,220",
                                                             "outline_color": "120,0,0,255", "outline_width": "0.1"}))
    s.snpp.triggerRepaint()
    iface.layerTreeView().refreshLayerSymbology(s.snpp.id())
    iface.mapCanvas().setExtent(kab())
    iface.mapCanvas().refresh()
    c2.settle(60, 0.25)
    r = nav.dateTimeRangeForFrameNumber(75)
    notes.append(f"controller: dock {d.windowTitle() if d else None}; frames {nav.totalFrameCount()}; frame 75 "
                 f"{r.begin().toString('yyyy-MM-dd hh:mm')} to {r.end().toString('yyyy-MM-dd hh:mm')}")
    if d:
        labels = [w.text() for w in d.findChildren(QLabel) if w.isVisible() and w.text()]
        tips = [b.toolTip() for b in d.findChildren(QToolButton) if b.isVisible() and b.toolTip()]
        notes.append(f"controller dock labels {labels}; buttons {tips}")
    s.snap("04-controller")


def visible_table():
    """Does the attribute table's Show Features Visible on Map follow the temporal controller?"""
    c2.close_tables()
    dialog = iface.showAttributeTable(s.snpp)
    c2.s.tables = [dialog]
    view = c2.dual(dialog)
    view.setFilterMode(QgsAttributeTableFilterModel.FilterMode.ShowVisible)
    c2.settle(40, 0.2)
    model = view.tableView().model()
    notes.append(f"attribute table, Show Features Visible on Map, frame of 14 September: {model.rowCount()} rows; "
                 f"title '{dialog.windowTitle()}'")
    dialog.window().resize(900, 400)
    c2.settle(10)
    dialog.grab().save(str(s.OUT / "04-visible.png"))
    c2.close_tables()


def export_dialog():
    d = dock()
    btn = None
    if d:
        for b in d.findChildren(QToolButton):
            if "xport" in (b.toolTip() + b.objectName()):
                btn = b
    notes.append(f"export button: {btn.objectName() if btn else None} '{btn.toolTip() if btn else ''}'")

    def look(dialog):
        dialog.resize(900, 700)
        c2.settle(10)
        labels = [w.text() for w in dialog.findChildren(QLabel) if w.isVisible() and w.text() and len(w.text()) < 80]
        notes.append(f"04-export: title '{dialog.windowTitle()}'; labels {labels}")
    if btn:
        from qgis.PyQt.QtWidgets import QApplication, QDialog
        before = set(id(w) for w in QApplication.topLevelWidgets())
        btn.click()
        c2.settle(20)
        new = [w for w in QApplication.topLevelWidgets() if w.isVisible() and isinstance(w, QDialog) and id(w) not in before] or \
              [w for w in QApplication.topLevelWidgets() if w.isVisible() and isinstance(w, QDialog)]
        if new:
            dialog = new[0]
            look(dialog)
            dialog.grab().save(str(s.OUT / "04-export.png"))
            dialog.close()
        else:
            notes.append("04-export: no dialog found")


def heatmap():
    nav = iface.mapCanvas().temporalController()
    nav.setNavigationMode(Qgis.TemporalNavigationMode.Disabled)
    # a provider filter on the GeoPackage cannot use to_date(@season_start) (check_ch04.py): Extract by expression
    s.season = processing.run("native:extractbyexpression", {"INPUT": s.snpp, "EXPRESSION": SEASON, "OUTPUT": "memory:snpp_season"})["OUTPUT"]
    s.season.setName("snpp_season")
    P.addMapLayer(s.season)
    P.layerTreeRoot().findLayer(s.snpp.id()).setItemVisibilityChecked(False)
    r = QgsHeatmapRenderer()
    r.setRadius(5000)
    r.setRadiusUnit(Qgis.RenderUnit.MapUnits)
    # the first colour of the ramp made transparent, so that where there is no detection the map shows through
    from qgis.PyQt.QtGui import QColor
    ramp = QgsGradientColorRamp(QColor(255, 245, 240, 0), QColor(103, 0, 13, 255))
    from qgis.core import QgsGradientStop
    ramp.setStops([QgsGradientStop(0.15, QColor(252, 187, 161, 200)), QgsGradientStop(0.5, QColor(239, 59, 44, 255))])
    r.setColorRamp(ramp)
    s.season.setRenderer(r)
    s.season.triggerRepaint()
    iface.layerTreeView().refreshLayerSymbology(s.season.id())
    iface.mapCanvas().setExtent(kab())
    iface.mapCanvas().refresh()
    c2.settle(40, 0.2)
    notes.append(f"heatmap: season points {s.season.featureCount()}, radius {r.radius()} {r.radiusUnit()}, max value {r.maximumValue()}")
    s.snap("04-heatmap")


def kde():
    params = {"INPUT": s.season, "RADIUS": 5000, "PIXEL_SIZE": 500, "KERNEL": 0, "OUTPUT_VALUE": 1, "OUTPUT": "TEMPORARY_OUTPUT"}
    dialog = processing.createAlgorithmDialog("native:heatmapkerneldensityestimation", params)
    dialog.setMinimumSize(1000, 800)
    dialog.show()
    c2.settle(10)
    dialog.resize(1000, 800)
    c2.settle(10)
    labels = [w.text() for w in dialog.findChildren(QLabel) if w.isVisible() and w.text() and len(w.text()) < 100]
    combos = [c.currentText() for c in dialog.findChildren(QComboBox) if c.isVisible()]
    notes.append(f"04-kde: labels {labels}; combos {combos}")
    dialog.grab().save(str(s.OUT / "04-kde.png"))
    dialog.close()
    out = processing.run("native:heatmapkerneldensityestimation", dict(params, OUTPUT="TEMPORARY_OUTPUT"))["OUTPUT"]
    s.kde = QgsRasterLayer(out, "heatmap_snpp_season")
    P.addMapLayer(s.kde)
    stats = s.kde.dataProvider().bandStatistics(1)
    shader = QgsSingleBandPseudoColorRenderer(s.kde.dataProvider(), 1)
    shader.setClassificationMin(0.000001)           # 1 detection per km2; lower cells left transparent
    shader.setClassificationMax(stats.maximumValue)
    ramp = QgsStyle.defaultStyle().colorRamp("YlOrRd")
    shader.createShader(ramp)
    shader.shader().rasterShaderFunction().setClip(True)
    s.kde.setRenderer(shader)
    s.kde.setOpacity(1)
    root = P.layerTreeRoot()
    root.findLayer(s.season.id()).setItemVisibilityChecked(False)
    iface.mapCanvas().setExtent(kab())
    iface.layerTreeView().refreshLayerSymbology(s.kde.id())
    iface.mapCanvas().refresh()
    c2.settle(40, 0.2)
    notes.append(f"kde raster: {s.kde.width()} x {s.kde.height()}, max {stats.maximumValue}, sum {stats.sum}, "
                 f"sum x 250000 m2 {stats.sum * 250000}")
    s.snap("04-kde-map")
    root.findLayer(s.kde.id()).setItemVisibilityChecked(False)


def hexagons():
    params = {"TYPE": 4, "EXTENT": c2.s.kab.extent(), "HSPACING": 5000, "VSPACING": 5000, "CRS": "EPSG:9489",
              "OUTPUT": "TEMPORARY_OUTPUT"}
    dialog = processing.createAlgorithmDialog("native:creategrid", params)
    dialog.setMinimumSize(1000, 700)
    dialog.show()
    c2.settle(10)
    dialog.resize(1000, 700)
    c2.settle(10)
    labels = [w.text() for w in dialog.findChildren(QLabel) if w.isVisible() and w.text() and len(w.text()) < 100]
    notes.append(f"04-grid: labels {labels}")
    dialog.grab().save(str(s.OUT / "04-grid.png"))
    dialog.close()
    grid = processing.run("native:creategrid", dict(params, OUTPUT="memory:"))["OUTPUT"]
    hexes = processing.run("native:extractbylocation", {"INPUT": grid, "PREDICATE": [0], "INTERSECT": c2.s.kab, "OUTPUT": "memory:"})["OUTPUT"]
    j = processing.run("native:joinattributesbylocation", {"INPUT": s.season, "PREDICATE": [5], "JOIN": hexes, "JOIN_FIELDS": ["id"],
                                                            "METHOD": 1, "PREFIX": "hex_", "DISCARD_NONMATCHING": False,
                                                            "OUTPUT": "memory:"})["OUTPUT"]
    st = processing.run("qgis:statisticsbycategories", {"INPUT": j, "VALUES_FIELD_NAME": None,
                                                         "CATEGORIES_FIELD_NAME": ["hex_id", "date_wib"], "OUTPUT": "memory:"})["OUTPUT"]
    hd = processing.run("native:joinattributestable", {"INPUT": hexes, "FIELD": "id", "INPUT_2": st, "FIELD_2": "hex_id",
                                                        "FIELDS_TO_COPY": ["date_wib", "count"], "METHOD": 0,
                                                        "DISCARD_NONMATCHING": True, "PREFIX": "", "OUTPUT": "memory:"})["OUTPUT"]
    notes.append(f"hexagon steps: points {s.season.featureCount()}, joined {j.featureCount()}, "
                 f"with hex {sum(1 for f in j.getFeatures() if f['hex_id'] is not None)}, categories {st.featureCount()}, hex-days {hd.featureCount()}")
    c2.write(hd, "hex_day")
    s.hd = c2.load("hex_day")
    notes.append(f"hexagons {grid.featureCount()}, in the province {hexes.featureCount()}, hex_day {s.hd.featureCount()}")
    from qgis.core import QgsGraduatedSymbolRenderer, QgsClassificationJenks
    gr = QgsGraduatedSymbolRenderer("count")
    gr.setClassificationMethod(QgsClassificationJenks())
    gr.updateClasses(s.hd, 5)
    gr.updateColorRamp(QgsStyle.defaultStyle().colorRamp("YlOrRd"))
    s.hd.setRenderer(gr)
    tp = s.hd.temporalProperties()
    tp.setIsActive(True)
    tp.setMode(Qgis.VectorTemporalMode.FeatureDateTimeInstantFromField)
    tp.setStartField("date_wib")
    tp.setFixedDuration(1)
    tp.setDurationUnits(Qgis.TemporalUnit.Days)
    nav = iface.mapCanvas().temporalController()
    nav.setNavigationMode(Qgis.TemporalNavigationMode.Animated)
    set_range(nav)
    nav.setCurrentFrameNumber(75)
    iface.mapCanvas().setExtent(kab())
    iface.layerTreeView().refreshLayerSymbology(s.hd.id())
    iface.mapCanvas().refresh()
    c2.settle(40, 0.2)
    notes.append(f"hex classes: {[(r.lowerValue(), r.upperValue()) for r in gr.ranges()]}")
    s.snap("04-hex")


def labels():
    from qgis.core import QgsApplication, QgsExpressionContextUtils
    from qgis.PyQt.QtWidgets import QMenu
    for m in iface.mainWindow().menuBar().findChildren(QMenu):
        if m.title().replace("&", "") == "Decorations":
            notes.append(f"View > Decorations: {[a.text().replace('&', '') for a in m.actions()]}")
    scope = QgsExpressionContextUtils.mapSettingsScope(iface.mapCanvas().mapSettings())
    notes.append(f"map settings variables with time: {[v for v in scope.variableNames() if 'time' in v]}")
    for alg in ("native:heatmapkerneldensityestimation", "native:rasterlayerstatistics", "native:extractbyexpression",
                "qgis:statisticsbycategories", "native:joinattributestable", "native:creategrid", "native:extractbylocation"):
        a = QgsApplication.processingRegistry().algorithmById(alg)
        notes.append(f"{alg}: '{a.displayName()}' in '{a.group()}'; " +
                     "; ".join(f"{p.name()}='{p.description()}'" + (f" {p.options()}" if hasattr(p, "options") and callable(getattr(p, "options")) else "")
                               for p in a.parameterDefinitions()))
    rmenu = [m for m in iface.mainWindow().menuBar().findChildren(QMenu) if m.title().replace("&", "") == "Raster Analysis"]
    notes.append(f"Raster > Raster Analysis: {[a.text().replace('&', '') for m in rmenu for a in m.actions()]}")


def write_notes():
    c2.close_tables()
    P.write(str(c2.HOME / "kalteng.qgz"))
    (s.OUT / "ch04-checks.txt").write_text("\n".join(notes).replace("\u2014", "-") + "\n", encoding="utf-8")


s.run("ch04", [s.light, c2.watchdog, state, write_notes, temporal_props, controller, visible_table, write_notes,
               export_dialog, labels, write_notes, heatmap, kde, write_notes, hexagons, write_notes])
