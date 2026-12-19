"""Probe for Chapter 4: in what time zone does the Temporal Controller show and take its animation range, and what does
a frame then show for a Date field (date_wib) and for a UTC instant (t_utc)?
Run with: python qgis/shoot.py probe_ch04_range     (needs FIRE_WORK with the GeoPackage of qgis/check_ch03.py)
Writes figures/raw/probe_ch04_range-checks.txt; no picture is used in the chapter.
"""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, os.environ["SHOT_LIB"])
from qgis.core import Qgis, QgsInterval, QgsProject, QgsVectorLayer  # noqa: E402
from qgis.gui import QgsAttributeTableFilterModel, QgsDateTimeEdit  # noqa: E402
from qgis.PyQt.QtCore import QDate, QDateTime, QTime  # noqa: E402
from qgis.PyQt.QtWidgets import QDateTimeEdit, QDockWidget, QToolButton, QWidget  # noqa: E402
from qgis.utils import iface  # noqa: E402

import shotlib as s  # noqa: E402

notes = []
P = QgsProject.instance()
WORK = Path(os.environ.get("FIRE_WORK", Path(tempfile.gettempdir()) / "fire-season-monitoring"))


def settle(n=20):
    from qgis.PyQt.QtWidgets import QApplication
    import time
    for _ in range(n):
        QApplication.processEvents()
        time.sleep(0.1)


def setup():
    s.lay = QgsVectorLayer(f"{(WORK / 'kalteng.gpkg').as_posix()}|layername=hotspots_snpp", "hotspots_snpp", "ogr")
    s.lay.setSubsetString('"kabupaten" IS NOT NULL')
    P.addMapLayer(s.lay)
    notes.append(f"computer offset {QDateTime.currentDateTime().offsetFromUtc()} s; layer {s.lay.featureCount()}")
    for a in iface.mainWindow().findChildren(type(iface.actionPan())):
        if a.objectName() == "mActionTemporalController" and not a.isChecked():
            a.trigger()
    settle()
    s.dock = next(d for d in iface.mainWindow().findChildren(QDockWidget) if "emporal" in d.windowTitle())
    s.edits = [e for e in s.dock.findChildren(QDateTimeEdit)]
    notes.append(f"date-time edits in the dock: {[(e.objectName(), e.displayFormat(), e.timeSpec().name) for e in s.edits]}")


def temporal(field, duration):
    tp = s.lay.temporalProperties()
    tp.setIsActive(True)
    tp.setMode(Qgis.VectorTemporalMode.FeatureDateTimeInstantFromField)
    tp.setStartField(field)
    tp.setFixedDuration(duration)
    tp.setDurationUnits(Qgis.TemporalUnit.Days)


def visible():
    dialog = iface.showAttributeTable(s.lay)
    from qgis.gui import QgsDualView
    from qgis.PyQt import sip
    view = sip.cast(next(w for w in dialog.findChildren(QWidget) if w.metaObject().className() == "QgsDualView"), QgsDualView)
    view.setFilterMode(QgsAttributeTableFilterModel.FilterMode.ShowVisible)
    settle(40)
    n = view.tableView().model().rowCount()
    dialog.close()
    return n


def frame(label, number):
    nav = iface.mapCanvas().temporalController()
    nav.setNavigationMode(Qgis.TemporalNavigationMode.Animated)
    nav.setFrameDuration(QgsInterval(1, Qgis.TemporalUnit.Days))
    nav.setCurrentFrameNumber(number)
    iface.mapCanvas().refresh()
    settle(30)
    r = nav.dateTimeRangeForFrameNumber(number)
    ext = nav.temporalExtents()
    notes.append(f"{label}: extents {ext.begin().toString('yyyy-MM-dd hh:mm t')} to {ext.end().toString('yyyy-MM-dd hh:mm t')}; "
                 f"edits show {[e.dateTime().toString('yyyy-MM-dd hh:mm') + ' ' + e.dateTime().timeSpec().name for e in s.edits]}; "
                 f"frame {number}: {r.begin().toString('yyyy-MM-dd hh:mm t')} to {r.end().toString('yyyy-MM-dd hh:mm t')}; "
                 f"visible rows {visible()}")


def typed(y, m, d, hh):
    """As a reader types into the two boxes: the date and time as shown."""
    for e, day in zip(s.edits[:2], ((y, m, d), (y, m + 5, d))):
        shown = QDateTime(QDate(*day), QTime(hh, 0), e.timeSpec())
        e.setDateTime(shown)
        e.editingFinished.emit() if hasattr(e, "editingFinished") else None
    settle()


def run_date_full():
    temporal("date_wib", 1)
    btn = next(b for b in s.dock.findChildren(QToolButton) if "Full Range" in b.toolTip())
    btn.click()
    settle()
    nav = iface.mapCanvas().temporalController()
    # find the frame of 2019-09-14 in this range
    ext = nav.temporalExtents()
    n = ext.begin().daysTo(QDateTime(QDate(2019, 9, 14), QTime(0, 0)))
    frame("date_wib, Set to Full Range", n)


def run_date_typed():
    temporal("date_wib", 1)
    typed(2019, 7, 1, 0)
    frame("date_wib, typed 2019-07-01 00:00 to 2019-12-01 00:00", 75)


def run_utc_typed():
    temporal("t_utc", 0)
    tp = s.lay.temporalProperties()
    tp.setFixedDuration(0)
    typed(2019, 7, 1, 0)
    frame("t_utc instant, typed 2019-07-01 00:00", 75)
    typed(2019, 6, 30, 17)
    frame("t_utc instant, typed 2019-06-30 17:00", 75)


def write():
    (s.OUT / "probe_ch04_range-checks.txt").write_text("\n".join(notes) + "\n", encoding="utf-8")


s.run("probe_ch04_range", [s.light, setup, write, run_date_full, write, run_date_typed, write, run_utc_typed, write])
