"""Screenshots of Chapter 13: the Python console after the count of detections per day, the Processing Script Editor
with fire_season_script.py, the script in the Processing Toolbox, and its dialog with the advanced parameters open.
Run with: SHOT_TIMEOUT=500 python qgis/shoot.py ch13

Needs viirs_test (the reader's viirs_season), hotspots_snpp, hotspots_noaa20 and kabupaten in FIRE_WORK/kalteng.gpkg.
It also writes figures/raw/ch13-checks.txt.
"""
import os
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, os.environ["SHOT_LIB"])
import processing  # noqa: E402
from qgis.core import QgsApplication, QgsProject, QgsRasterLayer, QgsVectorLayer  # noqa: E402
from qgis.PyQt.QtWidgets import QApplication, QDockWidget, QLabel, QTreeView, QWidget  # noqa: E402
from qgis.utils import iface  # noqa: E402

import shotlib as s  # noqa: E402

P = QgsProject.instance()
notes = []
LIB = Path(os.environ["SHOT_LIB"])
ROOT = LIB.parent
GPKG = Path(os.environ["FIRE_WORK"]) / "kalteng.gpkg"
SCRIPT = LIB / "fire_season_script.py"


def save_notes():
    (s.OUT / "ch13-checks.txt").write_text("\n".join(notes).replace("\u2014", "-") + "\n", encoding="utf-8")


def settle(n=20):
    for _ in range(n):
        QApplication.processEvents()
        time.sleep(0.1)


def start():
    s.light()
    g = GPKG.as_posix()
    s.season = QgsVectorLayer(f"{g}|layername=viirs_test", "viirs_season", "ogr")
    s.snpp = QgsVectorLayer(f"{g}|layername=hotspots_snpp", "hotspots_snpp", "ogr")
    s.noaa = QgsVectorLayer(f"{g}|layername=hotspots_noaa20", "hotspots_noaa20", "ogr")
    s.kab = QgsVectorLayer(f"{g}|layername=kabupaten", "kabupaten", "ogr")
    s.peat = QgsRasterLayer(str(ROOT / "sample-data" / "kalteng_peat_cifor.tif"), "kalteng_peat_cifor")
    P.addMapLayers([s.peat, s.season, s.snpp, s.noaa, s.kab])
    for lyr in (s.season, s.snpp, s.noaa):
        P.layerTreeRoot().findLayer(lyr.id()).setItemVisibilityChecked(False)
    iface.setActiveLayer(s.kab)
    iface.mapCanvas().setExtent(s.kab.extent())
    # the script in the scripts folder of the (temporary) profile, as Save Script does
    folder = Path(QgsApplication.qgisSettingsDirPath()) / "processing" / "scripts"
    folder.mkdir(parents=True, exist_ok=True)
    shutil.copy(SCRIPT, folder / SCRIPT.name)
    QgsApplication.processingRegistry().providerById("script").refreshAlgorithms()
    notes.append(f"scripts folder {folder.name}; script algorithms "
                 f"{[a.id() for a in QgsApplication.processingRegistry().providerById('script').algorithms()]}")
    save_notes()


def console():
    iface.actionShowPythonDialog().trigger()
    settle(10)
    from console import console as c
    w = c._console.console
    lines = ['layer = QgsProject.instance().mapLayersByName("viirs_season")[0]',
             "layer.featureCount()",
             "from collections import Counter",
             'per_day = Counter(f["date_wib"].toString("yyyy-MM-dd") for f in layer.getFeatures())',
             "per_day.most_common(5)"]
    iface.messageBar().clearWidgets()
    P.layerTreeRoot().findLayer(s.peat.id()).setItemVisibilityChecked(False)
    t = time.perf_counter()
    for line in lines:
        w.shell.insert(line)
        w.shell.entered()
        settle(3)
    notes.append(f"console: {len(lines)} lines in {time.perf_counter() - t:.1f} s; output ends "
                 f"{w.shell_output.text().strip().splitlines()[-2:]}")
    settle(10)
    s.snap("13-console")
    save_notes()


def editor():
    from processing.script.ScriptEditorDialog import ScriptEditorDialog
    d = ScriptEditorDialog(filePath=str(SCRIPT), parent=s.window())
    d.resize(1100, 860)
    d.show()
    settle(15)
    d.editor.setFirstVisibleLine(0)
    for i in range(d.editor.lines()):
        if "def initAlgorithm" in d.editor.text(i):
            d.editor.setFirstVisibleLine(max(0, i - 2))
            break
    settle(10)
    d.grab().save(str(s.OUT / "13-editor.png"))
    notes.append(f"13-editor: '{d.windowTitle()}', {d.editor.lines()} lines")
    d.setModified(False) if hasattr(d, "setModified") else None
    d.hide()
    d.deleteLater()
    save_notes()


def toolbox():
    docks = {d.windowTitle(): d for d in s.window().findChildren(QDockWidget)}
    notes.append(f"docks {sorted(docks)}")
    dock = next(d for t, d in docks.items() if "Toolbox" in t)
    dock.show()
    settle(5)
    search = [w for w in dock.findChildren(QWidget) if w.metaObject().className() == "QgsFilterLineEdit"]
    if search:
        search[0].setText("fire season")
    settle(10)
    for tv in dock.findChildren(QTreeView):
        tv.expandAll()
    settle(5)
    s.snap("13-toolbox")
    notes.append(f"13-toolbox: search {[w.text() for w in search]}")
    save_notes()


def dialog():
    alg = QgsApplication.processingRegistry().algorithmById("script:fireseason")
    d = processing.createAlgorithmDialog(alg, {"detections": [s.snpp.id(), s.noaa.id()], "area": s.kab.id(),
                                               "peat": s.peat.id()})
    d.setMinimumSize(1000, 1060)
    d.resize(1000, 1060)
    d.show()
    settle(15)
    for w in d.findChildren(QWidget):
        title = w.title() if hasattr(w, "title") else (w.text() if hasattr(w, "text") else "")
        if "Advanced Parameters" in str(title):
            notes.append(f"advanced widget: {type(w).__name__} / {w.metaObject().className()}")
            from qgis.gui import QgsCollapsibleGroupBox
            from qgis.PyQt import sip
            sip.cast(w, QgsCollapsibleGroupBox).setCollapsed(False)
    settle(10)
    params = d.createProcessingParameters()
    notes.append(f"13-dialog: '{d.windowTitle()}'; labels "
                 f"{[l.text() for l in d.findChildren(QLabel) if l.isVisible() and l.text() and len(l.text()) < 80]}; "
                 f"passes { {k: str(v)[:80] for k, v in params.items()} }")
    d.grab().save(str(s.OUT / "13-dialog.png"))
    d.close()
    save_notes()


if os.environ.get("SHOT_NAME", "ch13") == "ch13":
    s.run("ch13", [start, console, editor, toolbox, dialog])
