"""Screenshots of Chapter 7: the Clip raster by mask layer dialog, the peat map of the province, the Sample raster
values dialog, the detections coloured by peat, and the peat area per kabupaten from Zonal histogram.
Run with: python qgis/shoot.py ch07

The project starts where Chapter 6 ends (shots_ch06: viirs_events and fire_events).
It also writes figures/raw/ch07-checks.txt.
"""
import os
import sys

sys.path.insert(0, os.environ["SHOT_LIB"])
import processing  # noqa: E402
from qgis.core import (QgsCategorizedSymbolRenderer, QgsFillSymbol, QgsMarkerSymbol, QgsPalettedRasterRenderer,  # noqa: E402
                       QgsRasterLayer, QgsRectangle, QgsRendererCategory)
from qgis.PyQt.QtGui import QColor  # noqa: E402
from qgis.utils import iface  # noqa: E402

import shotlib as s  # noqa: E402
import shots_ch02 as c2  # noqa: E402
import shots_ch03 as c3  # noqa: E402
import shots_ch05 as c5  # noqa: E402
import shots_ch06 as c6  # noqa: E402  (its run is guarded by SHOT_NAME)

P = c2.P
notes = c2.notes
GPKG = c2.GPKG
PEAT = c2.DATA / "kalteng_peat_cifor.tif"
CLIP = c2.DATA / "peat_kalteng.tif"
WARP = c2.DATA / "peat_kalteng_9489.tif"


def state():
    c6.state()
    c6.extract()
    c6.events()
    for lay in (c6.s.only,):
        P.removeMapLayer(lay.id())


def labels():
    from qgis.core import QgsApplication
    for alg in ("gdal:cliprasterbyextent", "gdal:cliprasterbymasklayer", "gdal:warpreproject", "native:rastersampling", "native:zonalhistogram",
                "native:rasterlayeruniquevaluesreport", "gdal:polygonize", "native:subdivide", "qgis:checkvalidity",
                "native:fixgeometries", "native:joinattributesbylocation"):
        a = QgsApplication.processingRegistry().algorithmById(alg)
        notes.append(f"{alg}: '{a.displayName()}' in '{a.group()}'; " +
                     "; ".join(f"{p.name()}='{p.description()}'" for p in a.parameterDefinitions()))


def extent4326():
    from qgis.core import QgsCoordinateReferenceSystem, QgsCoordinateTransform
    e = QgsCoordinateTransform(c2.s.kab.crs(), QgsCoordinateReferenceSystem("EPSG:4326"), P).transformBoundingBox(c2.s.kab.extent())
    return f"{e.xMinimum()},{e.xMaximum()},{e.yMinimum()},{e.yMaximum()} [EPSG:4326]"


def peat_layers():
    for f in (CLIP, WARP):
        if f.exists():
            f.unlink()
    s.peat_src = QgsRasterLayer(str(PEAT), "kalteng_peat_cifor")
    P.addMapLayer(s.peat_src)                     # a project layer, so that the dialogs can show it
    P.layerTreeRoot().findLayer(s.peat_src.id()).setItemVisibilityChecked(False)
    processing.run("gdal:cliprasterbyextent", {"INPUT": s.peat_src, "PROJWIN": extent4326(), "OUTPUT": str(CLIP)})
    processing.run("gdal:warpreproject", {"INPUT": str(CLIP), "TARGET_CRS": "EPSG:9489", "RESAMPLING": 0, "NODATA": 255,
                                          "TARGET_RESOLUTION": 125, "DATA_TYPE": 0, "OUTPUT": str(WARP)})
    s.peat = QgsRasterLayer(str(CLIP), "peat_kalteng")
    ren = QgsPalettedRasterRenderer(s.peat.dataProvider(), 1, [
        QgsPalettedRasterRenderer.Class(1, QColor(120, 72, 32), "peat")])
    s.peat.setRenderer(ren)
    s.peat.setOpacity(0.85)
    P.addMapLayer(s.peat)
    s.peat9489 = QgsRasterLayer(str(WARP), "peat_kalteng_9489")
    notes.append(f"peat_kalteng: {s.peat.width()} x {s.peat.height()}, {s.peat.crs().authid()}; "
                 f"peat_kalteng_9489: {s.peat9489.width()} x {s.peat9489.height()}, {s.peat9489.crs().authid()}")
    for lay in (c6.s.fe, c5.s.ev, c5.s.season):
        node = P.layerTreeRoot().findLayer(lay.id())
        if node:
            node.setItemVisibilityChecked(False)
    # kabupaten on top, as outlines
    c2.s.kab.renderer().setSymbol(QgsFillSymbol.createSimple({"style": "no", "outline_color": "60,60,60,255",
                                                              "outline_width": "0.3"}))
    root = P.layerTreeRoot()
    node = root.findLayer(c2.s.kab.id())
    clone = node.clone()
    root.insertChildNode(0, clone)
    node.parent().removeChildNode(node)
    c2.s.kab.triggerRepaint()


