"""Screenshots of Chapter 1: the SiPongi table, the province on the map, the UTM zone by expression, four areas per
kabupaten, the project CRS, Save Features As into one GeoPackage, the project variables, and the area check.
Run with: python qgis/shoot.py ch01

The scenario also writes figures/raw/ch01-checks.txt: what the dialogs say and what QGIS did (field types, the project
CRS after the first layers, the layers in kalteng.gpkg). The ledger quotes it.
"""
import json
import os
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, os.environ["SHOT_LIB"])
from qgis.core import (QgsCoordinateReferenceSystem, QgsExpression, QgsExpressionContextUtils, QgsFeatureRequest,  # noqa: E402
                       QgsField, QgsProject, QgsVectorLayer)
from qgis.gui import QgsAttributeTableFilterModel, QgsCodeEditorExpression, QgsDualView  # noqa: E402
from qgis.PyQt import sip  # noqa: E402
from qgis.PyQt.QtCore import QMetaType, QPoint, Qt, QTimer  # noqa: E402
from qgis.PyQt.QtGui import QColor  # noqa: E402
from qgis.PyQt.QtWidgets import (QAbstractButton, QApplication, QComboBox, QLabel, QLineEdit, QListWidget,  # noqa: E402
                                 QTableWidget, QTreeView, QWidget)
from qgis.utils import iface  # noqa: E402

import shotlib as s  # noqa: E402

SAMPLE = Path(os.environ["SHOT_LIB"]).parent / "sample-data"
HOME = s.WORK / "kalteng"
DATA = HOME / "data"
GPKG = DATA / "kalteng.gpkg"
CRS = "EPSG:9489"
HA = "to_real(replace(replace(\"luas_ha\", '.', ''), ',', '.'))"
TM = "PROJ:+proj=tmerc +lat_0=0 +lon_0=113.3 +k=0.9996 +x_0=500000 +y_0=10000000 +ellps=WGS84 +units=m +no_defs"
AREAS = [("km2_ellipsoid", "$area / 1000000"),
         ("km2_utm49s", "area(transform($geometry, 'EPSG:4326', 'EPSG:9489')) / 1000000"),
         ("km2_utm50s", "area(transform($geometry, 'EPSG:4326', 'EPSG:9490')) / 1000000"),
         ("km2_tm113", f"area(transform($geometry, 'EPSG:4326', '{TM}')) / 1000000")]
SEASON = "day(to_date(@season_end) - to_date(@season_start)) + 1"
notes = []
s.tables = []


def find(parent, cls):
    return [w for w in parent.findChildren(QWidget) if w.metaObject().className() == cls]


def settle(n=10, pause=0.1):
    for _ in range(n):
        QApplication.processEvents()
        time.sleep(pause)


def folder():
    DATA.mkdir(parents=True)
    for f in SAMPLE.iterdir():
        if f.suffix != ".py" and f.is_file():
            shutil.copy(f, DATA)
    iface.messageBar().clearWidgets()
    iface.newProject()
    meta = QgsProject.instance().metadata()
    meta.setAuthor("")                                  # the author comes from the computer's user name: keep it out
    QgsProject.instance().setMetadata(meta)
    QgsProject.instance().write(str(HOME / "kalteng.qgz"))
    notes.append("copied: " + ", ".join(sorted(p.name for p in DATA.iterdir())))
    notes.append(f"new project CRS: '{QgsProject.instance().crs().authid()}'")


def watchdog():
    """If a dialog is waiting, save its picture and its texts every 10 seconds."""
    def look():
        top = QApplication.activeModalWidget()
        if top is not None and top.metaObject().className() == "QMessageBox":
            top.grab().save(str(s.OUT / "ch01-question.png"))
            texts = [w.text() for w in top.findChildren(QLabel) if w.text()]
            buttons = [b.text() for b in top.findChildren(QAbstractButton) if b.text()]
            notes.append(f"QUESTION '{top.windowTitle()}': {texts} buttons {buttons}")
            (s.OUT / "ch01-hang.txt").write_text("\n".join(notes[-1:]), encoding="utf-8")
    s.dog = QTimer()
    s.dog.timeout.connect(look)
    s.dog.start(10000)


def load_sipongi():
    uri = (DATA / "sipongi_luas_kebakaran.csv").as_uri() + "?type=csv&delimiter=;&detectTypes=yes&geomType=none"
    s.sp = QgsVectorLayer(uri, "sipongi_luas_kebakaran", "delimitedtext")
    QgsProject.instance().addMapLayer(s.sp)
    notes.append(f"sipongi csv: {s.sp.featureCount()} rows, geometry type {s.sp.geometryType().name}, fields "
                 + ", ".join(f"{f.name()} {f.typeName()}" for f in s.sp.fields())
                 + f"; project CRS after adding it: '{QgsProject.instance().crs().authid()}'")


