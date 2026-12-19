"""Screenshots of Chapter 16: the dialog of Generate XYZ tiles (Directory), the layers of Write Vector Tiles with their
zoom ranges, and the vector tiles in QGIS. It also writes figures/raw/ch16-checks.txt: the four expressions of section
1, the MBTiles file opened as a raster layer, and the layers and styles of the vector tile layer.
Run with: SHOT_TIMEOUT=500 python qgis/shoot.py ch16
Needs FIRE_WORK/ch16 from qgis/check_ch16.py.
"""
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, os.environ["SHOT_LIB"])
import processing  # noqa: E402
from qgis.core import (Qgis, QgsApplication, QgsExpression, QgsExpressionContext, QgsProject,  # noqa: E402
                       QgsRasterLayer, QgsRectangle, QgsCoordinateReferenceSystem, QgsCoordinateTransform,
                       QgsFillSymbol, QgsMarkerSymbol, QgsVectorTileBasicRenderer, QgsVectorTileBasicRendererStyle,
                       QgsVectorLayer, QgsVectorTileLayer)
from qgis.PyQt.QtWidgets import QAbstractButton, QApplication, QLabel, QSplitter, QWidget  # noqa: E402
from qgis.utils import iface  # noqa: E402

import shotlib as s  # noqa: E402

P = QgsProject.instance()
notes = []
CH16 = Path(os.environ["FIRE_WORK"]) / "ch16"
EXTENT = "110.7326,115.8494,-3.5427,0.7910 [EPSG:4326]"


def save_notes():
    (s.OUT / "ch16-checks.txt").write_text("\n".join(notes) + "\n", encoding="utf-8")


def settle(n=20):
    for _ in range(n):
        QApplication.processEvents()
        time.sleep(0.1)


def start():
    s.light()
    P.read(str(CH16 / "season_web.qgz"))
    settle(10)
    s.kab = P.mapLayersByName("kabupaten")[0]
    iface.mapCanvas().setExtent(iface.mapCanvas().mapSettings().layerExtentToOutputExtent(s.kab, s.kab.extent()))
    for e in ("floor((110.7326 + 180) / 360 * 2^11)", "floor((115.8494 + 180) / 360 * 2^11)",
              "floor((1 - ln(tan(radians(0.7910)) + 1 / cos(radians(0.7910))) / pi()) / 2 * 2^11)",
              "floor((1 - ln(tan(radians(-3.5427)) + 1 / cos(radians(-3.5427))) / pi()) / 2 * 2^11)"):
        notes.append(f"expression {e} -> {QgsExpression(e).evaluate(QgsExpressionContext())}")
    r = QgsRasterLayer(str(CH16 / "season.mbtiles"), "season")
    notes.append(f"season.mbtiles as a raster layer: valid {r.isValid()}, provider {r.providerType()}, "
                 f"{r.width()} x {r.height()}, bands {r.bandCount()}, crs {r.crs().authid()}")
    save_notes()


def dialog():
    alg = QgsApplication.processingRegistry().algorithmById("native:tilesxyzdirectory")
    d = processing.createAlgorithmDialog(alg, {
        "EXTENT": EXTENT, "ZOOM_MIN": 5, "ZOOM_MAX": 11, "OUTPUT_DIRECTORY": "C:/kalteng/web/xyz",
        "OUTPUT_HTML": "C:/kalteng/web/season.html"})
    d.resize(900, 900)
    d.show()
    settle(15)
    notes.append(f"16-dialog: '{d.windowTitle()}'; labels "
                 f"{[l.text() for l in d.findChildren(QLabel) if l.isVisible() and l.text() and len(l.text()) < 60]}")
    d.grab().save(str(s.OUT / "16-dialog.png"))
    d.close()
    save_notes()


