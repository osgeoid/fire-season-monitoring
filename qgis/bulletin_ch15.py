"""Build the project of Chapter 15: bulletin.qgz with the print layout "Daily bulletin" (A4 portrait).

The layout is an atlas over the table per_day (one row per day), so every number on the page comes from the day's
row or from an expression filtered on it. The layers point at the files the daily chain (qgis/daily.py) rewrites in
its folder today/ every day; the project itself never changes.

Run with: python-qgis.bat -u qgis/bulletin_ch15.py   (FIRE_DAILY: the chain's folder)
"""
import os
import sys
import tempfile
from pathlib import Path

from qgis.PyQt.QtCore import QPointF, QRectF, Qt
from qgis.PyQt.QtGui import QColor, QFont
from qgis.core import (Qgis, QgsApplication, QgsBarChartPlot, QgsCoordinateReferenceSystem, QgsFillSymbol,
                       QgsLayoutItemAttributeTable, QgsLayoutItemChart, QgsLayoutItemLabel, QgsLayoutItemLegend,
                       QgsLayoutItemMap, QgsLayoutItemPage, QgsLayoutItemScaleBar, QgsLayoutMeasurement,
                       QgsLayoutPoint, QgsLayoutSize, QgsLayoutFrame, QgsLayoutTableColumn, QgsLegendStyle,
                       QgsMarkerSymbol, QgsPalLayerSettings, QgsPrintLayout, QgsProject, QgsRasterLayer,
                       QgsRuleBasedRenderer, QgsSingleSymbolRenderer, QgsPlot, QgsProperty, QgsTextFormat, QgsUnitTypes, QgsVectorLayer,
                       QgsVectorLayerSimpleLabeling, QgsPalettedRasterRenderer, QgsRectangle, QgsCoordinateTransform)

ROOT = Path(os.environ.get("BULLETIN_ROOT", Path(sys.argv[0]).resolve().parents[1]))
DATA = Path(os.environ.get("FIRE_DATA", ROOT / "sample-data"))
BASE = Path(os.environ.get("FIRE_DAILY", Path(tempfile.gettempdir()) / "fire-daily"))
TODAY = BASE / "today"
DAY = "attribute(@atlas_feature, 'date_wib')"

app = QgsApplication([], False)
app.initQgis()
P = QgsProject.instance()
P.setCrs(QgsCoordinateReferenceSystem("EPSG:9489"))
P.setTitle("Fire bulletin, Kalimantan Tengah")


def vec(path, layer, name):
    lyr = QgsVectorLayer(f"{path.as_posix()}|layername={layer}", name, "ogr")
    assert lyr.isValid(), path
    P.addMapLayer(lyr)
    return lyr


def fill(color, stroke, width=0.3):
    return QgsFillSymbol.createSimple({"color": color, "outline_color": stroke, "outline_width": str(width)})


# --- layers ---------------------------------------------------------------------------------------------------------
provinces = vec(DATA / "kalteng_boundaries.gpkg", "provinsi", "neighbours")
root = QgsRuleBasedRenderer.Rule(None)
root.appendChild(QgsRuleBasedRenderer.Rule(fill("#e8e8e8", "#bbbbbb", 0.2), 0, 0, "\"prov_bps\" <> '62'", "other provinces"))
root.appendChild(QgsRuleBasedRenderer.Rule(fill("#ffffff", "#444444", 0.5), 0, 0, "\"prov_bps\" = '62'", "Kalimantan Tengah"))
provinces.setRenderer(QgsRuleBasedRenderer(root))
peat = QgsRasterLayer((DATA / "kalteng_peat_cifor.tif").as_posix(), "peat")
peat.setRenderer(QgsPalettedRasterRenderer(peat.dataProvider(), 1, [
    QgsPalettedRasterRenderer.Class(1, QColor("#d9c7a3"), "peat")]))
