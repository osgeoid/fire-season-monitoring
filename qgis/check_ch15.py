"""Measure what Chapter 15 says about the daily bulletin: the PDF of 14 September 2019 against numbers made by hand.

The hand-made numbers do not use the chain: they count the detections of Chapter 3 (hotspots_snpp and hotspots_noaa20
in FIRE_WORK/kalteng.gpkg) with Python's Counter and sample the peat map at each detection. The events are read from
the chain's own fire_events, so the table is checked against its source, not recomputed.

Plain Python with PyQGIS: python-qgis.bat -u qgis/check_ch15.py. Needs FIRE_WORK and FIRE_DAILY (after daily.py
--day 2019-09-14).
"""
import json
import os
import re
import subprocess
import time
import sys
import tempfile
from collections import Counter
from pathlib import Path

from pypdf import PdfReader  # in the Python of OSGeo4W
from qgis.core import (QgsApplication, QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsFeatureRequest,
                       QgsProject, QgsRasterLayer, QgsVectorLayer)

app = QgsApplication([], False)
app.initQgis()
ROOT = Path(sys.argv[0]).resolve().parent.parent
WORK = Path(os.environ.get("FIRE_WORK", Path(tempfile.gettempdir()) / "fire-season-monitoring"))
DAILY = Path(os.environ["FIRE_DAILY"])
DAY = "2019-09-14"
pdf_path = DAILY / "bulletins" / f"bulletin_{DAY}.pdf"

# --- the PDF ----------------------------------------------------------------------------------------------------------
doc = PdfReader(pdf_path)
page = doc.pages[0]
text = page.extract_text()
w, h = float(page.mediabox.width), float(page.mediabox.height)
print(f"{pdf_path.name}: {pdf_path.stat().st_size:,} bytes, {len(doc.pages)} page(s), {w:.1f} x {h:.1f} pt "
      f"({w / 72 * 25.4:.0f} x {h / 72 * 25.4:.0f} mm), {len(page.images)} image(s), {len(text.split())} words of text")
print("text of the page, lines:")
for line in text.splitlines():
    print("  | " + line)

# --- by hand ----------------------------------------------------------------------------------------------------------
gpkg = (WORK / "kalteng.gpkg").as_posix()
peat = QgsRasterLayer(str(ROOT / "sample-data" / "kalteng_peat_cifor.tif"), "peat")
rows = []
for name in ("hotspots_snpp", "hotspots_noaa20"):
    lyr = QgsVectorLayer(f"{gpkg}|layername={name}", name, "ogr")
    tr = QgsCoordinateTransform(lyr.crs(), peat.crs(), QgsProject.instance())
    req = QgsFeatureRequest().setFilterExpression(
        "\"kabupaten\" IS NOT NULL AND \"date_wib\" >= to_date('2019-07-01') AND \"date_wib\" <= to_date('2019-09-14')")
    for f in lyr.getFeatures(req):
        pt = tr.transform(f.geometry().asPoint())
        v, ok = peat.dataProvider().sample(pt, 1)
        rows.append((f["date_wib"].toString("yyyy-MM-dd"), f["kabupaten"], ok and v == 1))
per_day = Counter(r[0] for r in rows)
peat_day = Counter(r[0] for r in rows if r[2])
day_rows = [r for r in rows if r[0] == DAY]
kab = Counter(r[1] for r in day_rows)
kab_peat = Counter(r[1] for r in day_rows if r[2])
print(f"\nby hand, {DAY}: {len(day_rows):,} detections, {peat_day[DAY]:,} on peat "
      f"({round(100 * peat_day[DAY] / len(day_rows))}%)")
print("  top kabupaten: " + ", ".join(f"{k} {n:,} ({round(100 * kab_peat[k] / n)}% on peat)" for k, n in kab.most_common(5)))
print(f"  season 1 July to {DAY}: {len(rows):,} detections on {len(per_day)} days; busiest {per_day.most_common(1)}")
print("  last two weeks, on peat / off peat: " + "; ".join(
    f"{d[8:]}/{d[5:7]} {peat_day[d]}/{per_day[d] - peat_day[d]}" for d in sorted(per_day) if d >= "2019-09-01"))

