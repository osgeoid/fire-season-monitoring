"""Helpers for the screenshot scenarios (shots_chNN.py). They run inside QGIS, started by shoot.py.

A scenario is a list of steps. Each step is a function; QGIS gets a moment to redraw between two steps,
because a picture taken in the same breath as a change shows the window before the change.
"""
import json
import os
import traceback
from pathlib import Path

from qgis.core import Qgis
from qgis.PyQt.QtCore import QPoint, Qt, QTimer
from qgis.PyQt.QtWidgets import QApplication, QDockWidget, QToolBar
from qgis.utils import iface

OUT = Path(os.environ["SHOT_OUT"])
WORK = Path(os.environ["SHOT_WORK"])
SIZE = (1400, 860)                      # the window, in pixels: wide enough for two rows of toolbars
WAIT = 1500                             # milliseconds between two steps


def window():
    return iface.mainWindow()


def light():
    """Light colours, whatever the computer is set to (dark screenshots print badly), and the picture size.

    Changing the colour scheme alone repaints only some widgets; setting the style and its palette again
    repaints them all.
    """
    QApplication.styleHints().setColorScheme(Qt.ColorScheme.Light)
    QApplication.setStyle("Fusion")
    QApplication.setPalette(QApplication.style().standardPalette())
    window().showNormal()
    window().resize(*SIZE)


def box(widget):
    """Left, top, width, height of a widget inside the main window."""
    p = widget.mapTo(window(), QPoint(0, 0))
    return [p.x(), p.y(), widget.width(), widget.height()]


def parts():
    """Where the parts of the window are, for the numbers that figures/ draws on the picture."""
    w = window()
    found = {"menubar": box(w.menuBar()), "statusbar": box(w.statusBar()), "canvas": box(iface.mapCanvas())}
    for bar in w.findChildren(QToolBar):
        if bar.isVisible() and bar.parent() is w:
            found[f"toolbar:{bar.objectName()}"] = box(bar)
    for dock in w.findChildren(QDockWidget):
        if dock.isVisible() and not dock.isFloating():
            found[f"panel:{dock.objectName()}"] = box(dock)
    for child in w.statusBar().findChildren(object):
        name = child.objectName() if hasattr(child, "objectName") else ""
        if name and hasattr(child, "isVisible") and child.isVisible() and hasattr(child, "mapTo"):
            found[f"status:{name}"] = box(child)
    return found


def snap(name, widget=None):
    """Save a picture of the window (or of one widget), and where its parts are."""
    target = widget or window()
    assert target.grab().save(str(OUT / f"{name}.png")), name
    if widget is None:
        (OUT / f"{name}.json").write_text(json.dumps(parts(), indent=1), encoding="utf-8")


def snap_dialog(name, action, prepare=None):
    """Open a dialog that blocks (Options, Properties), take its picture, and close it again. Waits until the dialog
    is really open; an error while preparing it is written to <name>.error.txt and the dialog is closed anyway."""
    def taken(tries=0):
        dialog = QApplication.activeModalWidget()
        if dialog is None:
            if tries < 20:
                QTimer.singleShot(500, lambda: taken(tries + 1))
            else:
                (OUT / f"{name}.error.txt").write_text("no modal dialog appeared\n", encoding="utf-8")
            return
        try:
            if prepare:
                prepare(dialog)
                QApplication.processEvents()
        except Exception:
            (OUT / f"{name}.error.txt").write_text(traceback.format_exc(), encoding="utf-8")
        try:
            dialog.grab().save(str(OUT / f"{name}.png"))
        finally:
            dialog.reject()
    QTimer.singleShot(WAIT, taken)
    action()


def run(name, steps):
    """Run the steps one by one, write a log, and close QGIS."""
    log = [f"QGIS {Qgis.version()}"]
    todo = list(steps)

    def close():
        (OUT / f"{name}.log").write_text("\n".join(log) + "\n", encoding="utf-8")
        from qgis.core import QgsProject
        QgsProject.instance().setDirty(False)          # no "save changes?" question on the way out
        QTimer.singleShot(5000, lambda: os._exit(0))   # QGIS sometimes hangs on exit after a properties dialog
        iface.actionExit().trigger()

    def step():
        if not todo:
            return close()
        f = todo.pop(0)
        (OUT / f"{name}.log").write_text("\n".join(log + [f"now   {f.__name__}"]) + "\n", encoding="utf-8")
        try:
            f()
            log.append(f"ok    {f.__name__}")
        except Exception:                                 # keep going: one bad picture should not hang QGIS
            log.append(f"FAIL  {f.__name__}\n{traceback.format_exc()}")
        QTimer.singleShot(WAIT, step)

    QTimer.singleShot(3000, step)
