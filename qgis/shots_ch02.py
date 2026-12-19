"""Screenshots of Chapter 2: the Delimited Text dialog for the VIIRS file, the Query Builder with the type filter, the
season on the map, Join attributes by location, the count by expression on the kabupaten, and the virtual layer.
Run with: python qgis/shoot.py ch02

The project starts where Chapter 1 ends (kalteng.gpkg in EPSG:9489 with the boundaries and the SiPongi table, the
project variables). The scenario also writes figures/raw/ch02-checks.txt: what the dialogs say and what QGIS did.
"""
import os
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, os.environ["SHOT_LIB"])
import processing  # noqa: E402
from qgis.core import (QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsExpression, QgsExpressionContext,  # noqa: E402
                       QgsExpressionContextUtils, QgsFeatureRequest, QgsField, QgsMarkerSymbol, QgsProject,
                       QgsRectangle, QgsVectorFileWriter, QgsVectorLayer)
from qgis.gui import QgsAttributeTableFilterModel, QgsCodeEditorExpression, QgsDualView  # noqa: E402
from qgis.PyQt import sip  # noqa: E402
from qgis.PyQt.QtCore import QMetaType, Qt, QTimer  # noqa: E402
from qgis.PyQt.QtGui import QColor  # noqa: E402
from qgis.PyQt.QtWidgets import (QAbstractButton, QApplication, QCheckBox, QComboBox, QLabel, QLineEdit,  # noqa: E402
                                 QRadioButton, QWidget)
from qgis.utils import iface  # noqa: E402

import shotlib as s  # noqa: E402

SAMPLE = Path(os.environ["SHOT_LIB"]).parent / "sample-data"
HOME = s.WORK / "kalteng"
DATA = HOME / "data"
GPKG = DATA / "kalteng.gpkg"
CRS = QgsCoordinateReferenceSystem("EPSG:9489")
P = QgsProject.instance()
CSV = DATA / "firms_viirs_snpp_2019.csv"
URI = CSV.as_uri() + "?type=csv&detectTypes=yes&xField=longitude&yField=latitude&crs=EPSG:4326&spatialIndex=yes"
COUNT = "sum(array_length(overlay_contains('hotspots_snpp', $id)))"
PER_KAB = "array_length(overlay_contains('hotspots_snpp', $id))"
SQL = ("SELECT k.kabupaten, count(*) AS n\nFROM kabupaten AS k\nJOIN hotspots_snpp AS h\n"
       "  ON h._search_frame_ = k.geometry AND ST_Within(h.geometry, k.geometry)\nGROUP BY k.kabupaten\nORDER BY n DESC")
notes = []
s.tables = []


def find(parent, cls):
    return [w for w in parent.findChildren(QWidget) if w.metaObject().className() == cls]


def settle(n=10, pause=0.1):
    for _ in range(n):
        QApplication.processEvents()
        time.sleep(pause)


def write(layer, name, crs=CRS):
    o = QgsVectorFileWriter.SaveVectorOptions()
    o.driverName = "GPKG"
    o.layerName = name
    o.actionOnExistingFile = (QgsVectorFileWriter.ActionOnExistingFile.CreateOrOverwriteLayer if GPKG.exists()
                              else QgsVectorFileWriter.ActionOnExistingFile.CreateOrOverwriteFile)
    if crs is not None and layer.crs().isValid():
        o.ct = QgsCoordinateTransform(layer.crs(), crs, P)
    err = QgsVectorFileWriter.writeAsVectorFormatV3(layer, str(GPKG), P.transformContext(), o)
    assert err[0] == QgsVectorFileWriter.WriterError.NoError, err


def load(name):
    for old in P.mapLayersByName(name):
        P.removeMapLayer(old.id())
    layer = QgsVectorLayer(f"{GPKG}|layername={name}", name, "ogr")
    assert layer.isValid(), name
    P.addMapLayer(layer)
    return layer


def watchdog():
    def look():
        top = QApplication.activeModalWidget()
        if top is not None and top.metaObject().className() == "QMessageBox":
            top.grab().save(str(s.OUT / "ch02-question.png"))
            notes.append(f"QUESTION '{top.windowTitle()}': {[w.text() for w in top.findChildren(QLabel) if w.text()]}")
    s.dog = QTimer()
    s.dog.timeout.connect(look)
    s.dog.start(10000)