def clip_dialog():
    clip = c5.dialog_shot("07-clip-dialog", "gdal:cliprasterbyextent",
                          {"INPUT": s.peat_src, "PROJWIN": extent4326(), "OUTPUT": str(CLIP)}, size=(1000, 700))
    clip()


def peat_symbology():
    from qgis.PyQt.QtWidgets import QComboBox

    def prep(d):
        d.resize(1000, 720)
        combos = [c for c in d.findChildren(QComboBox) if c.isVisible()]
        notes.append("peat layer properties, symbology combos: " +
                     "; ".join(f"{c.objectName()}={[c.itemText(i) for i in range(c.count())][:12]} current '{c.currentText()}'"
                               for c in combos))
    s.snap_dialog("07-peat-symbology", lambda: iface.showLayerProperties(s.peat, "mOptsPage_Symbology"), prep)


def peat_map():
    iface.mapCanvas().setExtent(c2.s.kab.extent())
    iface.mapCanvas().refresh()
    c2.settle(40, 0.2)
    s.snap("07-peat-map")


def sample():
    s.smp = processing.run("native:rastersampling", {"INPUT": c5.s.ev, "RASTERCOPY": s.peat_src, "COLUMN_PREFIX": "peat_",
                                                     "OUTPUT": f'ogr:dbname=\'{GPKG.as_posix()}\' table="viirs_peat" (geom)'})
    s.smp = c2.load("viirs_peat")
    fld = s.smp.fields().names()[-1]
    on = sum(1 for f in s.smp.getFeatures() if f[fld] == 1)
    notes.append(f"viirs_peat: {s.smp.featureCount()} features, field {fld}, on peat {on}")
    cats = [QgsRendererCategory(1, QgsMarkerSymbol.createSimple({"name": "circle", "size": "1.4", "color": "200,30,20,230",
                                                                "outline_style": "no"}), "on peat (1)"),
            QgsRendererCategory(0, QgsMarkerSymbol.createSimple({"name": "circle", "size": "1.2", "color": "40,110,200,200",
                                                                "outline_style": "no"}), "not on peat (0)")]
    s.smp.setRenderer(QgsCategorizedSymbolRenderer(fld, cats))
    s.smp.triggerRepaint()
    iface.layerTreeView().refreshLayerSymbology(s.smp.id())


def sample_dialog():
    step = c5.dialog_shot("07-sample-dialog", "native:rastersampling",
                          {"INPUT": c5.s.ev, "RASTERCOPY": s.peat_src, "COLUMN_PREFIX": "peat_"}, size=(900, 560))
    step()


def onpeat_map():
    iface.mapCanvas().setExtent(QgsRectangle(788900, 9623400, 900600, 9778700))   # EPSG:9489, Palangkaraya to the coast
    iface.mapCanvas().refresh()
    c2.settle(50, 0.2)
    notes.append(f"onpeat map extent {iface.mapCanvas().extent().toString(0)} in {iface.mapCanvas().mapSettings().destinationCrs().authid()}")
    s.snap("07-onpeat-map")


def zonal():
    out = processing.run("native:zonalhistogram", {"INPUT_RASTER": s.peat9489, "RASTER_BAND": 1, "INPUT_VECTOR": c2.s.kab,
                                                   "COLUMN_PREFIX": "HISTO_",
                                                   "OUTPUT": f'ogr:dbname=\'{GPKG.as_posix()}\' table="kabupaten_peat" (geom)'})
    s.zh = c2.load("kabupaten_peat")
    c3.add_field(s.zh, "peat_km2", 'round("HISTO_1" * 125 * 125 / 1000000, 0)', "double")
    c3.add_field(s.zh, "peat_share", 'round("HISTO_1" / ("HISTO_0" + "HISTO_1") * 100, 1)', "double")
    from qgis.PyQt.QtCore import Qt
    cfg = s.zh.attributeTableConfig()
    cfg.setSortExpression('"peat_km2"')
    cfg.setSortOrder(Qt.SortOrder.DescendingOrder)
    s.zh.setAttributeTableConfig(cfg)
    rows = sorted(((f["kabupaten"], f["peat_km2"], f["peat_share"]) for f in s.zh.getFeatures()), key=lambda r: -r[1])
    notes.append(f"kabupaten_peat: {rows}; total {sum(r[1] for r in rows)}")
    node = P.layerTreeRoot().findLayer(s.zh.id())
    node.setItemVisibilityChecked(False)


def write_notes():
    c2.close_tables()
    P.write(str(c2.HOME / "kalteng.qgz"))
    (s.OUT / "ch07-checks.txt").write_text("\n".join(notes).replace("\u2014", "-") + "\n", encoding="utf-8")


if os.environ.get("SHOT_NAME", "ch07") == "ch07":
    s.run("ch07", [s.light, c2.watchdog, state, labels, write_notes, peat_layers, clip_dialog, peat_symbology, peat_map, write_notes,
                   sample, sample_dialog, onpeat_map, write_notes, zonal,
                   c3.table("07-zonal", "zh", show=("kabupaten", "HISTO_0", "HISTO_1", "HISTO_NODATA", "peat_km2", "peat_share"),
                            size=(1000, 420)), write_notes])