def ha_field():
    s.sp.addExpressionField(HA, QgsField("ha", QMetaType.Type.Double))
    req = QgsFeatureRequest(QgsExpression('"tahun" = 2019'))
    total = sum(f["ha"] for f in s.sp.getFeatures(req) if f["ha"] is not None and str(f["ha"]) != "NULL")
    nulls = sum(1 for f in s.sp.getFeatures() if f["ha"] is None or str(f["ha"]) == "NULL")
    notes.append(f"ha field: 2019 sum {total:.2f}; NULL rows {nulls}")


def dual(dialog):
    return sip.cast(find(dialog, "QgsDualView")[0], QgsDualView)


def table(name, layer_attr, filter_text=None, size=(1200, 520)):
    def step():
        for d in s.tables:
            d.close()
        layer = getattr(s, layer_attr)
        dialog = iface.showAttributeTable(layer)
        s.tables = [dialog]
        dialog.resize(*size)
        if filter_text:
            ids = [f.id() for f in layer.getFeatures(QgsFeatureRequest(QgsExpression(filter_text)))]
            view = dual(dialog)
            view.setFilteredFeatures(ids)
            view.setFilterMode(QgsAttributeTableFilterModel.FilterMode.ShowFilteredList)
        settle()
        window = dialog.window()
        window.resize(*size)                       # a new profile restores a small size after the first show
        dialog.resize(*size)
        settle()
        notes.append(f"{name}: dialog class {dialog.metaObject().className()}, window {window.metaObject().className()}, size {dialog.width()} x {dialog.height()}")
        dialog.grab().save(str(s.OUT / f"{name}.png"))
        model = dual(dialog).tableView().model()
        heads = [model.headerData(c, Qt.Orientation.Horizontal) for c in range(model.columnCount())]
        rows = [" | ".join(str(model.index(r, c).data()) for c in range(model.columnCount())) for r in range(min(4, model.rowCount()))]
        notes.append(f"{name}: title '{dialog.windowTitle()}', {model.rowCount()} rows; columns {heads}; rows: {rows}")
    step.__name__ = "table_" + name.replace("-", "_")
    return step


def close_tables():
    for d in s.tables:
        d.close()
    s.tables = []


def load_kabupaten():
    s.prov = QgsVectorLayer(f"{DATA / 'kalteng_boundaries.gpkg'}|layername=provinsi", "provinsi", "ogr")
    QgsProject.instance().addMapLayer(s.prov)
    ps = s.prov.renderer().symbol()
    ps.setColor(QColor("#eeeeea"))
    ps.symbolLayer(0).setStrokeColor(QColor("#9a9a9a"))
    s.kab = QgsVectorLayer(f"{DATA / 'kalteng_boundaries.gpkg'}|layername=kabupaten", "kabupaten", "ogr")
    QgsProject.instance().addMapLayer(s.kab)
    sym = s.kab.renderer().symbol()
    sym.setColor(QColor("#d9cfb4"))
    sym.symbolLayer(0).setStrokeColor(QColor("#7a6f58"))
    s.kab.triggerRepaint()
    iface.layerTreeView().refreshLayerSymbology(s.kab.id())
    s.prov.triggerRepaint()
    iface.layerTreeView().refreshLayerSymbology(s.prov.id())
    iface.setActiveLayer(s.kab)
    notes.append(f"project CRS after adding kabupaten: '{QgsProject.instance().crs().authid()}'")


def kalteng_map():
    from qgis.core import QgsRectangle
    iface.mapCanvas().setExtent(QgsRectangle(109.6, -4.4, 117.0, 1.6))
    iface.mapCanvas().refresh()
    settle(15, 0.2)
    e = iface.mapCanvas().extent()
    notes.append(f"01-kalteng canvas extent: {e.xMinimum():.5f} {e.yMinimum():.5f} {e.xMaximum():.5f} {e.yMaximum():.5f}")
    s.snap("01-kalteng")