def chapter1():
    """The end of Chapter 1: kalteng.gpkg in EPSG:9489 and the project with its variables."""
    DATA.mkdir(parents=True)
    for f in SAMPLE.iterdir():
        if f.suffix not in (".py", ".txt") and f.is_file():
            shutil.copy(f, DATA)
    iface.messageBar().clearWidgets()
    iface.newProject()
    P.setCrs(CRS)
    for name in ("provinsi", "kabupaten", "kecamatan", "desa"):
        write(QgsVectorLayer(f"{DATA / 'kalteng_boundaries.gpkg'}|layername={name}", name, "ogr"), name)
    sp = QgsVectorLayer((DATA / "sipongi_luas_kebakaran.csv").as_uri() + "?type=csv&delimiter=;&detectTypes=yes&geomType=none",
                        "sipongi", "delimitedtext")
    sp.addExpressionField("to_real(replace(replace(\"luas_ha\", '.', ''), ',', '.'))", QgsField("ha", QMetaType.Type.Double))
    write(sp, "sipongi", crs=None)
    s.prov, s.kab = load("provinsi"), load("kabupaten")
    QgsExpressionContextUtils.setProjectVariables(P, {"season_start": "2019-07-01", "season_end": "2019-11-30",
                                                      "utc_offset_h": "7"})
    meta = P.metadata()
    meta.setAuthor("")
    P.setMetadata(meta)
    for layer, fill, line in ((s.prov, "#eeeeea", "#9a9a9a"), (s.kab, "#d9cfb4", "#7a6f58")):
        sym = layer.renderer().symbol()
        sym.setColor(QColor(fill))
        sym.symbolLayer(0).setStrokeColor(QColor(line))
        layer.triggerRepaint()
        iface.layerTreeView().refreshLayerSymbology(layer.id())
    P.write(str(HOME / "kalteng.qgz"))
    notes.append(f"chapter 1 state: project CRS {P.crs().authid()}, layers {[l.name() for l in P.mapLayers().values()]}")


def source_dialog():
    """Layer > Add Layer > Add Delimited Text Layer, filled in as the chapter says."""
    from qgis.gui import QgsFileWidget, QgsGui, QgsProjectionSelectionWidget
    w = QgsGui.sourceSelectProviderRegistry().providerByName("delimitedtext").createDataSourceWidget()
    w.resize(1000, 1240)
    w.show()
    settle(5)
    from qgis.gui import QgsCollapsibleGroupBoxBasic
    for g in w.findChildren(QWidget):
        if "CollapsibleGroupBox" in g.metaObject().className():
            sip.cast(g, QgsCollapsibleGroupBoxBasic).setCollapsed(False)
    w.findChild(QgsFileWidget).setFilePath(str(CSV))
    settle(20, 0.1)
    for r in w.findChildren(QRadioButton):
        if r.text().startswith("CSV"):
            r.setChecked(True)
    settle(5)
    combos = {c.objectName(): c for c in w.findChildren(QComboBox)}
    for key, value in (("cmbXField", "longitude"), ("cmbYField", "latitude")):
        if key in combos:
            combos[key].setCurrentIndex(combos[key].findText(value))
    for c in w.findChildren(QCheckBox):
        if c.text() in ("Use spatial index",):
            c.setChecked(True)
    crs = find(w, "QgsProjectionSelectionWidget")
    if crs:
        sip.cast(crs[0], QgsProjectionSelectionWidget).setCrs(QgsCoordinateReferenceSystem("EPSG:4326"))
    settle(15, 0.1)
    notes.append("delimited text dialog: combos " + str({k: c.currentText() for k, c in combos.items()})
                 + " checks " + str([(c.text(), c.isChecked()) for c in w.findChildren(QCheckBox) if c.text()])
                 + " radios " + str([(r.text(), r.isChecked()) for r in w.findChildren(QRadioButton)])
                 + " labels " + str([x.text() for x in w.findChildren(QLabel) if x.isVisible() and x.text() and len(x.text()) < 60]))
    # the sample table: the types the dialog shows for each column
    tables = [t for t in w.findChildren(QWidget) if t.metaObject().className() == "QTableWidget"]
    for t in tables:
        from qgis.PyQt.QtWidgets import QTableWidget
        t = sip.cast(t, QTableWidget)
        heads = []
        for c in range(t.columnCount()):
            h = t.horizontalHeaderItem(c)
            cell = t.cellWidget(0, c)
            heads.append((h.text() if h else None, cell.currentText() if isinstance(cell, QComboBox) else None))
        notes.append(f"sample table: {heads}; first row {[t.item(1, c).text() if t.item(1, c) else None for c in range(t.columnCount())]}")
    w.grab().save(str(s.OUT / "02-source.png"))
    w.close()


