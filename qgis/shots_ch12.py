"""Screenshots of Chapter 12: the inner model fire_events and the outer model fire_season in the Model Designer, the
settings of the Conditional branch and of the Feature filter, the dialog of fire_season with Iterate over this layer,
and what the Duration input of fire_events passes on.
Run with: SHOT_TIMEOUT=500 python qgis/shoot.py ch12

Needs the kabupaten and the two VIIRS layers in FIRE_WORK/kalteng.gpkg. It also writes figures/raw/ch12-checks.txt
and the two .model3 files in FIRE_WORK/ch12/models.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, os.environ["SHOT_LIB"])
import processing  # noqa: E402
from qgis.core import (QgsApplication, QgsProcessingModelAlgorithm, QgsProject, QgsRasterLayer,  # noqa: E402
                       QgsVectorLayer)
from qgis.gui import QgsGui  # noqa: E402
from qgis.PyQt.QtCore import Qt  # noqa: E402
from qgis.PyQt.QtWidgets import (QAbstractSpinBox, QApplication, QComboBox, QGraphicsView, QLabel,  # noqa: E402
                                 QLineEdit, QTableView, QTableWidget, QToolButton)

import shotlib as s  # noqa: E402
import model_ch12 as mc  # noqa: E402

P = QgsProject.instance()
notes = []
ROOT = Path(os.environ["SHOT_LIB"]).parent
WORK = Path(os.environ["FIRE_WORK"])
GPKG = WORK / "kalteng.gpkg"
MODELS = WORK / "ch12" / "models"


def save_notes():
    (s.OUT / "ch12-checks.txt").write_text("\n".join(notes).replace("\u2014", "-") + "\n", encoding="utf-8")


def settle(n=20):
    import time
    for _ in range(n):
        QApplication.processEvents()
        time.sleep(0.1)


def seen(d):
    labels = [w.text() for w in d.findChildren(QLabel) if w.isVisible() and w.text() and len(w.text()) < 100]
    combos = [c.currentText() for c in d.findChildren(QComboBox) if c.isVisible()]
    lines = [w.text() for w in d.findChildren(QLineEdit) if w.isVisible() and w.text()]
    return f"labels {labels}; combos {combos}; lines {lines}"


def start():
    s.light()
    MODELS.mkdir(parents=True, exist_ok=True)
    prov = QgsApplication.processingRegistry().providerById("model")
    # the inner model as Chapter 12 builds it, without the step that Chapter 17 adds
    for build, name in ((lambda: mc.build_inner(safe_hull=False), "fire_events"), (mc.build_outer, "fire_season")):
        assert build().toFile(str(MODELS / f"{name}.model3"))
        m = QgsProcessingModelAlgorithm()
        assert m.fromFile(str(MODELS / f"{name}.model3"))
        prov.addAlgorithm(m)
    notes.append(f"registered {[a.id() for a in prov.algorithms()]}")
    s.snpp = QgsVectorLayer(f"{GPKG.as_posix()}|layername=hotspots_snpp", "hotspots_snpp", "ogr")
    s.noaa = QgsVectorLayer(f"{GPKG.as_posix()}|layername=hotspots_noaa20", "hotspots_noaa20", "ogr")
    s.kab = QgsVectorLayer(f"{GPKG.as_posix()}|layername=kabupaten", "kabupaten", "ogr")
    s.peat = QgsRasterLayer(str(ROOT / "sample-data" / "kalteng_peat_cifor.tif"), "kalteng_peat_cifor")
    P.addMapLayers([s.peat, s.snpp, s.noaa, s.kab])
    save_notes()


def designer(name, file_name):
    def step():
        from qgis.gui import QgsMessageBar, QgsModelDesignerDialog
        m = QgsProcessingModelAlgorithm()
        assert m.fromFile(str(MODELS / f"{file_name}.model3"))
        d = QgsModelDesignerDialog(s.window())
        d.setModel(m)
        d.resize(1400, 1000)
        d.show()
        settle(20)
        for bar in d.findChildren(QgsMessageBar):
            notes.append(f"{name}: message bar with {len(bar.items())} message(s) cleared")
            bar.clearWidgets()
        settle(5)
        view = d.findChild(QGraphicsView)
        scene = view.scene()
        view.fitInView(scene.itemsBoundingRect().adjusted(-30, -30, 30, 30), Qt.AspectRatioMode.KeepAspectRatio)
        settle(20)
        d.grab().save(str(s.OUT / f"{name}.png"))
        notes.append(f"{name}: '{d.windowTitle()}', {len(scene.items())} scene items; steps {sorted(m.childAlgorithms())}")
        save_notes()
        if file_name == "fire_season":
            s.designer_scene = scene
            s.designer = d
        else:
            d.hide()
            d.deleteLater()
    step.__name__ = "designer_" + file_name
    return step


def config_widget(name, alg_id, child_id):
    """The settings of a Modeler tools step, as the step's dialog in the Model Designer shows them."""
    def step():
        m = QgsApplication.processingRegistry().algorithmById("model:fire_season")
        alg = QgsApplication.processingRegistry().createAlgorithmById(alg_id)
        w = QgsGui.processingGuiRegistry().algorithmConfigurationWidget(alg)
        if w is None:
            notes.append(f"{name}: no configuration widget")
            save_notes()
            return
        w.setConfiguration(m.childAlgorithm(child_id).configuration())
        w.resize(760, 260)
        w.show()
        settle(15)
        tables = [[[t.model().index(r, c).data() for c in range(t.model().columnCount())] for r in range(t.model().rowCount())]
                  + [[t.model().headerData(c, Qt.Orientation.Horizontal) for c in range(t.model().columnCount())]]
                  for t in w.findChildren(QTableView)]
        buttons = [b.toolTip() or b.text() for b in w.findChildren(QToolButton)]
        notes.append(f"{name}: {type(w).__name__}; {seen(w)}; tables {tables}; buttons {buttons}")
        w.grab().save(str(s.OUT / f"{name}.png"))
        w.hide()
        save_notes()
    step.__name__ = "config_" + child_id
    return step