P.addMapLayer(peat)
kab = vec(DATA / "kalteng_boundaries.gpkg", "kabupaten", "kabupaten")
kab.setRenderer(QgsSingleSymbolRenderer(fill("0,0,0,0", "#555555", 0.25)))
lab = QgsPalLayerSettings()
lab.fieldName = "kabupaten"
tf = QgsTextFormat()
tf.setFont(QFont("Arial"))
tf.setSize(6.5)
tf.setColor(QColor("#333333"))
tf.buffer().setEnabled(True)
tf.buffer().setSize(0.8)
tf.buffer().setColor(QColor(255, 255, 255, 200))
lab.setFormat(tf)
kab.setLabeling(QgsVectorLayerSimpleLabeling(lab))
kab.setLabelsEnabled(True)

events = vec(TODAY / "fire_events.gpkg", "fire_events", "fire events")
root = QgsRuleBasedRenderer.Rule(None)
r = QgsRuleBasedRenderer.Rule(fill("230,85,13,60", "#a63603", 0.35), 0, 0,
                              f'"last_day" = {DAY}', "fire events burning on the day")
root.appendChild(r)
events.setRenderer(QgsRuleBasedRenderer(root))

det = vec(TODAY / "detections.gpkg", "detections", "detections")
root = QgsRuleBasedRenderer.Rule(None)
for colour, size, expr, label in (
        ("#bdbdbd", 0.9, f'"date_wib" < {DAY} AND "date_wib" >= {DAY} - make_interval(days:=6)', "the 6 days before"),
        ("#d7191c", 1.3, f'"date_wib" = {DAY}', "detections on the day")):
    sym = QgsMarkerSymbol.createSimple({"name": "circle", "color": colour, "size": str(size), "outline_style": "no"})
    root.appendChild(QgsRuleBasedRenderer.Rule(sym, 0, 0, expr, label))
det.setRenderer(QgsRuleBasedRenderer(root))
per_day = vec(TODAY / "per_day.gpkg", "per_day", "per_day")
per_day_kab = vec(TODAY / "per_day_kab.gpkg", "per_day_kab", "per_day_kab")
on_peat = vec(TODAY / "events_on_peat.gpkg", "events_on_peat", "events_on_peat")
# draw order: neighbours, peat, kabupaten, events, detections on top
tree = P.layerTreeRoot()
for lyr in (provinces, peat, kab, events, det):
    node = tree.findLayer(lyr.id())
    clone = node.clone()
    tree.insertChildNode(0, clone)
    node.parent().removeChildNode(node)
for lyr in (per_day, per_day_kab, on_peat):
    tree.findLayer(lyr.id()).setItemVisibilityChecked(False)

# --- layout ---------------------------------------------------------------------------------------------------------
L = QgsPrintLayout(P)
L.initializeDefaults()
L.setName("Daily bulletin")
page = L.pageCollection().page(0)
page.setPageSize("A4", QgsLayoutItemPage.Orientation.Portrait)
MM = QgsUnitTypes.LayoutUnit.LayoutMillimeters


def place(item, x, y, w, h):
    L.addLayoutItem(item)
    item.attemptMove(QgsLayoutPoint(x, y, MM))
    item.attemptResize(QgsLayoutSize(w, h, MM))
    return item


def label(text, x, y, w, h, size=9, bold=False, html=False, colour="#222222", item_id=None):
    it = QgsLayoutItemLabel(L)
    it.setText(text)
    if html:
        it.setMode(QgsLayoutItemLabel.Mode.ModeHtml)
    f = QgsTextFormat()
    font = QFont("Arial")
    font.setBold(bold)
    f.setFont(font)
    f.setSize(size)
    f.setColor(QColor(colour))
    it.setTextFormat(f)
    if item_id:
        it.setId(item_id)
    return place(it, x, y, w, h)


label("Fire bulletin, Kalimantan Tengah", 10, 7, 190, 9, 17, True, item_id="title")
# the satellites are read from the day's detections: S-NPP and NOAA-20 in 2019, NOAA-20 and NOAA-21 since November 2026
SATS = ("array_to_string(array_foreach(array_sort(array_distinct(aggregate('detections', 'array_agg', \"satellite\", "
        "filter:=\"date_wib\" = attribute(@parent, 'date_wib')))), "
        "map_get(map('N', 'S-NPP', 'N20', 'NOAA-20', 'N21', 'NOAA-21'), @element)), ' and ')")