def load_csv():
    s.raw = QgsVectorLayer(URI, "firms_viirs_snpp_2019", "delimitedtext")
    P.addMapLayer(s.raw)
    notes.append(f"csv layer: {s.raw.featureCount()} rows; fields " + ", ".join(f"{f.name()} {f.typeName()}" for f in s.raw.fields())
                 + f"; spatial index {s.raw.dataProvider().hasSpatialIndex().name}")


def query_builder():
    from qgis.gui import QgsQueryBuilder
    qb = QgsQueryBuilder(s.raw)
    qb.setSql('"type" = 0')
    qb.resize(900, 640)
    qb.show()
    settle(10)
    fields = [w for w in qb.findChildren(QWidget) if w.metaObject().className() == "QListView"]
    for lv in fields:
        m = lv.model()
        for r in range(m.rowCount()):
            if m.index(r, 0).data() == "type":
                lv.setCurrentIndex(m.index(r, 0))
    settle(5)
    buttons = [b.text() for b in qb.findChildren(QAbstractButton) if b.isVisible() and b.text()]
    notes.append(f"query builder: '{qb.windowTitle()}' buttons {buttons}")
    qb.grab().save(str(s.OUT / "02-query.png"))
    qb.close()
    s.raw.setSubsetString('"type" = 0')
    notes.append(f"after the filter: {s.raw.featureCount()} rows")


def join():
    params = {"INPUT": s.raw, "PREDICATE": [5], "JOIN": s.kab, "JOIN_FIELDS": ["kabupaten"], "METHOD": 1,
              "DISCARD_NONMATCHING": False, "PREFIX": "", "OUTPUT": "TEMPORARY_OUTPUT"}
    dialog = processing.createAlgorithmDialog("native:joinattributesbylocation", params)
    dialog.setMinimumSize(1000, 900)        # resize() alone is undone by the dialog's saved geometry
    dialog.show()
    settle(10)
    dialog.resize(1000, 900)
    settle(10)
    labels = [w.text() for w in dialog.findChildren(QLabel) if w.isVisible() and w.text() and len(w.text()) < 100]
    combos = [c.currentText() for c in dialog.findChildren(QComboBox) if c.isVisible()]
    checks = [(c.text(), c.isChecked()) for c in dialog.findChildren(QCheckBox) if c.isVisible() and c.text()]
    notes.append(f"02-join: '{dialog.windowTitle()}' labels {labels}; combos {combos}; checks {checks}")
    dialog.grab().save(str(s.OUT / "02-join.png"))
    dialog.close()
    t = time.perf_counter()
    r = processing.run("native:joinattributesbylocation", params)
    out = r["OUTPUT"]
    out = P.mapLayer(out) if isinstance(out, str) else out
    notes.append(f"join ran in {time.perf_counter() - t:.1f} s: {out.featureCount()} rows, joined {r.get('JOINED_COUNT')}, "
                 f"name '{out.name()}', CRS {out.crs().authid()}")
    write(out, "hotspots_snpp")
    P.removeMapLayer(s.raw.id())
    s.hs = load("hotspots_snpp")
    sym = QgsMarkerSymbol.createSimple({"name": "circle", "color": "#c62828", "outline_style": "no", "size": "0.8"})
    s.hs.renderer().setSymbol(sym)
    s.hs.triggerRepaint()
    iface.layerTreeView().refreshLayerSymbology(s.hs.id())
    n = sum(1 for _ in s.hs.getFeatures(QgsFeatureRequest(QgsExpression('"kabupaten" IS NOT NULL'))))
    notes.append(f"hotspots_snpp in kalteng.gpkg: {s.hs.featureCount()} features, CRS {s.hs.crs().authid()}, "
                 f"\"kabupaten\" IS NOT NULL keeps {n}")


def season_map():
    iface.setActiveLayer(s.hs)
    iface.mapCanvas().setExtent(QgsRectangle(330000, 9560000, 1090000, 10130000))
    iface.mapCanvas().refresh()
    settle(25, 0.2)
    e = iface.mapCanvas().extent()
    notes.append(f"02-map canvas extent: {e.xMinimum():.0f} {e.yMinimum():.0f} {e.xMaximum():.0f} {e.yMaximum():.0f}")
    s.snap("02-map")


def dual(dialog):
    return sip.cast(find(dialog, "QgsDualView")[0], QgsDualView)


