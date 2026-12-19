"""Screenshots of Chapter 3: three sensors over one fire on its busiest day, the MODIS confidence classes, the UTC
instant by expression, the night passes in UTC and WIB, Join attributes by nearest, and the per-day check.
Run with: python qgis/shoot.py ch03

The project starts where Chapter 2 ends (shots_ch02.state()). The scenario also writes figures/raw/ch03-checks.txt.
"""
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, os.environ["SHOT_LIB"])
import processing  # noqa: E402
from qgis.core import (QgsExpression, QgsExpressionContext, QgsExpressionContextUtils, QgsFeatureRequest, QgsField,  # noqa: E402
                       QgsMarkerSymbol, QgsRectangle, QgsVectorLayer)
from qgis.gui import QgsAttributeTableFilterModel, QgsCodeEditorExpression  # noqa: E402
from qgis.PyQt import sip  # noqa: E402
from qgis.PyQt.QtCore import QMetaType, Qt  # noqa: E402
from qgis.PyQt.QtWidgets import QCheckBox, QComboBox, QLabel, QLineEdit  # noqa: E402
from qgis.utils import iface  # noqa: E402

import shotlib as s  # noqa: E402
import shots_ch02 as c2  # noqa: E402  (does not run: SHOT_NAME is ch03)

P = c2.P
notes = c2.notes
UTC = ("to_datetime(format_date(\"acq_date\", 'yyyy-MM-dd') || 'T'\n"
       "  || left(lpad(to_string(\"acq_time\"), 4, '0'), 2) || ':'\n"
       "  || right(lpad(to_string(\"acq_time\"), 4, '0'), 2) || ':00Z')")
DATE_WIB = "to_date(\"t_utc\" + make_interval(hours:=@utc_offset_h))"
HOUR_WIB = "hour(\"t_utc\" + make_interval(hours:=@utc_offset_h))"
NAIVE = ("to_datetime(format_date(\"acq_date\", 'yyyy-MM-dd') || ' ' || lpad(to_string(\"acq_time\"), 4, '0'),\n"
         "            'yyyy-MM-dd hhmm') + make_interval(hours:=@utc_offset_h)")
CLASS = ("CASE\n  WHEN \"confidence\" < 30 THEN 'l'\n  WHEN \"confidence\" < 80 THEN 'n'\n  ELSE 'h'\nEND")
DAY = "2019-09-13"
WIB_ROWS = "\"daynight\" = 'N' AND \"acq_date\" = '2019-09-12'"
SQL = ("SELECT date_wib, count(*) AS n\nFROM hotspots_snpp\nWHERE kabupaten IS NOT NULL\nGROUP BY date_wib\nORDER BY n DESC")


def add_field(layer, name, expression, ftype):
    """The field calculator with Create a new field on a GeoPackage layer, then Save Layer Edits."""
    t = {"text": QMetaType.Type.QString, "int": QMetaType.Type.Int, "date": QMetaType.Type.QDate,
         "datetime": QMetaType.Type.QDateTime, "double": QMetaType.Type.Double}[ftype]
    layer.startEditing()
    layer.addAttribute(QgsField(name, t))
    layer.updateFields()
    idx = layer.fields().indexOf(name)
    e = QgsExpression(expression)
    ctx = QgsExpressionContext(QgsExpressionContextUtils.globalProjectLayerScopes(layer))
    e.prepare(ctx)
    for f in layer.getFeatures():
        ctx.setFeature(f)
        layer.changeAttributeValue(f.id(), idx, e.evaluate(ctx))
    assert layer.commitChanges(), layer.commitErrors()


def with_times(layer):
    """The fields the chapter makes with the field calculator, as virtual fields of a temporary layer, so the writer
    stores them in one pass (the edit buffer is far slower on 400,000 points). Values are the same: the UTC instant
    is written with its Z either way."""
    layer.addExpressionField(UTC, QgsField("t_utc", QMetaType.Type.QDateTime))
    layer.addExpressionField(f"to_date({UTC} + make_interval(hours:=@utc_offset_h))", QgsField("date_wib", QMetaType.Type.QDate))
    layer.addExpressionField(f"hour({UTC} + make_interval(hours:=@utc_offset_h))", QgsField("hour_wib", QMetaType.Type.Int))
    return layer