FIRST = "to_date(aggregate('per_day', 'min', \"date_wib\"))"
label(f"[% format_date(\"date_wib\", 'dddd d MMMM yyyy') %]: VIIRS detections ([% {SATS} %], 375 m) "
      f"and the fire events they form since [% format_date({FIRST}, 'd MMMM') %]", 10, 16, 190, 6, 9.5,
      colour="#555555", item_id="subtitle")

m = QgsLayoutItemMap(L)
m.setId("map")
place(m, 10, 24, 190, 128)
m.setCrs(QgsCoordinateReferenceSystem("EPSG:9489"))
ext = QgsCoordinateTransform(kab.crs(), m.crs(), P).transformBoundingBox(kab.extent())
m.zoomToExtent(QgsRectangle(ext.xMinimum() - 15000, ext.yMinimum() - 10000, ext.xMaximum() + 15000, ext.yMaximum() + 10000))
m.setFrameEnabled(True)
m.setFrameStrokeColor(QColor("#888888"))
m.setBackgroundColor(QColor("#dbe9f4"))

leg = QgsLayoutItemLegend(L)
leg.setId("legend")
leg.setLinkedMap(m)
leg.setSyncMode(Qgis.LegendSyncMode.Manual)
model = leg.model().rootGroup()
model.removeAllChildren()
for lyr in (det, events):
    model.addLayer(lyr)
leg.setTitle("")
leg.setBackgroundColor(QColor(255, 255, 255, 220))
leg.setFrameEnabled(True)
leg.setFrameStrokeColor(QColor("#888888"))
for s in (QgsLegendStyle.Style.Subgroup, QgsLegendStyle.Style.SymbolLabel):
    st = leg.style(s)
    tf = st.textFormat()
    tf.setSize(7)
    st.setTextFormat(tf)
    leg.setStyle(s, st)
place(leg, 12, 26, 50, 30)
leg.setResizeToContents(True)
leg.adjustBoxSize()

sb = QgsLayoutItemScaleBar(L)
sb.setStyle("Single Box")
sb.setLinkedMap(m)
sb.setUnits(Qgis.DistanceUnit.Kilometers)
sb.setNumberOfSegments(2)
sb.setNumberOfSegmentsLeft(0)
sb.setUnitsPerSegment(50)
sb.setUnitLabel("km")
place(sb, 150, 140, 45, 9)
sb.setBackgroundEnabled(True)
sb.setBackgroundColor(QColor(255, 255, 255, 200))

# the day in numbers: the atlas feature is the day's row of per_day; aggregate() reaches the other layers
TOP_KAB = ("array_first(aggregate('per_day_kab', 'array_agg', \"kabupaten\", "
           "filter:=\"date_wib\" = attribute(@parent, 'date_wib'), order_by:=-\"count\"))")
SEASON = "aggregate('per_day', 'sum', \"count\", filter:=\"date_wib\" <= attribute(@parent, 'date_wib'))"
BURNING = "aggregate('fire events', 'count', \"event\", filter:=\"last_day\" = attribute(@parent, 'date_wib'))"
P_ = "<p style='margin:0 0 2px 0'>"
label(
    "<div style='font-family:Arial; font-size:8.5pt; line-height:1.3; color:#222'>"
    "<p style='margin:0 0 3px 0; font-size:10.5pt'><b>The day in numbers</b></p>"
    f"{P_}<b>[% format_number(\"count\", 0) %]</b> detections, "
    "<b>[% format_number(\"sum\", 0) %]</b> of them on peat ([% round(\"mean\" * 100) %]%).</p>"
    f"{P_}Most in <b>[% {TOP_KAB} %]</b>. <b>[% {BURNING} %]</b> fire events burning on the day.</p>"
    f"{P_}<b>Since [% format_date({FIRST}, 'd MMMM') %]:</b> [% format_number({SEASON}, 0) %] detections in "
    "[% format_number(aggregate('fire events', 'count', \"event\"), 0) %] fire events, "
    "[% format_number(aggregate('events_on_peat', 'count', \"event\"), 0) %] of them mostly on peat. "
    "Busiest day: [% format_date(array_first(aggregate('per_day', 'array_agg', \"date_wib\", "
    "filter:=\"date_wib\" <= attribute(@parent, 'date_wib'), order_by:=-\"count\")), 'd MMMM') %].</p>"
    "</div>", 10, 155, 90, 30, html=True, item_id="numbers")