def table(name, layer_attr, filter_text=None, size=(1200, 520)):
    def step():
        for d in s.tables:
            d.close()
        layer = getattr(s, layer_attr)
        dialog = iface.showAttributeTable(layer)
        s.tables = [dialog]
        if filter_text:
            ids = [f.id() for f in layer.getFeatures(QgsFeatureRequest(QgsExpression(filter_text)))]
            view = dual(dialog)
            view.setFilteredFeatures(ids)
            view.setFilterMode(QgsAttributeTableFilterModel.FilterMode.ShowFilteredList)
        settle()
        dialog.window().resize(*size)
        dialog.resize(*size)
        settle()
        dialog.grab().save(str(s.OUT / f"{name}.png"))
        model = dual(dialog).tableView().model()
        heads = [model.headerData(c, Qt.Orientation.Horizontal) for c in range(model.columnCount())]
        rows = [" | ".join(str(model.index(r, c).data()) for c in range(model.columnCount())) for r in range(min(15, model.rowCount()))]
        notes.append(f"{name}: title '{dialog.windowTitle()}', {model.rowCount()} rows; columns {heads}; rows: {rows}")
    step.__name__ = "table_" + name.replace("-", "_")
    return step


def close_tables():
    for d in s.tables:
        d.close()
    s.tables = []


def calculator(name, layer_attr, expression, feature=None):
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
                sip.cast(find(dialog, "QgsFeaturePickerWidget")[0], QgsFeaturePickerWidget).setFeature(fid)
            settle(80, 0.2)
            preview = [lb.text() for p in find(dialog, "QgsExpressionPreviewWidget") for lb in p.findChildren(QLabel) if lb.text()]
            notes.append(f"{name}: expression {expression!r}; preview {preview}")
        s.snap_dialog(name, lambda: iface.actionOpenFieldCalculator().trigger(), look)
    step.__name__ = "calc_" + name.replace("-", "_")
    return step


def per_kabupaten():
    s.kab.addExpressionField(PER_KAB, QgsField("n_snpp", QMetaType.Type.Int))
    notes.append("n_snpp: " + "; ".join(f"{f['kabupaten']} {f['n_snpp']}" for f in s.kab.getFeatures()))


def virtual():
    s.vl = QgsVectorLayer(f"?query={SQL}", "virtual_layer", "virtual")
    notes.append(f"virtual layer valid {s.vl.isValid()}, {s.vl.featureCount()} rows, fields {s.vl.fields().names()}; "
                 f"sum {sum(f['n'] for f in s.vl.getFeatures())}")
    P.addMapLayer(s.vl)


def season_filter():
    filt = "\"kabupaten\" IS NOT NULL AND \"acq_date\" >= to_date(@season_start) AND \"acq_date\" <= to_date(@season_end)"
    r = QgsFeatureRequest(QgsExpression(filt))
    r.setExpressionContext(QgsExpressionContext(QgsExpressionContextUtils.globalProjectLayerScopes(s.hs)))
    notes.append(f"season filter with the project variables (text '7' etc.): {sum(1 for _ in s.hs.getFeatures(r))}")


def ui_labels():
    for alg in ("native:joinattributesbylocation", "native:countpointsinpolygon"):
        a_ = processing.core.Processing.QgsApplication.processingRegistry().algorithmById(alg)
        notes.append(f"{alg}: name '{a_.displayName()}', group '{a_.group()}'; params "
                     + str([(q.name(), q.description()) for q in a_.parameterDefinitions()]))
        if alg == "native:joinattributesbylocation":
            notes.append(f"  predicates {a_.parameterDefinition('PREDICATE').options()}; methods {a_.parameterDefinition('METHOD').options()}")


def write_notes():
    close_tables()
    P.write(str(HOME / "kalteng.qgz"))
    (s.OUT / "ch02-checks.txt").write_text("\n".join(notes).replace("\u2014", "-") + "\n", encoding="utf-8")


def state():
    """Everything Chapter 2 builds, without its pictures: where Chapter 3 starts (shots_ch03.py calls this)."""
    chapter1()
    load_csv()
    s.raw.setSubsetString('"type" = 0')
    r = processing.run("native:joinattributesbylocation", {"INPUT": s.raw, "PREDICATE": [5], "JOIN": s.kab,
                                                            "JOIN_FIELDS": ["kabupaten"], "METHOD": 1,
                                                            "DISCARD_NONMATCHING": False, "PREFIX": "", "OUTPUT": "memory:"})
    write(r["OUTPUT"], "hotspots_snpp")
    P.removeMapLayer(s.raw.id())
    s.hs = load("hotspots_snpp")


if os.environ.get("SHOT_NAME", "ch02") == "ch02":
    s.run("ch02", [s.light, watchdog, chapter1, source_dialog, load_csv, query_builder, write_notes,
                   join, season_map, write_notes,
                   calculator("02-count", "kab", COUNT), per_kabupaten,
                   table("02-kabupaten", "kab", size=(900, 470)), close_tables,
                   virtual, table("02-virtual", "vl", size=(520, 470)), close_tables,
                   season_filter, ui_labels, write_notes])
