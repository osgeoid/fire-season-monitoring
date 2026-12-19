"""Screenshots of Chapter 11: the sublayers of the wind netCDF opened as a raster, Sample raster values on the event
points, the Field Calculator with the mean wind over an event's days, Create wedge buffers with the azimuth from a
field, the wedges over the population, and the people per kabupaten.
Run with: SHOT_TIMEOUT=500 python qgis/shoot.py ch11

Needs FIRE_WORK/ch11 from qgis/check_ch11.py (event_wind.gpkg, wedges.gpkg, wedges_dissolved.gpkg) and the
kabupaten in FIRE_WORK/kalteng.gpkg. It also writes figures/raw/ch11-checks.txt.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, os.environ["SHOT_LIB"])
import processing  # noqa: E402
from qgis.core import (QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsFillSymbol, QgsMarkerSymbol,  # noqa: E402
                       QgsProject, QgsProperty, QgsProviderRegistry, QgsRasterLayer, QgsRectangle, QgsVectorLayer)
from qgis.PyQt.QtWidgets import QApplication, QLabel, QLineEdit, QPushButton, QTreeView  # noqa: E402
from qgis.utils import iface  # noqa: E402

import shotlib as s  # noqa: E402
import shots_ch03 as c3  # noqa: E402  (their runs are guarded by SHOT_NAME)
import shots_ch05 as c5  # noqa: E402

P = QgsProject.instance()
notes = []
ROOT = Path(os.environ["SHOT_LIB"]).parent
WORK = Path(os.environ["FIRE_WORK"])
GPKG = WORK / "kalteng.gpkg"
D = WORK / "ch11"
WIND = ROOT / "sample-data" / "kalteng_era5_wind_2019.nc"
POP = ROOT / "sample-data" / "kalteng_population_2019.tif"
SERIES = ("generate_series(day(\"first_day\" - to_date('2019-07-01')) * 4 + 1, "
          "day(\"last_day\" - to_date('2019-07-01')) * 4 + 4)")


def save_notes():
    (s.OUT / "ch11-checks.txt").write_text("\n".join(notes).replace("\u2014", "-") + "\n", encoding="utf-8")


def settle(n=20):
    import time
    for _ in range(n):
        QApplication.processEvents()
        time.sleep(0.1)


def start():
    s.light()
    P.setCrs(QgsCoordinateReferenceSystem("EPSG:9489"))
    s.kab = QgsVectorLayer(f"{GPKG.as_posix()}|layername=kabupaten", "kabupaten", "ogr")
    s.kab.renderer().setSymbol(QgsFillSymbol.createSimple({"style": "no", "outline_color": "40,40,40,255", "outline_width": "0.35"}))
    ew = QgsVectorLayer(str(D / "event_wind.gpkg"), "x", "ogr")
    keep = processing.run("native:retainfields", {"INPUT": ew, "FIELDS": ["event", "n", "first_day", "last_day", "kabupaten"],
                                                  "OUTPUT": "memory:event_points"})["OUTPUT"]
    keep.setName("event_points")
    s.points = keep
    s.points.renderer().setSymbol(QgsMarkerSymbol.createSimple({"name": "circle", "color": "220,40,20,255", "size": "1.8",
                                                                  "outline_color": "0,0,0,255", "outline_width": "0.2"}))
    P.addMapLayers([s.kab, s.points])
    subs = QgsProviderRegistry.instance().querySublayers(str(WIND))
    notes.append("sublayers of the wind file: " + str([(d.name(), d.providerKey(), d.type().name if hasattr(d.type(), 'name') else d.type(),
                                                        d.description()) for d in subs]))
    notes.append(f"event points {s.points.featureCount()}, fields {s.points.fields().names()}")
    save_notes()


def sublayers_dialog():
    """Data Source Manager, Raster page, the wind file, Add: QGIS asks which of the file's layers to add."""
    iface.openDataSourceManagerPage("raster")
    settle(15)
    d = [w for w in QApplication.topLevelWidgets() if w.isVisible() and "Data Source" in w.windowTitle()][0]
    from qgis.PyQt.QtWidgets import QListWidget
    for lw in d.findChildren(QListWidget):
        for i in range(lw.count()):
            if lw.item(i).text() == "Raster":
                lw.setCurrentRow(i)
    settle(10)
    for e in d.findChildren(QLineEdit):
        if e.isVisible() and e.isEnabled():
            e.setText(str(WIND))
            break
    settle(10)
    add = [b for b in d.findChildren(QPushButton) if b.isVisible() and b.text().replace("&", "") == "Add"]
    notes.append(f"raster page: '{d.windowTitle()}', Add buttons {len(add)}")

    def prep(dlg):
        dlg.resize(760, 420)
        settle(10)
        rows = []
        for tv in dlg.findChildren(QTreeView):
            m = tv.model()
            for r in range(m.rowCount()):
                rows.append([m.index(r, c).data() for c in range(m.columnCount())])
            from qgis.PyQt.QtCore import Qt
            heads = [m.headerData(c, Qt.Orientation.Horizontal) for c in range(m.columnCount())]
            notes.append(f"11-sublayers columns {heads}")
        notes.append(f"11-sublayers: '{dlg.windowTitle()}' rows {rows}; labels "
                     f"{[w.text() for w in dlg.findChildren(QLabel) if w.isVisible() and w.text()]}; buttons "
                     f"{[b.text() for b in dlg.findChildren(QPushButton) if b.isVisible()]}")
        save_notes()
    if add:
        s.snap_dialog("11-sublayers", add[0].click, prep)