def calculator(name, layer_attr, expression, feature=None, virtual=None):
    """Open the field calculator on a layer, type an expression, pick a feature, and record the preview."""
    def step():
        layer = getattr(s, layer_attr)
        iface.setActiveLayer(layer)

        def look(dialog):
            dialog.resize(1000, 640)
            editor = sip.cast(find(dialog, "QgsCodeEditorExpression")[0], QgsCodeEditorExpression)
            editor.setText(expression)
            if feature is not None:
                from qgis.gui import QgsFeaturePickerWidget
                fid = next(f.id() for f in layer.getFeatures(QgsFeatureRequest(QgsExpression(feature))))
                picker = sip.cast(find(dialog, "QgsFeaturePickerWidget")[0], QgsFeaturePickerWidget)
                picker.setFeature(fid)
            settle(15)
            labels = [w.text() for w in dialog.findChildren(QLabel) if w.isVisible() and w.text() and len(w.text()) < 120]
            preview = [w for w in find(dialog, "QgsExpressionPreviewWidget")]
            texts = [lb.text() for p in preview for lb in p.findChildren(QLabel) if lb.text()]
            types = [c.currentText() for c in dialog.findChildren(QComboBox) if c.isVisible() and c.objectName() == "mOutputFieldTypeComboBox"]
            boxes = [b.text() for b in dialog.findChildren(QAbstractButton) if b.isVisible() and b.text()]
            notes.append(f"{name}: '{dialog.windowTitle()}' expression {expression!r}; preview {texts}; type box {types}; "
                         f"labels {labels}; buttons {sorted(set(boxes))}")
            if virtual:
                combo = next(c for c in dialog.findChildren(QComboBox) if c.objectName() == "mOutputFieldTypeComboBox")
                notes.append(f"{name}: output types offered: {[combo.itemText(i) for i in range(combo.count())]}")
        s.snap_dialog(name, lambda: iface.actionOpenFieldCalculator().trigger(), look)
    step.__name__ = "calc_" + name.replace("-", "_")
    return step


def area_fields():
    for name, text in AREAS:
        s.kab.addExpressionField(text, QgsField(name, QMetaType.Type.Double))
    notes.append("area fields: " + " || ".join(
        f"{f['kabupaten']}: " + ", ".join(f"{n} {f[n]:.2f}" for n, _ in AREAS) for f in s.kab.getFeatures()))


def project_crs():
    def look(dialog):
        lists = dialog.findChildren(QListWidget)
        for lw in lists:
            for i in range(lw.count()):
                if lw.item(i).text() == "CRS":
                    lw.setCurrentRow(i)
        settle(5)
        from qgis.gui import QgsProjectionSelectionTreeWidget
        tree = sip.cast(find(dialog, "QgsProjectionSelectionTreeWidget")[0], QgsProjectionSelectionTreeWidget)
        filt = [w for w in tree.findChildren(QLineEdit) if w.isVisible()]
        if filt:
            filt[0].setText("9489")
        settle(10)
        tree.setCrs(QgsCoordinateReferenceSystem(CRS))
        settle(10)
        labels = [w.text() for w in dialog.findChildren(QLabel) if w.isVisible() and w.text() and len(w.text()) < 200]
        notes.append(f"01-project-crs: '{dialog.windowTitle()}' crs {tree.crs().authid()} {tree.crs().description()}; "
                     f"filter box {[f.placeholderText() for f in filt]}; labels {labels[:25]}")
    s.snap_dialog("01-project-crs", lambda: iface.showProjectPropertiesDialog(), look)


def set_crs():
    QgsProject.instance().setCrs(QgsCoordinateReferenceSystem(CRS))
    iface.mapCanvas().refresh()
    notes.append(f"project CRS now '{QgsProject.instance().crs().authid()}'")