def text_format(size, bold=False):
    f = QgsTextFormat()
    font = QFont("Arial")
    font.setBold(bold)
    f.setFont(font)
    f.setSize(size)
    return f


def chart(item_id, x, series, filt, rect, ymax, label_every=None, days=None):
    """A bar chart on per_day, the atlas coverage layer: in an atlas export, a chart on any other layer drew
    nothing (ledger)."""
    c = QgsLayoutItemChart(L)
    c.setId(item_id)
    plot = QgsBarChartPlot()
    plot.xAxis().setType(Qgis.PlotAxisType.Interval if days else Qgis.PlotAxisType.Categorical)
    if days:
        # a category axis would print every one of the dates
        # a numeric axis, in days before the bulletin's day; its limits may use aggregate(), its series may not (ledger)
        plot.setDataDefinedProperty(QgsPlot.Property.XAxisMinimum, QgsProperty.fromExpression(days))
        plot.setXMaximum(1)
        for setter in (plot.xAxis().setGridIntervalMajor, plot.xAxis().setGridIntervalMinor, plot.xAxis().setLabelInterval):
            setter(label_every)
    plot.xAxis().setTextFormat(text_format(6.5))
    plot.yAxis().setTextFormat(text_format(6.5))
    # the value axis follows the data: its maximum and its steps are expressions on the day's numbers
    # steps of 500 on a busy day; on a quiet one, half the order of magnitude (18 detections give 20), at least 4
    top = (f"with_variable('m', max(({ymax}), 1), with_variable('s', if(@m >= 2000, 500, "
           f"max(1, 10 ^ floor(log10(@m)) / 2)), max(ceil(@m / @s) * @s, 4)))")
    for prop, expr in ((QgsPlot.Property.YAxisMaximum, top), (QgsPlot.Property.YAxisMajorInterval, f"({top}) / 4"),
                       (QgsPlot.Property.YAxisLabelInterval, f"({top}) / 4"),
                       (QgsPlot.Property.YAxisMinorInterval, f"({top}) / 4")):
        plot.setDataDefinedProperty(prop, QgsProperty.fromExpression(expr))
    for i, (_, _, colour) in enumerate(series):
        plot.setFillSymbolAt(i, fill(colour, "#555555", 0.1))
    c.setPlot(plot)
    c.setSourceLayer(per_day)
    lst = []
    for name, y, _ in series:
        sd = QgsLayoutItemChart.SeriesDetails(name)
        sd.setXExpression(x)
        sd.setYExpression(y)
        sd.setFilterExpression(filt)
        lst.append(sd)
    c.setSeriesList(lst)
    c.setSortFeatures(True)
    c.setSortExpression('"date_wib"')
    c.setSortAscending(True)
    place(c, *rect)
    return c


AT = "attribute(@atlas_feature, 'date_wib')"
label("The last two weeks: detections on peat (brown) and off peat (grey)", 104, 155, 96, 5, 8.5, True, item_id="peat_title")
chart("chart_peat", "format_date(\"date_wib\", 'd/M')",
      [("on peat", '"sum"', "#a6761d"), ("off peat", '"count" - "sum"', "#9e9e9e")],
      f'"date_wib" <= {AT} AND "date_wib" > {AT} - make_interval(days:=14)', (104, 160, 96, 46),
      f"aggregate('per_day', 'max', max(\"sum\", \"count\" - \"sum\"), filter:=\"date_wib\" <= {AT} "
      f"AND \"date_wib\" > {AT} - make_interval(days:=14))")