def close_dsm():
    for w in QApplication.topLevelWidgets():
        if w.isVisible() and "Data Source" in w.windowTitle():
            w.hide()
    s.u = QgsRasterLayer(f'NETCDF:"{WIND.as_posix()}":u10', "u10", "gdal")
    s.v = QgsRasterLayer(f'NETCDF:"{WIND.as_posix()}":v10', "v10", "gdal")
    P.addMapLayers([s.u, s.v])
    for lay in (s.u, s.v):
        P.layerTreeRoot().findLayer(lay.id()).setItemVisibilityChecked(False)
    P.setCrs(QgsCoordinateReferenceSystem("EPSG:9489"))
    notes.append(f"u10 layer: valid {s.u.isValid()}, {s.u.bandCount()} bands, band 1 '{s.u.bandName(1)}'")
    save_notes()


def sample():
    c5.dialog_shot("11-sample-dialog", "native:rastersampling",
                   {"INPUT": s.points, "RASTERCOPY": s.u, "COLUMN_PREFIX": "u_"}, size=(1000, 620))()
    a = processing.run("native:rastersampling", {"INPUT": s.points, "RASTERCOPY": s.u, "COLUMN_PREFIX": "u_", "OUTPUT": "memory:"})["OUTPUT"]
    b = processing.run("native:rastersampling", {"INPUT": a, "RASTERCOPY": s.v, "COLUMN_PREFIX": "v_",
                                                 "OUTPUT": "memory:event_wind"})["OUTPUT"]
    b.setName("event_wind")
    s.ew = b
    P.addMapLayer(s.ew)
    P.layerTreeRoot().findLayer(s.ew.id()).setItemVisibilityChecked(False)
    notes.append(f"event_wind: {s.ew.featureCount()} points, {len(s.ew.fields())} fields")
    save_notes()


def wedge_dialog():
    from qgis.gui import QgsPropertyOverrideButton
    ew = QgsVectorLayer(str(D / "event_wind.gpkg"), "event_wind", "ogr")
    P.addMapLayer(ew)
    P.layerTreeRoot().findLayer(ew.id()).setItemVisibilityChecked(False)
    s.ew_done = ew
    d = processing.createAlgorithmDialog("native:wedgebuffers", {"INPUT": ew, "WIDTH": 45, "OUTER_RADIUS": 50000, "INNER_RADIUS": 0})
    d.setMinimumSize(1000, 640)
    d.show()
    settle(10)
    d.resize(1000, 640)
    from qgis.PyQt import sip
    from qgis.PyQt.QtWidgets import QWidget
    btns = [sip.cast(w, QgsPropertyOverrideButton) for w in d.findChildren(QWidget)
            if w.metaObject().className() == "QgsPropertyOverrideButton" and w.isVisible()]
    notes.append("11-wedge-dialog classes: " + str(sorted({w.metaObject().className() for w in d.findChildren(QWidget)
                                                           if "Button" in w.metaObject().className()})))
    notes.append(f"11-wedge-dialog: {len(btns)} data-defined buttons, first for '{btns[0].propertyKey() if btns else ''}'")
    if btns:
        btns[0].setToProperty(QgsProperty.fromField("toward"))
    settle(10)
    notes.append(f"11-wedge-dialog: labels {[w.text() for w in d.findChildren(QLabel) if w.isVisible() and w.text()]}; "
                 f"buttons {[(b.toolTip()[:120], b.isActive()) for b in btns]}")
    d.grab().save(str(s.OUT / "11-wedge-dialog.png"))
    d.close()
    save_notes()


