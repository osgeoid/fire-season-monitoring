"""Screenshots of Chapter 9: the Build virtual raster dialog, the Raster Calculator with the dNBR expression, dNBR in
the USGS classes over both tiles, the burn scars against the fire events, and the Build overviews dialog.
Run with: python qgis/shoot.py ch09

Needs the internet for the remote band files (headers only) and what qgis/check_ch09.py wrote in FIRE_WORK/ch09
(virtual rasters, dnbr.tif, scars.gpkg); the kabupaten and fire events come from FIRE_WORK/kalteng.gpkg.
It also writes figures/raw/ch09-checks.txt.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, os.environ["SHOT_LIB"])
import processing  # noqa: E402
from qgis.core import (QgsColorRampShader, QgsCoordinateReferenceSystem, QgsFillSymbol, QgsProject,  # noqa: E402
                       QgsRasterLayer, QgsRasterShader, QgsRectangle, QgsSingleBandPseudoColorRenderer, QgsVectorLayer)
from qgis.PyQt.QtGui import QColor  # noqa: E402
from qgis.PyQt.QtWidgets import QApplication, QComboBox, QLabel, QLineEdit, QPlainTextEdit, QTextEdit  # noqa: E402
from qgis.utils import iface  # noqa: E402

import shotlib as s  # noqa: E402
import shots_ch05 as c5  # noqa: E402  (its run is guarded by SHOT_NAME)

P = QgsProject.instance()
notes = []
WORK = Path(os.environ["FIRE_WORK"])
GPKG = WORK / "kalteng.gpkg"
D = WORK / "ch09"
COGS = "https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/49/M/{tile}/2019/7/S2A_49M{tile}_20190725_1_L2A/B8A.tif"
USGS = [(-0.251, (122, 135, 55), "enhanced regrowth, high"), (-0.101, (172, 190, 77), "enhanced regrowth, low"),
        (0.099, (10, 224, 66), "unburned"), (0.269, (255, 248, 59), "low severity"),
        (0.439, (255, 175, 56), "moderate-low severity"), (0.659, (255, 100, 27), "moderate-high severity"),
        (float("inf"), (164, 31, 214), "high severity")]


def save_notes():
    (s.OUT / "ch09-checks.txt").write_text("\n".join(notes).replace("\u2014", "-") + "\n", encoding="utf-8")


def settle(n=20):
    import time
    for _ in range(n):
        QApplication.processEvents()
        time.sleep(0.1)


def start():
    s.light()
    P.setCrs(QgsCoordinateReferenceSystem("EPSG:9489"))
    s.kab = QgsVectorLayer(f"{GPKG.as_posix()}|layername=kabupaten", "kabupaten", "ogr")
    s.kab.renderer().setSymbol(QgsFillSymbol.createSimple({"style": "no", "outline_color": "60,60,60,255", "outline_width": "0.3"}))
    ev = QgsVectorLayer(f"{GPKG.as_posix()}|layername=viirs_events", "viirs_events", "ogr")
    only = processing.run("native:extractbyexpression", {"INPUT": ev, "EXPRESSION": '"CLUSTER_ID" IS NOT NULL',
                                                         "OUTPUT": "memory:"})["OUTPUT"]
    agg = processing.run("native:aggregate", {"INPUT": only, "GROUP_BY": '"CLUSTER_ID"', "AGGREGATES": [
        {"aggregate": "first_value", "input": '"CLUSTER_ID"', "name": "event", "type": 2, "length": 0, "precision": 0}],
        "OUTPUT": "memory:"})["OUTPUT"]
    s.fe = processing.run("native:convexhull", {"INPUT": agg, "OUTPUT": "memory:fire_events"})["OUTPUT"]
    s.fe.setName("fire_events")
    s.fe.renderer().setSymbol(QgsFillSymbol.createSimple({"style": "no", "outline_color": "20,20,20,255", "outline_width": "0.45"}))
    P.addMapLayers([s.kab, s.fe])
    # the remote band 8A of both tiles, 25 July (headers only are read for the dialog)
    s.remote = []
    for tile in ("HS", "HT"):
        lay = QgsRasterLayer("/vsicurl/" + COGS.format(tile=tile), f"S2A_49M{tile}_20190725 B8A")
        notes.append(f"remote {lay.name()}: valid {lay.isValid()} {lay.width()} x {lay.height()}")
        s.remote.append(lay)
    P.addMapLayers(s.remote)
    # the virtual rasters of qgis/check_ch09.py, under the names the chapter uses
    s.vrt = {}
    for band in ("B8A", "B12", "SCL"):
        for when, day in (("pre", "0725"), ("post", "1023")):
            lay = QgsRasterLayer(str(D / f"{band}_{when}.vrt"), f"{band}_{day}")
            s.vrt[f"{band}_{day}"] = lay
    P.addMapLayers(list(s.vrt.values()))
    for lay in s.remote + list(s.vrt.values()):
        P.layerTreeRoot().findLayer(lay.id()).setItemVisibilityChecked(False)
    P.setCrs(QgsCoordinateReferenceSystem("EPSG:9489"))      # adding the first rasters can switch it to theirs
    save_notes()


def vrt_dialog():
    step = c5.dialog_shot("09-vrt-dialog", "gdal:buildvirtualraster",
                          {"INPUT": s.remote, "RESOLUTION": 0, "SEPARATE": False, "SRC_NODATA": "0"}, size=(1000, 760))
    step()


def calc_dialog():
    act = [a for m in s.window().menuBar().actions() if m.text().replace("&", "") == "Raster"
           for a in m.menu().actions() if a.text().startswith("Raster Calculator")][0]
    expr = ('(("B8A_0725@1" - "B12_0725@1") / ("B8A_0725@1" + "B12_0725@1")\n'
            ' - ("B8A_1023@1" - "B12_1023@1") / ("B8A_1023@1" + "B12_1023@1"))\n'
            '/ (("SCL_0725@1" = 4 OR "SCL_0725@1" = 5) AND ("SCL_1023@1" = 4 OR "SCL_1023@1" = 5))')

    def prep(d):
        d.resize(980, 760)
        edits = d.findChildren(QTextEdit) + d.findChildren(QPlainTextEdit)
        for e in edits:
            if e.isVisible():
                e.setPlainText(expr)
        out = [e for e in d.findChildren(QLineEdit) if e.isVisible()]
        if out:
            out[0].setText(str(WORK / "ch09" / "dnbr.tif"))
        settle(10)
        notes.append(f"raster calculator '{d.windowTitle()}': labels " +
                     str([w.text() for w in d.findChildren(QLabel) if w.isVisible() and w.text() and len(w.text()) < 80]) +
                     "; combos " + str([c.currentText() for c in d.findChildren(QComboBox) if c.isVisible()]) +
                     f"; text edits {len(edits)}")
        save_notes()
    s.snap_dialog("09-calc-dialog", act.trigger, prep)


def dnbr_map():
    s.dnbr = QgsRasterLayer(str(D / "dnbr.tif"), "dnbr")
    ramp = QgsColorRampShader()
    ramp.setColorRampType(QgsColorRampShader.Type.Discrete)
    ramp.setColorRampItemList([QgsColorRampShader.ColorRampItem(v, QColor(*c), lab) for v, c, lab in USGS])
    sh = QgsRasterShader()
    sh.setRasterShaderFunction(ramp)
    ren = QgsSingleBandPseudoColorRenderer(s.dnbr.dataProvider(), 1, sh)
    ren.setClassificationMin(-0.5)
    ren.setClassificationMax(1.3)
    s.dnbr.setRenderer(ren)
    P.addMapLayer(s.dnbr)
    P.setCrs(QgsCoordinateReferenceSystem("EPSG:9489"))
    notes.append(f"project CRS {P.crs().authid()}")
    root = P.layerTreeRoot()
    for lay in (s.fe, s.kab):
        node = root.findLayer(lay.id())
        clone = node.clone()
        root.insertChildNode(0, clone)
        node.parent().removeChildNode(node)
    iface.mapCanvas().setExtent(QgsRectangle(790000, 9585000, 920000, 9805000))     # both tiles, EPSG:9489
    iface.mapCanvas().refresh()


def dnbr_snap():
    iface.messageBar().clearWidgets()
    s.snap("09-dnbr-map")
    notes.append(f"dnbr map extent {iface.mapCanvas().extent().toString(0)}")
    save_notes()


def scars_map():
    s.sc = QgsVectorLayer(f"{(D / 'scars.gpkg').as_posix()}", "scars", "ogr")
    s.sc.setSubsetString('"DN" = 1')
    s.sc.renderer().setSymbol(QgsFillSymbol.createSimple({"color": "200,30,20,150", "outline_style": "no"}))
    P.addMapLayer(s.sc)
    root = P.layerTreeRoot()
    root.findLayer(s.dnbr.id()).setItemVisibilityChecked(False)
    for lay in (s.fe, s.kab):
        node = root.findLayer(lay.id())
        clone = node.clone()
        root.insertChildNode(0, clone)
        node.parent().removeChildNode(node)
    notes.append(f"scars layer valid {s.sc.isValid()}, {sum(1 for _ in s.sc.getFeatures())} polygons with DN 1")
    iface.mapCanvas().setExtent(QgsRectangle(826000, 9638000, 853000, 9671000))      # event 2139
    iface.mapCanvas().refresh()


def scars_snap():
    iface.messageBar().clearWidgets()
    s.snap("09-scars-map")
    save_notes()


def overviews_dialog():
    step = c5.dialog_shot("09-overviews-dialog", "gdal:overviews",
                          {"INPUT": s.dnbr, "CLEAN": False, "LEVELS": "2 4 8 16", "RESAMPLING": 0, "FORMAT": 0},
                          size=(900, 640))
    step()


def done():
    c5.notes and notes.extend(n for n in c5.notes if n.startswith("09-"))
    save_notes()


if os.environ.get("SHOT_NAME", "ch09") == "ch09":
    s.run("ch09", [start, vrt_dialog, calc_dialog, dnbr_map, lambda: None, lambda: None, lambda: None, dnbr_snap,
                   scars_map, lambda: None, lambda: None, scars_snap, overviews_dialog, done])