def state():
    """Chapter 2's end, with the time fields of this chapter already in hotspots_snpp."""
    c2.chapter1()
    c2.load_csv()
    c2.s.raw.setSubsetString('"type" = 0')
    r = processing.run("native:joinattributesbylocation", {"INPUT": c2.s.raw, "PREDICATE": [5], "JOIN": c2.s.kab,
                                                            "JOIN_FIELDS": ["kabupaten"], "METHOD": 1,
                                                            "DISCARD_NONMATCHING": False, "PREFIX": "", "OUTPUT": "memory:"})
    c2.write(with_times(r["OUTPUT"]), "hotspots_snpp")
    P.removeMapLayer(c2.s.raw.id())
    c2.s.hs = c2.load("hotspots_snpp")


def more_sensors():
    """Chapter 3, section 1: the NOAA-20 and MODIS files the way Chapter 2 loaded S-NPP."""
    for key, name in (("noaa20", "firms_viirs_noaa20_2019.csv"), ("modis", "firms_modis_2019.csv")):
        raw = QgsVectorLayer((c2.DATA / name).as_uri() + "?type=csv&detectTypes=yes&xField=longitude&yField=latitude"
                             "&crs=EPSG:4326&spatialIndex=yes", name, "delimitedtext")
        raw.setSubsetString('"type" = 0')
        out = processing.run("native:joinattributesbylocation", {"INPUT": raw, "PREDICATE": [5], "JOIN": c2.s.kab,
                                                                  "JOIN_FIELDS": ["kabupaten"], "METHOD": 1,
                                                                  "DISCARD_NONMATCHING": False, "PREFIX": "",
                                                                  "OUTPUT": "memory:"})["OUTPUT"]
        c2.write(with_times(out), f"hotspots_{key}")
        setattr(s, key, c2.load(f"hotspots_{key}"))
    s.snpp = c2.s.hs
    for key in ("snpp", "noaa20", "modis"):
        lay = getattr(s, key)
        n = sum(1 for _ in lay.getFeatures(QgsFeatureRequest(QgsExpression('"kabupaten" IS NOT NULL'))))
        notes.append(f"hotspots_{key}: {lay.featureCount()} features, {n} in the province")


def time_fields():
    """t_naive the way a reader makes it, with the field calculator on the GeoPackage layer (the edit buffer is what
    converts the computer's time zone), on the night passes of 12 September only: the rows the picture shows."""
    lay = s.snpp
    lay.startEditing()
    lay.addAttribute(QgsField("t_naive", QMetaType.Type.QDateTime))
    lay.updateFields()
    idx = lay.fields().indexOf("t_naive")
    e = QgsExpression(NAIVE)
    ctx = QgsExpressionContext(QgsExpressionContextUtils.globalProjectLayerScopes(lay))
    e.prepare(ctx)
    for f in lay.getFeatures(QgsFeatureRequest(QgsExpression(WIB_ROWS))):
        ctx.setFeature(f)
        lay.changeAttributeValue(f.id(), idx, e.evaluate(ctx))
    assert lay.commitChanges(), lay.commitErrors()
    f = next(s.snpp.getFeatures(QgsFeatureRequest(QgsExpression(WIB_ROWS))))
    notes.append(f"first night row: {f['acq_date'].toString('yyyy-MM-dd')} {f['acq_time']} -> t_utc {f['t_utc'].toString('yyyy-MM-dd hh:mm')} "
                 f"({f['t_utc'].timeSpec().name}), date_wib {f['date_wib'].toString('yyyy-MM-dd')}, hour_wib {f['hour_wib']}, "
                 f"t_naive {f['t_naive'].toString('yyyy-MM-dd hh:mm')} ({f['t_naive'].timeSpec().name})")
    add_field(s.modis, "conf_class", CLASS, "text")


def style():
    # squares of the nominal pixel at nadir, in metres on the map: 1 km for MODIS, 375 m for VIIRS
    for key, fill, line, size in (("modis", "0,0,0,0", "#e08a00", 1000), ("noaa20", "31,95,191,110", "#1f5fbf", 375),
                                  ("snpp", "198,40,40,110", "#c62828", 375)):
        lay = getattr(s, key)
        sym = QgsMarkerSymbol.createSimple({"name": "square", "color": fill, "outline_color": line,
                                            "outline_width": "0.5" if key == "modis" else "0.2", "size": str(size),
                                            "size_unit": "MapUnit"})
        lay.renderer().setSymbol(sym)
        lay.setSubsetString(f"\"date_wib\" = '{DAY}'")
        lay.triggerRepaint()
        iface.layerTreeView().refreshLayerSymbology(lay.id())