def save_as(layer_attr, layer_name, picture=None, untick=()):
    """Right-click > Export > Save Features As, filled in as the chapter says, and accepted."""
    def step():
        layer = getattr(s, layer_attr)
        iface.setActiveLayer(layer)
        existed = GPKG.exists()

        def fill(tries=0):
            dialog = QApplication.activeModalWidget()
            if dialog is None or dialog.metaObject().className() != "QgsVectorLayerSaveAsDialog":
                if tries < 20:
                    QTimer.singleShot(500, lambda: fill(tries + 1))
                return
            dialog.resize(760, 820)
            from qgis.gui import QgsCollapsibleGroupBox, QgsFileWidget, QgsProjectionSelectionWidget
            fmt = dialog.findChild(QComboBox, "mFormatComboBox")
            fmt.setCurrentIndex(fmt.findText("GeoPackage"))
            settle(5)
            dialog.findChild(QgsFileWidget).setFilePath(str(GPKG))
            settle(3)
            name = dialog.findChild(QLineEdit, "leLayername")
            name.setText(layer_name)
            crs = sip.cast(find(dialog, "QgsProjectionSelectionWidget")[0], QgsProjectionSelectionWidget)
            crs.setCrs(QgsCoordinateReferenceSystem(CRS))
            groups = {}
            for g in find(dialog, "QgsCollapsibleGroupBox"):
                g = sip.cast(g, QgsCollapsibleGroupBox)
                groups[g.objectName()] = g.title()
                g.setCollapsed(g.objectName() not in ("mAttributesSelection",))
            settle(5)
            tables = dialog.findChildren(QTableWidget)
            fields = []
            for t in tables:
                for r in range(t.rowCount()):
                    item = t.item(r, 0)
                    if item is None:
                        continue
                    if item.text() in untick:
                        item.setCheckState(Qt.CheckState.Unchecked)
                    fields.append(f"{item.text()}={'on' if item.checkState() == Qt.CheckState.Checked else 'off'}")
            add = [b for b in dialog.findChildren(QAbstractButton) if b.objectName() == "mAddToCanvas"]
            settle(5)
            if picture:
                dialog.grab().save(str(s.OUT / f"{picture}.png"))
            labels = [w.text() for w in dialog.findChildren(QLabel) if w.isVisible() and w.text() and len(w.text()) < 80]
            notes.append(f"save {layer_name}: '{dialog.windowTitle()}' file existed {existed}; format {fmt.currentText()}; "
                         f"layer {name.text()}; crs {crs.crs().authid()}; groups {groups}; fields {fields}; "
                         f"add to map {[b.text() + '=' + str(b.isChecked()) for b in add]}; labels {labels}")
            dialog.accept()
        QTimer.singleShot(s.WAIT, fill)
        iface.actionLayerSaveAs().trigger()
    step.__name__ = f"save_{layer_name}"
    return step


def after_save():
    from osgeo import ogr
    ds = ogr.Open(str(GPKG))
    names = [ds.GetLayer(i).GetName() for i in range(ds.GetLayerCount())]
    counts = {n: ds.GetLayerByName(n).GetFeatureCount() for n in names}
    srs = {n: (ds.GetLayerByName(n).GetSpatialRef().GetAuthorityCode(None) if ds.GetLayerByName(n).GetSpatialRef() else None) for n in names}
    ds = None
    notes.append(f"kalteng.gpkg layers {counts}, EPSG {srs}; project layers: "
                 + " | ".join(f"{l.name()} <- {Path(l.source().split('|')[0]).name}" for l in QgsProject.instance().mapLayers().values()))


def swap_layers():
    """As the chapter says: remove the layers of kalteng_boundaries.gpkg (and the CSV once it is saved), and rename the
    layers of kalteng.gpkg, which QGIS names after the file and the layer, to the layer name alone."""
    project = QgsProject.instance()
    names = []
    for layer in list(project.mapLayers().values()):
        source = layer.source()
        if "kalteng_boundaries.gpkg" in source or ("sipongi_luas_kebakaran.csv" in source and s.saved_pk):
            project.removeMapLayer(layer.id())
        elif "kalteng.gpkg" in source:
            names.append(layer.name())
            layer.setName(source.split("layername=")[-1].split("|")[0])
    notes.append(f"names given by QGIS to the saved layers: {names}")
    s.kab = next(l for l in project.mapLayers().values() if l.name() == "kabupaten")


s.saved_pk = False


def mark_pk_saved():
    s.saved_pk = True


def load_kec_desa():
    s.kec = QgsVectorLayer(f"{DATA / 'kalteng_boundaries.gpkg'}|layername=kecamatan", "kecamatan", "ogr")
    s.desa = QgsVectorLayer(f"{DATA / 'kalteng_boundaries.gpkg'}|layername=desa", "desa", "ogr")
    QgsProject.instance().addMapLayers([s.kec, s.desa])


