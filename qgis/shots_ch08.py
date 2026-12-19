"""Screenshots of Chapter 8: the STAC connection to Earth Search, the search filters, the results, an item's details,
a remote COG on the map and the scene classification band.
Run with: python qgis/shoot.py ch08

Needs the internet (Earth Search, no account). Starts from an empty project with the kabupaten and the fire events
of Chapter 6 loaded from kalteng.gpkg (the GeoPackage the earlier scenarios left in the profile).
It also writes figures/raw/ch08-checks.txt.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, os.environ["SHOT_LIB"])
from qgis.core import (QgsCoordinateReferenceSystem, QgsFillSymbol, QgsPalettedRasterRenderer, QgsProject,  # noqa: E402
                       QgsRasterLayer, QgsRectangle, QgsVectorLayer)
from qgis.PyQt.QtCore import QDate, QDateTime, QTime, Qt, QTimer  # noqa: E402
from qgis.PyQt.QtGui import QColor  # noqa: E402
from qgis.PyQt.QtWidgets import (QAbstractButton, QAbstractItemView, QApplication, QComboBox, QDateTimeEdit,  # noqa: E402
                                 QDialog, QGroupBox, QLabel, QLineEdit, QWidget)
from qgis.utils import iface  # noqa: E402

import shotlib as s  # noqa: E402

P = QgsProject.instance()
notes = []
URL = "https://earth-search.aws.element84.com/v1"
EXTENT = "113.9947,114.1170,-3.2229,-3.0145 [EPSG:4326]"     # the box of event 2139 (Chapter 6)
COG = "https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/49/M/HS/2019/10/S2A_49MHS_20191023_1_L2A"
GPKG = Path(os.environ["FIRE_WORK"]) / "kalteng.gpkg"     # made by qgis/check_ch01.py to check_ch05.py
SCL = {0: ("no data", "0,0,0"), 1: ("saturated or defective", "255,0,0"), 2: ("cast shadows", "64,64,64"),
       3: ("cloud shadows", "120,80,40"), 4: ("vegetation", "40,160,40"), 5: ("not vegetated", "230,200,100"),
       6: ("water", "40,80,220"), 7: ("unclassified", "160,160,160"), 8: ("cloud medium probability", "200,200,200"),
       9: ("cloud high probability", "250,250,250"), 10: ("thin cirrus", "120,220,250"), 11: ("snow", "255,120,255")}


def c2_settle(n=20):
    import time
    for _ in range(n):
        QApplication.processEvents()
        time.sleep(0.1)


def save_notes():
    (s.OUT / "ch08-checks.txt").write_text("\n".join(notes).replace("\u2014", "-") + "\n", encoding="utf-8")


def visible_texts(w):
    out = []
    for c in w.findChildren(QWidget):
        if not c.isVisibleTo(w):
            continue
        if isinstance(c, QLabel) and c.text().strip():
            out.append(f"label '{c.text().strip()[:80]}'")
        elif isinstance(c, QAbstractButton) and c.text().strip():
            out.append(f"button '{c.text().strip()}'")
        elif isinstance(c, QGroupBox):
            out.append(f"group '{c.title()}'")
        elif isinstance(c, QLineEdit) and c.objectName() != "qt_spinbox_lineedit" and c.text():
            out.append(f"edit '{c.text()[:80]}'")
    return out


def log_message(message, tag, level):
    if tag and "Python" in tag:
        notes.append(f"message log [{tag}]: {message[:1500]}")


def start():
    s.light()
    from qgis.core import QgsApplication
    QgsApplication.messageLog().messageReceived.connect(log_message)
    from qgis.core import QgsStacConnection
    if "Earth Search" in QgsStacConnection.connectionList():
        QgsStacConnection.deleteConnection("Earth Search")
    P.setCrs(QgsCoordinateReferenceSystem("EPSG:9489"))
    s.kab = QgsVectorLayer(f"{GPKG.as_posix()}|layername=kabupaten", "kabupaten", "ogr")
    s.kab.renderer().setSymbol(QgsFillSymbol.createSimple({"style": "no", "outline_color": "60,60,60,255",
                                                           "outline_width": "0.3"}))
    import processing
    ev = QgsVectorLayer(f"{GPKG.as_posix()}|layername=viirs_events", "viirs_events", "ogr")
    only = processing.run("native:extractbyexpression", {"INPUT": ev, "EXPRESSION": '"CLUSTER_ID" IS NOT NULL',
                                                         "OUTPUT": "memory:"})["OUTPUT"]
    agg = processing.run("native:aggregate", {"INPUT": only, "GROUP_BY": '"CLUSTER_ID"', "AGGREGATES": [
        {"aggregate": "first_value", "input": '"CLUSTER_ID"', "name": "event", "type": 2, "length": 0, "precision": 0}],
        "OUTPUT": "memory:"})["OUTPUT"]
    s.fe = processing.run("native:convexhull", {"INPUT": agg, "OUTPUT": "memory:fire_events"})["OUTPUT"]
    s.fe.setName("fire_events")
    s.fe.renderer().setSymbol(QgsFillSymbol.createSimple({"style": "no", "outline_color": "255,110,0,255",
                                                          "outline_width": "0.5"}))
    P.addMapLayers([s.kab, s.fe])
    notes.append(f"kabupaten valid {s.kab.isValid()}, fire_events valid {s.fe.isValid()} ({s.fe.featureCount()})")
    for menu in s.window().menuBar().actions():
        if menu.text().replace("&", "") in ("Layer", "Raster", "Plugins"):
            items = []
            for a in menu.menu().actions():
                if a.menu():
                    items.append(f"{a.text()} > [" + ", ".join(b.text() for b in a.menu().actions() if b.text()) + "]")
                elif a.text():
                    items.append(a.text())
            notes.append(f"menu {menu.text()}: " + " | ".join(items))
    save_notes()


def dsm():
    iface.openDataSourceManagerPage("stac")


def find_page():
    w = [t for t in QApplication.topLevelWidgets() if t.isVisible() and isinstance(t, QDialog)][0]
    w.resize(1150, 760)
    s.dsm = w
    s.page = [c for c in w.findChildren(QWidget) if c.metaObject().className() == "QgsStacSourceSelect"][0]


def button(parent, text):
    return [b for b in parent.findChildren(QAbstractButton) if b.text().replace("&", "").startswith(text)][0]


def connection_dialog():
    def taken(tries=0):
        d = QApplication.activeModalWidget()
        if d is None:
            if tries < 20:
                QTimer.singleShot(500, lambda: taken(tries + 1))
            return
        d.resize(640, 400)
        d.findChild(QLineEdit, "mEditName").setText("Earth Search")
        d.findChild(QLineEdit, "mEditUrl").setText(URL)
        QApplication.processEvents()
        notes.append(f"connection dialog '{d.windowTitle()}': " + "; ".join(visible_texts(d)))
        d.grab().save(str(s.OUT / "08-stac-connection.png"))
        d.accept()
        save_notes()
    QTimer.singleShot(s.WAIT, taken)
    button(s.page, "New").click()


def connect():
    combo = s.page.findChildren(QComboBox)[0]
    notes.append(f"connections after OK: {[combo.itemText(i) for i in range(combo.count())]}")
    button(s.page, "Connect").click()


def idle():
    pass


def filters():
    def taken(tries=0):
        d = QApplication.activeModalWidget()
        if d is None:
            if tries < 20:
                QTimer.singleShot(500, lambda: taken(tries + 1))
            return
        try:
            d.resize(640, 700)
            groups = {g.title(): g for g in d.findChildren(QGroupBox)}
            groups["Spatial Extent"].setChecked(True)
            ce = d.findChild(QLineEdit, "mCondensedLineEdit")
            ce.setText(EXTENT)
            ce.textEdited.emit(ce.text())
            ce.editingFinished.emit()
            groups["Temporal Extent"].setChecked(True)
            d.findChild(QDateTimeEdit, "mFromDateTimeEdit").setDateTime(QDateTime(QDate(2019, 7, 1), QTime(0, 0, 0), Qt.TimeSpec.UTC))
            d.findChild(QDateTimeEdit, "mToDateTimeEdit").setDateTime(QDateTime(QDate(2019, 11, 30), QTime(23, 59, 59), Qt.TimeSpec.UTC))
            groups["Only search within specific collections"].setChecked(True)
            button(d, "Deselect all").click()
            lv = [v for v in d.findChildren(QAbstractItemView) if v.isVisibleTo(d)][0]
            m = lv.model()
            for i in range(m.rowCount()):
                if m.data(m.index(i, 0)) == "Sentinel-2 Level-2A":
                    m.setData(m.index(i, 0), Qt.CheckState.Checked, Qt.ItemDataRole.CheckStateRole)
                    lv.scrollTo(m.index(i, 0))
            QApplication.processEvents()
            ticked = [m.data(m.index(i, 0)) for i in range(m.rowCount())
                      if m.data(m.index(i, 0), Qt.ItemDataRole.CheckStateRole) in (Qt.CheckState.Checked, 2)]
            notes.append(f"filters '{d.windowTitle()}': extent '{ce.text()}'; ticked {ticked}; " + "; ".join(visible_texts(d)))
            d.grab().save(str(s.OUT / "08-stac-filters.png"))
        except Exception:
            import traceback
            notes.append(traceback.format_exc())
        save_notes()
        d.accept()
    QTimer.singleShot(s.WAIT, taken)
    button(s.page, "Filters").click()


def results():
    QApplication.processEvents()
    labels = [c.text() for c in s.page.findChildren(QLabel) if c.isVisible() and c.text()]
    s.view = [v for v in s.page.findChildren(QAbstractItemView) if v.objectName() == "mItemsView"][0]
    m = s.view.model()
    notes.append(f"results: labels {labels}; rows {m.rowCount()}; first ids "
                 f"{[str(m.data(m.index(i, 0))) for i in range(min(m.rowCount(), 10))]}")
    s.dsm.grab().save(str(s.OUT / "08-stac-results.png"))
    save_notes()


def details():
    v = s.view
    m = v.model()
    pick = 0
    for i in range(m.rowCount()):
        if "20191023" in str(m.data(m.index(i, 0))) and "_1_" in str(m.data(m.index(i, 0))):
            pick = i
    v.setCurrentIndex(m.index(pick, 0))
    notes.append(f"details of row {pick}: {m.data(m.index(pick, 0))}")
    from qgis.PyQt import sip
    before = set(sip.unwrapinstance(t) for t in QApplication.topLevelWidgets() if t.isVisible())

    def grab_menu(tries=0):
        menu = QApplication.activePopupWidget()
        if menu is None:
            if tries < 10:
                QTimer.singleShot(300, lambda: grab_menu(tries + 1))
            return
        acts = {a.text(): a for a in menu.actions()}
        notes.append(f"item menu: {list(acts)}")
        menu.grab().save(str(s.OUT / "08-item-menu.png"))
        act = [a for t, a in acts.items() if t.startswith("Details")]
        if act:
            QTimer.singleShot(5000, lambda: grab_details(before))     # set first: the dialog may be modal and block
            act[0].trigger()
        try:
            menu.close()
        except RuntimeError:                 # QGIS has already deleted the menu
            pass
    QTimer.singleShot(500, grab_menu)
    v.customContextMenuRequested.emit(v.visualRect(m.index(pick, 0)).center())


def grab_details(before):
    from qgis.PyQt import sip
    new = [t for t in QApplication.topLevelWidgets() if t.isVisible() and sip.unwrapinstance(t) not in before]
    notes.append("new windows: " + ", ".join(f"{t.metaObject().className()} '{t.windowTitle()}'" for t in new))
    d = QApplication.activeModalWidget() or (new[0] if new else None)
    if d is None:
        dl = [t for t in QApplication.topLevelWidgets() if t.isVisible() and isinstance(t, QDialog)]
        notes.append("visible dialogs: " + ", ".join(f"{t.metaObject().className()} '{t.windowTitle()}'" for t in dl))
    if d is None:
        notes.append("no details window")
        save_notes()
        return
    d.resize(820, 760)
    QApplication.processEvents()
    notes.append(f"details window '{d.windowTitle()}' class {d.metaObject().className()}")
    try:
        from qgis.PyQt.QtWebKitWidgets import QWebView  # noqa: F401
    except Exception:
        pass
    d.grab().save(str(s.OUT / "08-stac-details.png"))
    save_notes()
    texts = visible_texts(d)
    notes.append("details texts: " + "; ".join(texts[:60]))
    try:
        from qgis.PyQt.QtWidgets import QTextBrowser
        for tb in d.findChildren(QTextBrowser):
            notes.append("details text: " + tb.toPlainText()[:3000].replace("\n", " | "))
    except Exception:
        pass
    for w in d.findChildren(QWidget):
        cls = w.metaObject().className()
        if "Web" in cls:
            notes.append(f"details has a web view {cls}")
    save_notes()
    QTimer.singleShot(1500, d.close)


def close_dsm():
    s.dsm.close()


def cog():
    s.vis = QgsRasterLayer(f"/vsicurl/{COG}/TCI.tif", "S2A_49MHS_20191023 TCI (true colour)")
    s.scl = QgsRasterLayer(f"/vsicurl/{COG}/SCL.tif", "S2A_49MHS_20191023 SCL")
    notes.append(f"TCI valid {s.vis.isValid()} {s.vis.width()} x {s.vis.height()} bands {s.vis.bandCount()} {s.vis.crs().authid()}; "
                 f"SCL valid {s.scl.isValid()}")
    classes = [QgsPalettedRasterRenderer.Class(k, QColor(*[int(x) for x in c.split(",")]), f"{k} {n}") for k, (n, c) in SCL.items() if k]
    s.scl.setRenderer(QgsPalettedRasterRenderer(s.scl.dataProvider(), 1, classes))
    P.addMapLayers([s.scl, s.vis])
    root = P.layerTreeRoot()
    for lay in (s.fe, s.kab):
        node = root.findLayer(lay.id())
        clone = node.clone()
        root.insertChildNode(0, clone)
        node.parent().removeChildNode(node)
    root.findLayer(s.scl.id()).setItemVisibilityChecked(False)
    iface.mapCanvas().setExtent(QgsRectangle(826000, 9638000, 853000, 9671000))   # event 2139, EPSG:9489
    iface.mapCanvas().refresh()


def cog_map():
    iface.messageBar().clearWidgets()
    s.snap("08-cog-map")
    notes.append(f"cog map extent {iface.mapCanvas().extent().toString(0)}")


def scl_on():
    root = P.layerTreeRoot()
    root.findLayer(s.vis.id()).setItemVisibilityChecked(False)
    root.findLayer(s.scl.id()).setItemVisibilityChecked(True)
    iface.layerTreeView().refreshLayerSymbology(s.scl.id())
    iface.mapCanvas().refresh()


def scl_map():
    iface.messageBar().clearWidgets()
    node = P.layerTreeRoot().findLayer(s.scl.id())
    node.setExpanded(True)
    P.layerTreeRoot().findLayer(s.vis.id()).setExpanded(False)
    c2_settle()
    s.snap("08-scl-map")
    save_notes()


if os.environ.get("SHOT_NAME", "ch08") == "ch08":
    s.run("ch08", [start, dsm, find_page, connection_dialog, idle, connect, idle, idle, filters, idle, idle, idle, idle,
                   results, details, idle, idle, idle, idle, close_dsm, cog, idle, idle, idle, idle, idle, cog_map,
                   scl_on, idle, idle, idle, idle, scl_map])
