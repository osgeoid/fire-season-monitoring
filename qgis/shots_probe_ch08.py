"""Probe, not a figure: the STAC page of the Data Source Manager in QGIS 4.4: its New connection dialog, what Connect
lists for Earth Search, and the Filters dialog. Writes figures/raw/probe_ch08-checks.txt and pictures.
Run with: python qgis/shoot.py probe_ch08
"""
import os
import sys

sys.path.insert(0, os.environ["SHOT_LIB"])
from qgis.PyQt.QtCore import QTimer  # noqa: E402
from qgis.PyQt.QtWidgets import (QAbstractButton, QAbstractItemView, QApplication, QCheckBox, QComboBox,  # noqa: E402
                                 QDateTimeEdit, QDialog, QGroupBox, QLabel, QLineEdit, QSpinBox, QWidget)
from qgis.utils import iface  # noqa: E402

import shotlib as s  # noqa: E402

notes = []
OUTTXT = s.OUT / "probe_ch08-checks.txt"
URL = "https://earth-search.aws.element84.com/v1"


def texts(w, label):
    out = []
    for c in w.findChildren(QWidget):
        if not c.isVisibleTo(w):
            continue
        cls = c.metaObject().className()
        if isinstance(c, QLabel) and c.text().strip():
            out.append(f"label: {c.text().strip()[:100]}")
        elif isinstance(c, QAbstractButton) and c.text().strip():
            out.append(f"button: {c.text().strip()}{' [checked]' if c.isCheckable() and c.isChecked() else ''}")
        elif isinstance(c, QGroupBox):
            out.append(f"group: {c.title()}{' [checkable, checked=' + str(c.isChecked()) + ']' if c.isCheckable() else ''}")
        elif isinstance(c, QComboBox):
            out.append(f"combo {c.objectName()}: {[c.itemText(i) for i in range(min(c.count(), 15))]}")
        elif isinstance(c, QDateTimeEdit):
            out.append(f"datetime {c.objectName()}: {c.dateTime().toString('yyyy-MM-dd HH:mm')} fmt {c.displayFormat()}")
        elif isinstance(c, QSpinBox):
            out.append(f"spin {c.objectName()}: {c.value()}")
        elif isinstance(c, QLineEdit) and c.objectName() != "qt_spinbox_lineedit":
            out.append(f"edit {c.objectName()}: '{c.text()[:60]}' placeholder '{c.placeholderText()}'")
        elif "Stac" in cls or "Collection" in cls:
            out.append(f"class {cls} {c.objectName()}")
    notes.append(f"--- {label}\n" + "\n".join(out))
    OUTTXT.write_text("\n".join(notes) + "\n", encoding="utf-8")


def start():
    s.light()
    from qgis.core import QgsStacConnection
    d = QgsStacConnection.Data()
    d.url = URL
    QgsStacConnection.addConnection("Earth Search", d)
    QgsStacConnection.setSelectedConnection("Earth Search")
    notes.append(f"connections: {QgsStacConnection.connectionList()}")


def dsm():
    iface.openDataSourceManagerPage("stac")


def find_page():
    w = [t for t in QApplication.topLevelWidgets() if t.isVisible() and isinstance(t, QDialog)][0]
    w.resize(1150, 780)
    pages = [c for c in w.findChildren(QWidget) if "Stac" in c.metaObject().className()]
    notes.append("stac classes: " + ", ".join(sorted({c.metaObject().className() for c in pages})))
    s.dsm = w
    s.page = [c for c in pages if c.metaObject().className() == "QgsStacSourceSelect"][0]
    texts(s.page, "stac page, before connect")


def new_dialog():
    b = [b for b in s.page.findChildren(QAbstractButton) if b.text().replace("&", "") == "New"][0]

    def prep(d):
        d.resize(640, 420)
        notes.append(f"new dialog title: {d.windowTitle()}")
        texts(d, "new stac connection dialog")
    s.snap_dialog("probe_ch08-new", b.click, prep)


def connect():
    combo = s.page.findChildren(QComboBox)[0]
    notes.append(f"connection combo: {[combo.itemText(i) for i in range(combo.count())]}")
    b = [b for b in s.page.findChildren(QAbstractButton) if b.text().replace("&", "") == "Connect"][0]
    b.click()


def wait():
    pass