def one_fire():
    """Zoom to the 10 km square with most S-NPP detections on the busiest day, and take the map."""
    cells = {}
    for f in s.snpp.getFeatures(QgsFeatureRequest(QgsExpression('"kabupaten" IS NOT NULL'))):
        p = f.geometry().asPoint()
        k = (int(p.x() // 10000), int(p.y() // 10000))
        cells[k] = cells.get(k, 0) + 1
    (cx, cy), n = max(cells.items(), key=lambda kv: kv[1])
    x, y = cx * 10000 + 5000, cy * 10000 + 5000
    iface.mapCanvas().setExtent(QgsRectangle(x - 9000, y - 5500, x + 9000, y + 5500))
    iface.mapCanvas().refresh()
    c2.settle(25, 0.2)
    e = iface.mapCanvas().extent()
    counts = {k: sum(1 for _ in getattr(s, k).getFeatures(QgsFeatureRequest(e))) for k in ("snpp", "noaa20", "modis")}
    notes.append(f"03-fire: busiest 10 km cell on {DAY} holds {n} S-NPP detections; centre {x} {y}; "
                 f"canvas extent {e.xMinimum():.0f} {e.yMinimum():.0f} {e.xMaximum():.0f} {e.yMaximum():.0f}; in view {counts}")
    root = P.layerTreeRoot()
    for lay in (c2.s.prov,):
        root.findLayer(lay.id()).setItemVisibilityChecked(False)
    c2.settle(10, 0.2)
    s.snap("03-fire")
    for key in ("snpp", "noaa20", "modis"):
        getattr(s, key).setSubsetString("")
    root.findLayer(c2.s.prov.id()).setItemVisibilityChecked(True)


def calculator(name, layer_attr, expression, feature=None, field=None, ftype=None):
    def step():
        layer = getattr(s, layer_attr)
        iface.setActiveLayer(layer)

        def look(dialog):
            dialog.resize(1000, 640)
            editor = sip.cast(c2.find(dialog, "QgsCodeEditorExpression")[0], QgsCodeEditorExpression)
            editor.setText(expression)
            if field:
                dialog.findChild(QLineEdit, "mOutputFieldNameLineEdit").setText(field)
            if ftype:
                combo = dialog.findChild(QComboBox, "mOutputFieldTypeComboBox")
                combo.setCurrentIndex(combo.findText(ftype))
                notes.append(f"{name}: field types offered {[combo.itemText(i) for i in range(combo.count())]}")
            if feature is not None:
                from qgis.gui import QgsFeaturePickerWidget
                fid = next(f.id() for f in layer.getFeatures(QgsFeatureRequest(QgsExpression(feature))))
                sip.cast(c2.find(dialog, "QgsFeaturePickerWidget")[0], QgsFeaturePickerWidget).setFeature(fid)
            c2.settle(20, 0.2)
            preview = [lb.text() for p in c2.find(dialog, "QgsExpressionPreviewWidget") for lb in p.findChildren(QLabel) if lb.text()]
            notes.append(f"{name}: expression {expression!r}; preview {preview}")
        s.snap_dialog(name, lambda: iface.actionOpenFieldCalculator().trigger(), look)
    step.__name__ = "calc_" + name.replace("-", "_")
    return step


def table(name, layer_attr, filter_text=None, size=(1000, 420), show=None):
    def step():
        c2.close_tables()
        layer = getattr(s, layer_attr)
        if show:
            config = layer.attributeTableConfig()
            config.update(layer.fields())
            cols = config.columns()
            for c in cols:
                c.hidden = c.name not in show
            config.setColumns(cols)
            layer.setAttributeTableConfig(config)
        dialog = iface.showAttributeTable(layer)
        c2.s.tables = [dialog]
        view = c2.dual(dialog)
        if filter_text:
            ids = [f.id() for f in layer.getFeatures(QgsFeatureRequest(QgsExpression(filter_text)).setLimit(200))]
            view.setFilteredFeatures(ids)
            view.setFilterMode(QgsAttributeTableFilterModel.FilterMode.ShowFilteredList)
        c2.settle()
        dialog.window().resize(*size)
        dialog.resize(*size)
        c2.settle()
        view.tableView().resizeColumnsToContents()
        c2.settle(5)
        dialog.grab().save(str(s.OUT / f"{name}.png"))
        model = view.tableView().model()
        heads = [model.headerData(c, Qt.Orientation.Horizontal) for c in range(model.columnCount())]
        rows = [" | ".join(str(model.index(r, c).data()) for c in range(model.columnCount())) for r in range(min(8, model.rowCount()))]
        notes.append(f"{name}: {model.rowCount()} rows; columns {heads}; rows: {rows}")
    step.__name__ = "table_" + name.replace("-", "_")
    return step


def nearest():
    params = {"INPUT": s.snpp, "INPUT_2": s.noaa20, "FIELDS_TO_COPY": ["date_wib", "daynight"], "DISCARD_NONMATCHING": False,
              "PREFIX": "n20_", "NEIGHBORS": 1, "MAX_DISTANCE": 375, "OUTPUT": "TEMPORARY_OUTPUT"}
    dialog = processing.createAlgorithmDialog("native:joinbynearest", params)
    dialog.setMinimumSize(1000, 760)        # resize() alone is undone by the dialog's saved geometry
    dialog.show()
    c2.settle(10)
    dialog.resize(1000, 760)
    c2.settle(10)
    labels = [w.text() for w in dialog.findChildren(QLabel) if w.isVisible() and w.text() and len(w.text()) < 100]
    combos = [c.currentText() for c in dialog.findChildren(QComboBox) if c.isVisible()]
    checks = [(c.text(), c.isChecked()) for c in dialog.findChildren(QCheckBox) if c.isVisible() and c.text()]
    notes.append(f"03-nearest: labels {labels}; combos {combos}; checks {checks}")
    dialog.grab().save(str(s.OUT / "03-nearest.png"))
    dialog.close()
    t = time.perf_counter()
    out = processing.run("native:joinbynearest", dict(params, OUTPUT="memory:"))["OUTPUT"]
    same = "\"kabupaten\" IS NOT NULL AND \"n20_date_wib\" = \"date_wib\" AND \"n20_daynight\" = \"daynight\""
    n = sum(1 for _ in out.getFeatures(QgsFeatureRequest(QgsExpression(same))))
    k = sum(1 for _ in out.getFeatures(QgsFeatureRequest(QgsExpression('"kabupaten" IS NOT NULL'))))
    notes.append(f"join by nearest ran in {time.perf_counter() - t:.1f} s: {out.featureCount()} rows, fields {out.fields().names()[-6:]}; "
                 f"in the province {k}; same WIB date and pass {n}")


def virtual():
    s.vl = QgsVectorLayer(f"?query={SQL}", "virtual_layer", "virtual")
    P.addMapLayer(s.vl)
    rows = [(f["date_wib"], f["n"]) for f in s.vl.getFeatures()]
    notes.append(f"virtual per day: valid {s.vl.isValid()}, {len(rows)} days, sum {sum(n for _, n in rows)}, top {[(str(d), n) for d, n in rows[:3]]}")
    st = processing.run("qgis:statisticsbycategories", {"INPUT": processing.run("native:extractbyexpression", {
        "INPUT": s.snpp, "EXPRESSION": '"kabupaten" IS NOT NULL', "OUTPUT": "memory:"})["OUTPUT"],
        "VALUES_FIELD_NAME": None, "CATEGORIES_FIELD_NAME": ["date_wib"], "OUTPUT": "memory:"})["OUTPUT"]
    st.setName("Statistics by category")
    P.addMapLayer(st)
    s.st = st
    c = sorted(((f["date_wib"], f["count"]) for f in st.getFeatures()), key=lambda kv: -kv[1])
    notes.append(f"statistics by categories: {st.featureCount()} rows, fields {st.fields().names()}, sum {sum(n for _, n in c)}, top {[(str(d), n) for d, n in c[:3]]}")


def write_notes():
    c2.close_tables()
    P.write(str(c2.HOME / "kalteng.qgz"))
    (s.OUT / "ch03-checks.txt").write_text("\n".join(notes).replace("\u2014", "-") + "\n", encoding="utf-8")


SHOW = ("acq_date", "acq_time", "daynight", "t_utc", "t_naive", "date_wib", "hour_wib")
if os.environ.get("SHOT_NAME", "ch03") == "ch03":
  s.run("ch03", [s.light, c2.watchdog, state, more_sensors, time_fields, write_notes,
               style, one_fire, write_notes,
               calculator("03-utc", "snpp", UTC, feature="\"daynight\" = 'N'", field="t_utc", ftype="Date & Time"),
               table("03-wib", "snpp", filter_text=WIB_ROWS, show=SHOW, size=(900, 330)),
               calculator("03-classes", "modis", CLASS, field="conf_class", ftype="Text (string)"),
               nearest, write_notes,
               virtual, table("03-days", "vl", size=(420, 330)), write_notes])