ev = QgsVectorLayer(str(DAILY / "today" / "fire_events.gpkg"), "ev", "ogr")
on = {f["event"] for f in QgsVectorLayer(str(DAILY / "today" / "events_on_peat.gpkg"), "on", "ogr").getFeatures()}
burning = sorted((f for f in ev.getFeatures() if f["last_day"].toString("yyyy-MM-dd") == DAY), key=lambda f: -f["n"])
print(f"  fire events {ev.featureCount():,}, {len(on)} mostly on peat; {len(burning)} with detections on {DAY}; largest:")
for f in burning[:4]:
    print(f"    {f['event']} {f['kabupaten']} since {f['first_day'].toString('d MMMM')}, {f['days']} days, {f['n']:,} "
          f"detections, on peat {'yes' if f['event'] in on else 'no'}")

# --- the PDF against the hand ---------------------------------------------------------------------------------------
flat = re.sub(r"\s+([.,%)])", r"\1", " ".join(text.split()))   # pypdf breaks lines around bold words
checks = [
    (f"{len(day_rows):,} detections, {peat_day[DAY]:,} of them on peat ({round(100 * peat_day[DAY] / len(day_rows))}%)",
     "detections and peat of the day"),
    (f"Most in {kab.most_common(1)[0][0]}.", "top kabupaten"),
    (f"{len(burning)} fire events burning on the day", "events burning"),
    (f"{len(rows):,} detections in {ev.featureCount():,} fire events, {len(on)} of them mostly on peat", "season"),
    (f"Busiest day: {int(per_day.most_common(1)[0][0][8:])} September", "busiest day"),
]
for k, n in kab.most_common(4):
    checks.append((f"{k} {n:,} {round(100 * kab_peat[k] / n)}%", f"kabupaten table row {k}"))
for f in burning[:4]:
    checks.append((f"{f['event']} {f['kabupaten']} {f['first_day'].toString('d MMMM')} {f['days']} {f['n']:,} "
                   f"{'yes' if f['event'] in on else 'no'}", f"events table row {f['event']}"))
print()
for want, what in checks:
    print(f"  {what}: {'found' if want in flat else 'NOT FOUND'} in the PDF: {want!r}")

# --- text as text: TEXT_FORMAT of the export ---------------------------------------------------------------------
QP = os.environ.get("QGIS_PROCESS", r"C:\Users\benny\AppData\Local\Programs\OSGeo4W\bin\qgis_process-qgis.bat")
for fmt in (None, 0, 1):
    out = DAILY / "bulletins" / f"text_format_{fmt}.pdf"
    inputs = {"LAYOUT": "Daily bulletin", "COVERAGE_LAYER": "per_day", "FILTER_EXPRESSION": f"\"date_wib\" = to_date('{DAY}')",
              "DPI": 100, "OUTPUT": out.as_posix()}
    if fmt is not None:
        inputs["TEXT_FORMAT"] = fmt
    p = subprocess.run([QP, "run", "native:atlaslayouttopdf", "-"], capture_output=True, text=True,
                       input=json.dumps({"project_path": (DAILY / "bulletin.qgz").as_posix(), "inputs": inputs}))
    words = PdfReader(out).pages[0].extract_text().split() if out.exists() else []
    print(f"TEXT_FORMAT {fmt if fmt is not None else '(not given)'}: exit {p.returncode}, {out.stat().st_size:,} bytes, "
          f"{len(words)} words of text, '11,910' found {'11,910' in words}")

# --- charts in an atlas export: the coverage layer and other layers ----------------------------------------------
from qgis.core import (Qgis, QgsBarChartPlot, QgsFillSymbol, QgsLayoutExporter, QgsLayoutItemChart,  # noqa: E402
                       QgsLayoutItemPage, QgsLayoutPoint, QgsLayoutSize, QgsPrintLayout, QgsUnitTypes)
from qgis.PyQt.QtGui import QColor, QImage  # noqa: E402

P = QgsProject.instance()
assert P.read(str(DAILY / "bulletin.qgz"))
MM = QgsUnitTypes.LayoutUnit.LayoutMillimeters
AT = "attribute(@atlas_feature, 'date_wib')"
cases = [("per_day_kab", '"kabupaten"', ""), ("per_day_kab", '"kabupaten"', "\"date_wib\" = to_date('2019-09-14')"),
         ("per_day_kab", '"kabupaten"', f'"date_wib" = {AT}'),
         ("per_day", "format_date(\"date_wib\", 'd/M')", "\"date_wib\" >= to_date('2019-09-01')"),
         ("per_day", "format_date(\"date_wib\", 'd/M')", f'"date_wib" > {AT} - make_interval(days:=14)')]