def after_connect():
    QApplication.processEvents()
    s.dsm.grab().save(str(s.OUT / "probe_ch08-connected.png"))
    for v in s.page.findChildren(QAbstractItemView):
        m = v.model()
        if m is not None:
            rows = m.rowCount()
            notes.append(f"view {v.metaObject().className()} {v.objectName()}: {rows} rows; first: "
                         f"{[m.data(m.index(i, 0)) for i in range(min(rows, 5))]}")
    texts(s.page, "stac page, after connect")


def filters():
    b = [b for b in s.page.findChildren(QAbstractButton) if b.text().replace("&", "").startswith("Filters")][0]

    def taken(tries=0):
        d = QApplication.activeModalWidget()
        if d is None:
            if tries < 20:
                QTimer.singleShot(500, lambda: taken(tries + 1))
            return
        try:
            from qgis.core import QgsCoordinateReferenceSystem, QgsRectangle
            from qgis.gui import QgsExtentWidget
            from qgis.PyQt.QtCore import QDate, QDateTime, QTime, Qt
            d.resize(700, 720)
            groups = {g.title(): g for g in d.findChildren(QGroupBox)}
            groups["Spatial Extent"].setChecked(True)
            ce = d.findChild(QLineEdit, "mCondensedLineEdit")
            ce.setText("113.9947,114.1170,-3.2229,-3.0145 [EPSG:4326]")
            ce.textEdited.emit(ce.text())
            ce.editingFinished.emit()
            QApplication.processEvents()
            notes.append(f"condensed extent after typing: {ce.text()}")
            groups["Temporal Extent"].setChecked(True)
            d.findChild(QDateTimeEdit, "mFromDateTimeEdit").setDateTime(QDateTime(QDate(2019, 7, 1), QTime(0, 0, 0), Qt.TimeSpec.UTC))
            d.findChild(QDateTimeEdit, "mToDateTimeEdit").setDateTime(QDateTime(QDate(2019, 11, 30), QTime(23, 59, 59), Qt.TimeSpec.UTC))
            groups["Only search within specific collections"].setChecked(True)
            lv = [v for v in d.findChildren(QAbstractItemView) if v.isVisibleTo(d)][0]
            m = lv.model()
            names = [m.data(m.index(i, 0)) for i in range(m.rowCount())]
            notes.append(f"collections in the filter: {names}")
            for i in range(m.rowCount()):
                if m.data(m.index(i, 0)) == "Sentinel-2 Level-2A":
                    m.setData(m.index(i, 0), Qt.CheckState.Checked, Qt.ItemDataRole.CheckStateRole)
            QApplication.processEvents()
            texts(d, "filters dialog, filled")
            d.grab().save(str(s.OUT / "probe_ch08-filters.png"))
        except Exception:
            import traceback
            notes.append(traceback.format_exc())
        OUTTXT.write_text("\n".join(notes) + "\n", encoding="utf-8")
        d.accept()
    QTimer.singleShot(s.WAIT, taken)
    b.click()


def after_search():
    QApplication.processEvents()
    s.dsm.grab().save(str(s.OUT / "probe_ch08-searched.png"))
    texts(s.page, "stac page, after filters")
    v = [v for v in s.page.findChildren(QAbstractItemView) if v.objectName() == "mItemsView"][0]
    m = v.model()
    notes.append(f"items rows {m.rowCount()}; tooltip of row 0: {str(m.data(m.index(0, 0), 3))[:600]}")
    OUTTXT.write_text("\n".join(notes) + "\n", encoding="utf-8")
    s.view = v


def context():
    from qgis.PyQt.QtWidgets import QMenu
    v = s.view
    v.setCurrentIndex(v.model().index(0, 0))
    rect = v.visualRect(v.model().index(0, 0))

    def grab_menu(tries=0):
        menu = QApplication.activePopupWidget()
        if menu is None:
            if tries < 10:
                QTimer.singleShot(300, lambda: grab_menu(tries + 1))
            else:
                notes.append(f"no popup; context policy {v.contextMenuPolicy()}")
            return
        notes.append("context menu: " + str([a.text() for a in menu.actions()]))
        menu.grab().save(str(s.OUT / "probe_ch08-menu.png"))
        menu.close()
        OUTTXT.write_text("\n".join(notes) + "\n", encoding="utf-8")
    QTimer.singleShot(500, grab_menu)
    v.customContextMenuRequested.emit(rect.center())


def done():
    s.dsm.close()
    OUTTXT.write_text("\n".join(notes) + "\n", encoding="utf-8")


s.run("probe_ch08", [start, dsm, find_page, connect, wait, wait, filters, wait, wait, wait, after_search, context, wait, done])