def close_designer():
    s.designer.hide()
    s.designer.deleteLater()


def run_dialog():
    m = QgsApplication.processingRegistry().algorithmById("model:fire_season")
    d = processing.createAlgorithmDialog(m, {"snpp_detections": s.snpp.id(), "noaa20_detections": s.noaa.id(),
                                             "area": s.kab.id(), "peat": s.peat.id()})
    d.setMinimumSize(1000, 900)
    d.resize(1000, 900)
    d.show()
    settle(20)
    for b in d.findChildren(QToolButton):           # only the one beside Area
        if b.isCheckable() and "Iterate" in b.toolTip():
            near = [c.currentText() for c in b.parent().findChildren(QComboBox)]
            b.setChecked(any(t.startswith("kabupaten") for t in near))
    settle(10)
    tips = [(b.toolTip(), b.isChecked()) for b in d.findChildren(QToolButton) if b.isVisible() and b.isCheckable()]
    notes.append(f"12-run: '{d.windowTitle()}' {seen(d)}; checkable tool buttons {tips}")
    d.grab().save(str(s.OUT / "12-run.png"))
    d.close()
    save_notes()


def duration():
    """What the dialog of fire_events shows for the Time window input, and what it passes on."""
    m = QgsApplication.processingRegistry().algorithmById("model:fire_events")
    p = m.parameterDefinition("time_window")
    notes.append(f"time_window: {type(p).__name__}, default {p.defaultValue()}, default unit {p.defaultUnit()}")
    for given in (None, 48):
        params = {"detections": s.snpp.id()}
        if given is not None:
            params["time_window"] = given
        d = processing.createAlgorithmDialog(m, params)
        d.resize(900, 700)
        d.show()
        settle(15)
        spins = [(w.text(), w.objectName()) for w in d.findChildren(QAbstractSpinBox) if w.isVisible()]
        combos = [c.currentText() for c in d.findChildren(QComboBox) if c.isVisible()]
        try:
            passed = d.createProcessingParameters().get("time_window")
        except Exception as e:
            passed = f"error {e}"
        notes.append(f"fire_events dialog given time_window {given}: spin boxes {spins}; combos {combos}; passes {passed}")
        if given is None:
            d.grab().save(str(s.OUT / "12-inner-run.png"))
        d.close()
    save_notes()


if os.environ.get("SHOT_NAME", "ch12") == "ch12":
    s.run("ch12", [start, designer("12-model-inner", "fire_events"), designer("12-model-outer", "fire_season"), close_designer,
                   config_widget("12-branch", "native:condition", "branch"),
                   config_widget("12-filter", "native:filter", "filter"), run_dialog, duration])