def chart_layout(atlas):
    lay = QgsPrintLayout(P)
    lay.initializeDefaults()
    lay.pageCollection().page(0).setPageSize("A4", QgsLayoutItemPage.Orientation.Landscape)
    for i, (src, x, filt) in enumerate(cases):
        c = QgsLayoutItemChart(lay)
        plot = QgsBarChartPlot()
        plot.xAxis().setType(Qgis.PlotAxisType.Categorical)
        plot.setYMaximum(12000)
        plot.setFillSymbolAt(0, QgsFillSymbol.createSimple({"color": "255,0,0", "outline_style": "no"}))
        c.setPlot(plot)
        c.setSourceLayer(P.mapLayersByName(src)[0])
        sd = QgsLayoutItemChart.SeriesDetails("n")
        sd.setXExpression(x)
        sd.setYExpression('"count"')
        sd.setFilterExpression(filt)
        c.setSeriesList([sd])
        lay.addLayoutItem(c)
        c.attemptMove(QgsLayoutPoint(5 + i * 58, 20, MM))
        c.attemptResize(QgsLayoutSize(55, 80, MM))
    if atlas:
        a = lay.atlas()
        a.setEnabled(True)
        a.setCoverageLayer(P.mapLayersByName("per_day")[0])
        a.setFilterFeatures(True)
        a.setFilterExpression("\"date_wib\" = to_date('2019-09-14')")
        a.setFilenameExpression("'charts_atlas'")
    return lay


def red_per_chart(path):
    img = QImage(str(path))
    counts = []
    for i in range(len(cases)):
        x0 = int((5 + i * 58) / 297 * img.width())
        x1 = int((5 + i * 58 + 55) / 297 * img.width())
        counts.append(sum(1 for x in range(x0, x1, 2) for y in range(0, img.height(), 2)
                          if QColor(img.pixel(x, y)).red() > 200 and QColor(img.pixel(x, y)).green() < 60))
    return counts


st = QgsLayoutExporter.ImageExportSettings()
st.dpi = 60
plain = chart_layout(False)
ex = QgsLayoutExporter(plain)
print(f"\ncharts in a plain export: {ex.exportToImage(str(DAILY / 'bulletins' / 'charts_plain.png'), st)}")
counts_plain = red_per_chart(DAILY / "bulletins" / "charts_plain.png")
with_atlas = chart_layout(True)        # kept in a name: a layout nobody holds is deleted at once
res = QgsLayoutExporter.exportToImage(with_atlas.atlas(), str(DAILY / "bulletins" / "charts.png"), "png", st)
counts_atlas = red_per_chart(DAILY / "bulletins" / "charts_atlas.png")
print(f"charts in an atlas export over per_day: {res[0]}")
for (src, x, filt), a, b in zip(cases, counts_plain, counts_atlas):
    print(f"  {src}, filter {filt or '(none)'}: red pixels {a} plain, {b} in the atlas")

# --- aggregate() in a series expression: does qgis_process end? ---------------------------------------------------
from qgis.PyQt.QtCore import QCoreApplication  # noqa: E402,F401

L = P.layoutManager().layoutByName("Daily bulletin")
chart = L.itemById("chart_days")
sl = chart.seriesList()
sl[0].setXExpression("day(\"date_wib\" - to_date(aggregate('per_day', 'min', \"date_wib\")))")
chart.setSeriesList(sl)
P.write(str(DAILY / "bulletin_aggregate_in_series.qgz"))
for name in ("bulletin.qgz", "bulletin_aggregate_in_series.qgz"):
    out = DAILY / "bulletins" / f"ended_{name}.pdf"
    if out.exists():
        out.unlink()
    t = time.perf_counter()
    p = subprocess.Popen([QP, "run", "native:atlaslayouttopdf", "-"], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, text=True)
    p.stdin.write(json.dumps({"project_path": (DAILY / name).as_posix(), "inputs": {
        "LAYOUT": "Daily bulletin", "COVERAGE_LAYER": "per_day", "FILTER_EXPRESSION": f"\"date_wib\" = to_date('{DAY}')",
        "DPI": 100, "TEXT_FORMAT": 1, "OUTPUT": out.as_posix()}}))
    p.stdin.close()
    try:
        p.wait(timeout=150)
        ended = f"ended with exit code {p.returncode} after {time.perf_counter() - t:.1f} s"
    except subprocess.TimeoutExpired:
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True)
        ended = "had not ended after 150 s: stopped"
    print(f"{name}: qgis_process {ended}; PDF written {out.exists()}")
