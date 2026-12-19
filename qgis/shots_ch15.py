"""Screenshots of Chapter 15: the Layout designer with the bulletin of 14 September 2019 in atlas preview, the Atlas
panel, and the Item Properties of the HTML label, a chart and the events table. The labels each panel shows are
written to figures/raw/ch15-checks.txt, so the chapter names what QGIS names.
Run with: SHOT_TIMEOUT=500 python qgis/shoot.py ch15

Needs FIRE_DAILY with bulletin.qgz and today/ of `daily.py --day 2019-09-14` (qgis/bulletin_ch15.py builds the
project).
"""
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, os.environ["SHOT_LIB"])
from qgis.core import QgsFeatureRequest, QgsProject  # noqa: E402
from qgis.PyQt.QtWidgets import (QAbstractButton, QApplication, QComboBox, QDockWidget, QGroupBox,  # noqa: E402
                                 QLabel, QLineEdit, QTabWidget, QWidget)
from qgis.utils import iface  # noqa: E402

import shotlib as s  # noqa: E402

P = QgsProject.instance()
notes = []
DAILY = Path(os.environ["FIRE_DAILY"])


def save_notes():
    (s.OUT / "ch15-checks.txt").write_text("\n".join(notes).replace("\u2014", "-") + "\n", encoding="utf-8")


def settle(n=20):
    for _ in range(n):
        QApplication.processEvents()
        time.sleep(0.1)


def seen(w):
    out = []
    for c in w.findChildren(QWidget):
        if not c.isVisible():
            continue
        if isinstance(c, QGroupBox) and c.title():
            out.append(f"[group] {c.title()}")
        elif isinstance(c, QAbstractButton) and c.text() and len(c.text()) < 60:
            out.append(f"[{type(c).__name__}{' checked' if c.isCheckable() and c.isChecked() else ''}] {c.text()}")
        elif isinstance(c, QLabel) and c.text() and len(c.text()) < 80:
            out.append(f"[label] {c.text()}")
        elif isinstance(c, QComboBox):
            out.append(f"[combo] {c.currentText()}")
        elif isinstance(c, QLineEdit) and c.text():
            out.append(f"[line] {c.text()[:120]}")
        elif isinstance(c, QTabWidget):
            out.append(f"[tabs] {[c.tabText(i) for i in range(c.count())]}")
    return out


def start():
    s.light()
    assert P.read(str(DAILY / "bulletin.qgz"))
    settle(20)
    layout = P.layoutManager().layoutByName("Daily bulletin")
    s.layout = layout
    s.designer = iface.openLayoutDesigner(layout)
    win = s.designer.window()
    win.showNormal()
    win.resize(1500, 1000)
    per_day = P.mapLayersByName("per_day")[0]
    f = next(per_day.getFeatures(QgsFeatureRequest().setFilterExpression("\"date_wib\" = to_date('2019-09-14')")))
    s.designer.setAtlasPreviewEnabled(True)
    s.designer.setAtlasFeature(f)
    settle(40)
    notes.append(f"designer '{win.windowTitle()}'; menus {[a.text() for a in win.menuBar().actions()]}")
    notes.append(f"docks {[(d.objectName(), d.windowTitle()) for d in win.findChildren(QDockWidget) if d.isVisible()]}")
    save_notes()


def dock(title):
    win = s.designer.window()
    for d in win.findChildren(QDockWidget):
        if d.windowTitle() == title:
            d.show()
            d.raise_()
            return d
    return None


def designer():
    s.designer.view().zoomFull()
    settle(30)
    settle(250)                             # the preview of the map draws in the background: peat and 92,235 points
    s.designer.window().grab().save(str(s.OUT / "15-designer.png"))
    menu = [a for a in s.designer.window().menuBar().actions() if a.text().replace("&", "") == "Add Item"]
    if menu:
        notes.append(f"Add Item menu: {[a.text() for a in menu[0].menu().actions() if a.text()]}")
    atlas_menu = [a for a in s.designer.window().menuBar().actions() if a.text().replace("&", "") == "Atlas"]
    if atlas_menu:
        notes.append(f"Atlas menu: {[a.text() for a in atlas_menu[0].menu().actions() if a.text()]}")
    save_notes()


def atlas():
    d = dock("Atlas")
    settle(10)
    if d is None:
        notes.append("no Atlas dock")
        return save_notes()
    d.setFloating(True)
    d.resize(460, 620)
    settle(10)
    notes.append(f"15-atlas: {seen(d)}")
    d.grab().save(str(s.OUT / "15-atlas.png"))
    d.setFloating(False)
    save_notes()


def item(name, item_id):
    def step():
        it = s.layout.itemById(item_id)
        s.layout.setSelectedItem(it)
        settle(10)
        d = dock("Item Properties")
        settle(10)
        d.setFloating(True)
        d.resize(480, 900)
        settle(15)
        notes.append(f"{name} ({item_id}): {seen(d)}")
        d.grab().save(str(s.OUT / f"{name}.png"))
        d.setFloating(False)
        save_notes()
    step.__name__ = "item_" + item_id
    return step


def series():
    it = s.layout.itemById("chart_days")
    s.layout.setSelectedItem(it)
    settle(10)
    d = dock("Item Properties")
    d.setFloating(True)
    d.resize(480, 900)
    settle(10)
    from qgis.PyQt.QtWidgets import QListWidget, QPushButton
    for lw in d.findChildren(QListWidget):
        if lw.isVisible() and lw.count():
            lw.setCurrentRow(0)
    b = next(b for b in d.findChildren(QPushButton) if b.isVisible() and b.text().startswith("Modify Series"))
    b.click()
    settle(20)
    notes.append(f"15-series (chart_days): {seen(d)}")
    d.grab().save(str(s.OUT / "15-series.png"))
    save_notes()


def chart_properties():
    from qgis.gui import QgsPanelWidgetStack
    d = dock("Item Properties")
    for st in d.findChildren(QgsPanelWidgetStack):     # close the Series panel of the step before
        st.acceptAllPanels()
    settle(10)
    it = s.layout.itemById("chart_days")
    s.layout.setSelectedItem(it)
    settle(10)
    d.setFloating(True)
    d.resize(480, 1000)
    settle(10)
    from qgis.PyQt.QtWidgets import QPushButton
    found = [b for b in d.findChildren(QPushButton) if b.text().startswith("Modify Chart Properties")]
    notes.append(f"chart property buttons {[(b.text(), b.isVisible()) for b in found]}")
    found[-1].click()
    settle(20)
    from qgis.gui import QgsPropertyOverrideButton
    dd = [(w.objectName(), w.toolTip()[:60], w.isActive()) for w in d.findChildren(QgsPropertyOverrideButton)
          if w.isVisible()]
    notes.append(f"15-plot (chart_days): {seen(d)}; data-defined buttons {dd}")
    d.grab().save(str(s.OUT / "15-plot.png"))
    save_notes()


def close():
    s.designer.close()


if os.environ.get("SHOT_NAME", "ch15") == "ch15":
    s.run("ch15", [start, designer, atlas, item("15-label", "numbers"), item("15-chart", "chart_peat"),
                   item("15-table", "events_table"), series, chart_properties, close])