def writer():
    alg = QgsApplication.processingRegistry().algorithmById("native:writevectortiles_mbtiles")
    on, off = P.mapLayersByName("events on peat")[0], P.mapLayersByName("events off peat")[0]
    layers = [{"layer": s.kab.id(), "layerName": "kabupaten", "minZoom": 4, "maxZoom": 12, "filterExpression": ""},
              {"layer": on.id(), "layerName": "events_on_peat", "minZoom": 6, "maxZoom": 12, "filterExpression": ""},
              {"layer": off.id(), "layerName": "events_off_peat", "minZoom": 6, "maxZoom": 12, "filterExpression": ""}]
    det = QgsVectorLayer(str(CH16.parent / "ch13" / "detections_with_peat_province.gpkg"), "detections with peat", "ogr")
    if det.isValid():
        P.addMapLayer(det, False)
        layers.append({"layer": det.id(), "layerName": "detections", "minZoom": 10, "maxZoom": 12,
                       "filterExpression": ""})
    notes.append(f"16-writer: detections layer valid {det.isValid()}, {det.featureCount():,} features")
    d = processing.createAlgorithmDialog(alg, {"LAYERS": layers, "MIN_ZOOM": 4, "MAX_ZOOM": 12, "EXTENT": EXTENT})
    d.resize(900, 760)
    d.show()
    settle(15)
    buttons = [b for b in d.findChildren(QAbstractButton) if b.text() in ("…", "...")]
    notes.append(f"16-writer: buttons '…' {len(buttons)}; labels "
                 f"{[l.text() for l in d.findChildren(QLabel) if l.isVisible() and l.text() and len(l.text()) < 60]}")
    layers_buttons = [b for b in buttons if "VectorTile" in b.parent().metaObject().className()]
    notes.append(f"16-writer: parents of the '…' buttons {[b.parent().metaObject().className() for b in buttons]}")
    if layers_buttons:
        # the button opens a panel inside the dialog, not a window of its own
        layers_buttons[0].click()
        settle(10)
        for sp in d.findChildren(QSplitter):
            if sp.count() == 2:
                total = sum(sp.sizes())
                sp.setSizes([total - 150, 150])  # a narrow help panel, so the names of the layers fit
        settle(10)
        notes.append("16-writer after the click: visible labels "
                     f"{[l.text() for l in d.findChildren(QLabel) if l.isVisible() and l.text() and len(l.text()) < 80]}; "
                     f"buttons {[b.text() for b in d.findChildren(QAbstractButton) if b.isVisible() and b.text()]}")
        d.grab().save(str(s.OUT / "16-writer.png"))
    d.close()
    save_notes()


def tile_style(label, layer_name, geometry, symbol):
    st = QgsVectorTileBasicRendererStyle(label, layer_name, geometry)
    st.setSymbol(symbol)
    return st


def vector():
    iface.messageBar().clearWidgets()
    for lyr in list(P.mapLayers().values()):
        P.layerTreeRoot().findLayer(lyr.id()).setItemVisibilityChecked(lyr.name() in ("kalteng_peat_cifor", "peat"))
    v = QgsVectorTileLayer(f"type=mbtiles&url={(CH16 / 'season_vector.mbtiles').as_posix()}", "season_vector")
    P.addMapLayer(v)
    settle(20)
    styles = v.renderer().styles() if hasattr(v.renderer(), "styles") else []
    notes.append(f"vector tile layer: valid {v.isValid()}, zooms {v.sourceMinZoom()} to {v.sourceMaxZoom()}; default "
                 f"style rules (name, layer name, zooms): "
                 f"{[(st.styleName(), st.layerName(), st.minZoomLevel(), st.maxZoomLevel()) for st in styles]}")
    r = QgsVectorTileBasicRenderer()
    poly, point = Qgis.GeometryType.Polygon, Qgis.GeometryType.Point
    r.setStyles([
        tile_style("kabupaten", "kabupaten", poly, QgsFillSymbol.createSimple(
            {"color": "0,0,0,0", "outline_color": "#555555", "outline_width": "0.4"})),
        tile_style("events on peat", "events_on_peat", poly, QgsFillSymbol.createSimple(
            {"color": "#a6761d", "outline_color": "#6b4c12", "outline_width": "0.2"})),
        tile_style("events off peat", "events_off_peat", poly, QgsFillSymbol.createSimple(
            {"color": "#e6550d", "outline_color": "#a63603", "outline_width": "0.2"})),
        tile_style("detections", "detections", point, QgsMarkerSymbol.createSimple(
            {"color": "63,0,125,170", "size": "0.6", "outline_style": "no"}))])
    v.setRenderer(r)
    v.triggerRepaint()
    # around the largest event of the season, 2139 in Pulang Pisau (Chapter 6)
    tr = QgsCoordinateTransform(QgsCoordinateReferenceSystem("EPSG:4326"), P.crs(), P)
    iface.mapCanvas().setExtent(tr.transformBoundingBox(QgsRectangle(113.55, -2.75, 114.35, -2.15)))
    settle(60)
    notes.append(f"16-vector: canvas scale 1:{iface.mapCanvas().scale():,.0f}; styles "
                 f"{[(st.styleName(), st.layerName()) for st in v.renderer().styles()]}")
    s.snap("16-vector")

    def look(w):
        w.resize(1000, 640)
        settle(10)
        notes.append(f"16-style window '{w.windowTitle()}': labels "
                     f"{[l.text() for l in w.findChildren(QLabel) if l.isVisible() and l.text() and len(l.text()) < 60]}")
    s.snap_dialog("16-style", lambda: iface.showLayerProperties(v, "mOptsPage_Symbology"), look)
    settle(10)
    save_notes()


if os.environ.get("SHOT_NAME", "ch16") == "ch16":
    s.run("ch16", [start, dialog, writer, vector])