def wedges_map():
    P.removeMapLayers([l.id() for l in (s.u, s.v, s.ew, s.ew_done)])     # helpers of the dialogs, not for the map
    s.pop = QgsRasterLayer(str(POP), "kalteng_population_2019")
    from qgis.core import QgsColorRampShader, QgsRasterShader, QgsSingleBandPseudoColorRenderer, QgsStyle
    from qgis.PyQt.QtGui import QColor
    ramp = QgsColorRampShader(0, 100)
    ramp.setColorRampType(QgsColorRampShader.Type.Interpolated)
    ramp.setColorRampItemList([QgsColorRampShader.ColorRampItem(0, QColor(255, 255, 255, 0), "0"),
                               QgsColorRampShader.ColorRampItem(5, QColor(225, 225, 225), "5"),
                               QgsColorRampShader.ColorRampItem(50, QColor(120, 120, 120), "50"),
                               QgsColorRampShader.ColorRampItem(500, QColor(20, 20, 20), "500 or more")])
    ramp.setClip(False)
    sh = QgsRasterShader()
    sh.setRasterShaderFunction(ramp)
    ren = QgsSingleBandPseudoColorRenderer(s.pop.dataProvider(), 1, sh)
    s.pop.setRenderer(ren)
    s.w = QgsVectorLayer(str(D / "wedges.gpkg"), "wedges", "ogr")
    s.w.renderer().setSymbol(QgsFillSymbol.createSimple({"color": "255,120,0,45", "outline_color": "200,80,0,255",
                                                         "outline_width": "0.25"}))
    P.addMapLayers([s.pop, s.w])
    root = P.layerTreeRoot()
    for lay in (s.points, s.kab):
        node = root.findLayer(lay.id())
        root.insertChildNode(0, node.clone())
        node.parent().removeChildNode(node)
    P.setCrs(QgsCoordinateReferenceSystem("EPSG:9489"))
    tr = QgsCoordinateTransform(s.kab.crs(), P.crs(), P)
    iface.mapCanvas().setExtent(tr.transformBoundingBox(s.kab.extent()).buffered(20000))
    iface.mapCanvas().refresh()
    notes.append(f"wedges {s.w.featureCount()}, population valid {s.pop.isValid()} {s.pop.width()}x{s.pop.height()}")
    save_notes()


def wedges_snap():
    iface.messageBar().clearWidgets()
    s.snap("11-wedges-map")
    save_notes()


def zoom_palangkaraya():
    # Palangkaraya and the peat to its south, where the largest wedges overlap
    tr = QgsCoordinateTransform(QgsCoordinateReferenceSystem("EPSG:4326"), P.crs(), P)
    iface.mapCanvas().setExtent(tr.transformBoundingBox(QgsRectangle(113.3, -3.2, 114.6, -1.7)))
    iface.mapCanvas().refresh()


def zoom_snap():
    iface.messageBar().clearWidgets()
    s.snap("11-wedges-zoom")


def zonal_dialog():
    dis = QgsVectorLayer(str(D / "wedges_dissolved.gpkg"), "wedges_dissolved", "ogr")
    P.addMapLayer(dis)
    P.layerTreeRoot().findLayer(dis.id()).setItemVisibilityChecked(False)
    c5.dialog_shot("11-zonal-dialog", "native:zonalstatisticsfb",
                   {"INPUT": dis, "INPUT_RASTER": s.pop, "RASTER_BAND": 1, "COLUMN_PREFIX": "pop_", "STATISTICS": [1]},
                   size=(1000, 640))()


def done():
    notes.extend(n for n in c5.notes + c3.notes if n.startswith("11-"))
    save_notes()


if os.environ.get("SHOT_NAME", "ch11") == "ch11":
    s.run("ch11", [start, sublayers_dialog, lambda: None, lambda: None, close_dsm, sample,
                   lambda: c5.dialog_shot("11-calc-mean", "native:fieldcalculator",
                                          {"INPUT": s.ew, "FIELD_NAME": "u_mean", "FIELD_TYPE": 0, "FIELD_LENGTH": 0,
                                           "FIELD_PRECISION": 0,
                                           "FORMULA": f"array_mean(array_foreach({SERIES}, attribute(@feature, 'u_' || @element)))"},
                                          size=(1000, 700))(),
                   wedge_dialog, wedges_map, lambda: None, lambda: None, wedges_snap, zoom_palangkaraya, lambda: None,
                   zoom_snap, zonal_dialog, done])