label(f"Detections per day since [% format_date({FIRST}, 'd MMMM') %], counted back from the day (0); "
      "-7 is a week before", 10, 208, 190, 5, 8.5, True, item_id="day_title")
# no aggregate() in a series expression: series are gathered in a background task, and with one there qgis_process
# wrote the PDF and then never exited (ledger)
chart("chart_days", f"day(\"date_wib\" - {AT})", [("detections", '"count"', "#d7191c")],
      f'"date_wib" <= {AT}', (10, 213, 190, 38),
      f"aggregate('per_day', 'max', \"count\", filter:=\"date_wib\" <= {AT})", 7,
      days=f"day({FIRST} - {AT}) - 1")


def table(item_id, layer, filt, columns, sort_expr, rows, rect):
    t = QgsLayoutItemAttributeTable.create(L)
    t.setVectorLayer(layer)
    t.setFilterFeatures(True)
    t.setFeatureFilter(filt)
    t.setMaximumNumberOfFeatures(rows)
    cols = []
    for head, expr in columns:
        col = QgsLayoutTableColumn(head)
        col.setAttribute(expr)
        cols.append(col)
    t.setColumns(cols)
    srt = QgsLayoutTableColumn()
    srt.setAttribute(sort_expr)
    srt.setSortOrder(Qt.SortOrder.DescendingOrder)
    t.setSortColumns([srt])
    t.setHeaderTextFormat(text_format(7, True))
    t.setContentTextFormat(text_format(7))
    t.setCellMargin(0.8)
    L.addMultiFrame(t)
    fr = QgsLayoutFrame(L, t)
    fr.setId(item_id)
    place(fr, *rect)
    t.addFrame(fr)
    return t


table("kab_table", per_day_kab, f'"date_wib" = {AT}',
      [("Kabupaten with the most detections on the day", '"kabupaten"'), ("Detections", '"count"'),
       ("On peat", "round(\"mean\" * 100) || '%'")], '"count"', 5, (10, 177, 90, 29))

label("The largest fire events burning on the day", 10, 253, 190, 5, 8.5, True, item_id="table_title")
table("events_table", events, f'"last_day" = {DAY}',
      [("Event", 'to_string("event")'), ("Kabupaten", '"kabupaten"'), ("Since", "format_date(\"first_day\", 'd MMMM')"),
       ("Days with detections", '"days"'), ("Detections", '"n"'),
       ("Mostly on peat", "if(aggregate('events_on_peat', 'count', \"event\", filter:=\"event\" = attribute(@parent, 'event')) > 0, 'yes', 'no')")],
      '"n"', 4, (10, 258, 190, 26))

label("Detections: NASA FIRMS, VIIRS 375 m. A detection is a hot pixel at the time of a pass, "
      "not burned area; cloud and smoke hide fires. Boundaries: BIG. Peat (beige on the map): CIFOR. Made by QGIS [% @qgis_version %] "
      "at [% format_date(now(), 'yyyy-MM-dd HH:mm') %], with no one at the keyboard.", 10, 286, 190, 8, 6.5,
      colour="#666666", item_id="footer")

atlas = L.atlas()
atlas.setEnabled(True)
atlas.setCoverageLayer(per_day)
atlas.setPageNameExpression("format_date(\"date_wib\", 'yyyy-MM-dd')")
atlas.setFilenameExpression("'bulletin_' || format_date(\"date_wib\", 'yyyy-MM-dd')")
atlas.setSortFeatures(True)
atlas.setSortExpression('"date_wib"')
# no filter here: in the window the atlas runs through every day; the daily export picks one day with
# COVERAGE_LAYER and FILTER_EXPRESSION (a filter without a coverage layer is ignored)
P.layoutManager().addLayout(L)
out = BASE / "bulletin.qgz"
assert P.write(str(out)), P.error()
print(f"wrote {out} ({out.stat().st_size:,} bytes); layers {[l.name() for l in P.mapLayers().values()]}")
