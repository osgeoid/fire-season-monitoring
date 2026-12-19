"""Screenshot of Chapter 18: the dialog of Zonal statistics with the province and the burned mask of Chapter 9,
Count and Sum ticked. It also writes figures/raw/ch18-checks.txt.
Run with: SHOT_TIMEOUT=500 python qgis/shoot.py ch18
Needs FIRE_WORK/ch09/burned_sieved.tif from qgis/check_ch09.py.
"""
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, os.environ["SHOT_LIB"])
import processing  # noqa: E402
from qgis.core import QgsApplication, QgsProject, QgsRasterLayer, QgsVectorLayer  # noqa: E402
from qgis.PyQt.QtWidgets import QApplication, QLabel  # noqa: E402

import shotlib as s  # noqa: E402

HERE = Path(os.environ["SHOT_LIB"])
P = QgsProject.instance()
notes = []
CH09 = Path(os.environ["FIRE_WORK"]) / "ch09"
DATA = HERE.parent / "sample-data"


def save_notes():
    (s.OUT / "ch18-checks.txt").write_text("\n".join(notes) + "\n", encoding="utf-8")


def settle(n=20):
    for _ in range(n):
        QApplication.processEvents()
        time.sleep(0.1)


def start():
    s.light()
    P.clear()
    settle(5)


def zonal():
    kab = QgsVectorLayer(str(DATA / "kalteng_boundaries.gpkg") + "|layername=kabupaten", "kabupaten", "ogr")
    province = processing.run("native:dissolve", {"INPUT": kab, "OUTPUT": "memory:"})["OUTPUT"]
    province.setName("Dissolved")
    burned = QgsRasterLayer(str(CH09 / "burned_sieved.tif"), "burned_sieved")
    P.addMapLayers([province, burned])
    settle(10)
    alg = QgsApplication.processingRegistry().algorithmById("native:zonalstatisticsfb")
    notes.append(f"STATISTICS options: {[p.options() for p in alg.parameterDefinitions() if p.name() == 'STATISTICS']}")
    d = processing.createAlgorithmDialog(alg, {"INPUT": province.id(), "INPUT_RASTER": burned.id(), "RASTER_BAND": 1,
                                               "COLUMN_PREFIX": "_", "STATISTICS": [0, 1]})
    d.resize(900, 640)
    d.show()
    settle(15)
    notes.append(f"18-zonal: '{d.windowTitle()}'; province {province.featureCount()} feature, crs "
                 f"{province.crs().authid()}; raster crs {burned.crs().authid()}; labels "
                 f"{[l.text() for l in d.findChildren(QLabel) if l.isVisible() and l.text() and len(l.text()) < 60]}")
    d.grab().save(str(s.OUT / "18-zonal.png"))
    d.close()
    save_notes()


if os.environ.get("SHOT_NAME", "ch18") == "ch18":
    s.run("ch18", [start, zonal])