def variables():
    QgsExpressionContextUtils.setProjectVariables(QgsProject.instance(), {"season_start": "2019-07-01",
                                                                          "season_end": "2019-11-30",
                                                                          "utc_offset_h": "7"})
    meta = QgsProject.instance().metadata()
    meta.setAuthor("")                                  # QGIS fills in the computer's user name: keep it out
    QgsProject.instance().setMetadata(meta)

    def look(dialog):
        dialog.resize(1000, 860)
        for lw in dialog.findChildren(QListWidget):
            for i in range(lw.count()):
                if lw.item(i).text() == "Variables":
                    lw.setCurrentRow(i)
        settle(10)
        editor = find(dialog, "QgsVariableEditorWidget")
        rows = []
        if editor:
            tree = editor[0].findChild(QTreeView) or [w for w in editor[0].findChildren(QWidget) if w.metaObject().className() == "QgsVariableEditorTree"][0]
            tree = sip.cast(tree, QTreeView)
            m = tree.model()
            for r in range(m.rowCount()):
                top = m.index(r, 0)
                tree.expand(top)
                kids = [f"{m.index(k, 0, top).data()}={m.index(k, 1, top).data()}" for k in range(m.rowCount(top))]
                rows.append(f"{top.data()}: " + ", ".join(kids))
            for r in range(m.rowCount()):
                if m.index(r, 0).data() == "Global":
                    tree.collapse(m.index(r, 0))
            tree.setColumnWidth(0, 260)
            last = m.index(m.rowCount() - 1, 0)
            tree.scrollTo(m.index(m.rowCount(last) - 1, 0, last))
            buttons = [(b.objectName(), b.toolTip(), b.text()) for b in editor[0].findChildren(QAbstractButton) if b.isVisible()]
            notes.append(f"variables buttons: {buttons}")
        settle(5)
        private = ("user_full_name", "user_account_name", "project_author")
        rows = [", ".join(x for x in r.split(", ") if not x.startswith(private)) for r in rows]
        notes.append("project variables page: " + " || ".join(r for r in rows if not r.startswith("Global"))[:900])
        notes.append("project variables (ours): " + str({k: v for k, v in QgsExpressionContextUtils.projectScope(QgsProject.instance()).variables().items()} if False else
                     {k: QgsExpressionContextUtils.projectScope(QgsProject.instance()).variable(k) for k in ("season_start", "season_end", "utc_offset_h", "project_author")}))
    s.snap_dialog("01-variables", lambda: iface.showProjectPropertiesDialog(), look)


def season_days():
    from qgis.core import QgsExpressionContext
    context = QgsExpressionContext(QgsExpressionContextUtils.globalProjectLayerScopes(s.kab))
    e = QgsExpression(SEASON)
    notes.append(f"season days: {SEASON} -> {e.evaluate(context)!r} {e.evalErrorString()!r}")
    sp = next(l for l in QgsProject.instance().mapLayers().values() if l.name() == "sipongi")
    notes.append(f"sipongi in the GeoPackage: fields " + ", ".join(f"{f.name()} {f.typeName()}" for f in sp.fields())
                 + f"; 2019 sum {sum(f['ha'] for f in sp.getFeatures(QgsFeatureRequest(QgsExpression('\"tahun\" = 2019'))) if f['ha']):.2f}")


def check_values():
    from qgis.core import QgsExpressionContext
    context = QgsExpressionContext(QgsExpressionContextUtils.globalProjectLayerScopes(s.kab))
    context.setFeature(next(s.kab.getFeatures()))
    for text in ("sum(area($geometry)) / 1000000", "sum($area) / 1000000", "layer_property(@layer, 'crs')", SEASON):
        e = QgsExpression(text)
        e.prepare(context)
        notes.append(f"check on {s.kab.name()} ({Path(s.kab.source().split('|')[0]).name}): {text} -> {e.evaluate(context)!r}")


def write_notes():
    close_tables()
    QgsProject.instance().write(str(HOME / "kalteng.qgz"))
    # QGIS joins names in titles with a long dash; the notes use " - " instead
    (s.OUT / "ch01-checks.txt").write_text("\n".join(notes).replace("\u2014", "-") + "\n", encoding="utf-8")


s.run("ch01", [s.light, watchdog, folder, load_sipongi, ha_field,
               table("01-sipongi", "sp", size=(900, 520)), close_tables,
               load_kabupaten, kalteng_map,
               calculator("01-zone", "kab", "floor((x_max($geometry) + 180) / 6) + 1", feature="\"kabupaten\" = 'Murung Raya'"),
               area_fields, table("01-areas", "kab", size=(1250, 470)), close_tables, write_notes,
               project_crs, set_crs,
               save_as("kab", "kabupaten", picture="01-save-as", untick=[n for n, _ in AREAS]),
               save_as("prov", "provinsi"), after_save, swap_layers,
               load_kec_desa, save_as("kec", "kecamatan"), save_as("desa", "desa"),
               save_as("sp", "sipongi"), mark_pk_saved, after_save, swap_layers, write_notes,
               variables, season_days,
               calculator("01-check", "kab", "sum(area($geometry)) / 1000000"), check_values,
               write_notes])
