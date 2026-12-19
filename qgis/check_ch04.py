"""Measure what Chapter 4 states: the temporal controller against a count per day, kernel density, hexagons per day.

Needs the GeoPackage that qgis/check_ch03.py leaves in FIRE_WORK (default: <temp>/fire-season-monitoring), with
hotspots_snpp holding kabupaten, t_utc, date_wib and hour_wib.
Run with: python-qgis.bat -u qgis/check_ch04.py     (set TZ=UTC as well, to see that the counts do not move)
"""
import os
import sys
import tempfile
import time
from pathlib import Path

from qgis.core import (Qgis, QgsApplication, QgsCoordinateReferenceSystem, QgsDateTimeRange, QgsExpression,
                       QgsExpressionContextUtils, QgsFeatureRequest, QgsInterval, QgsProject, QgsRasterLayer,
                       QgsTemporalNavigationObject, QgsVectorLayer, QgsVectorLayerTemporalContext,
                       QgsVectorLayerTemporalProperties)
from qgis.PyQt.QtCore import QDate, QDateTime, QTime

app = QgsApplication([], False)
app.initQgis()
sys.path.append(str(Path(QgsApplication.prefixPath()) / "python" / "plugins"))
from processing.core.Processing import Processing  # noqa: E402
import processing  # noqa: E402
Processing.initialize()

WORK = Path(os.environ.get("FIRE_WORK", Path(tempfile.gettempdir()) / "fire-season-monitoring"))
GPKG = (WORK / "kalteng.gpkg").as_posix()
OUT = WORK / "ch04"
OUT.mkdir(exist_ok=True)
P = QgsProject.instance()
P.setCrs(QgsCoordinateReferenceSystem("EPSG:9489"))
QgsExpressionContextUtils.setProjectVariable(P, "season_start", "2019-07-01")
QgsExpressionContextUtils.setProjectVariable(P, "season_end", "2019-11-30")
print("computer time zone offset, s:", QDateTime.currentDateTime().offsetFromUtc())


def layer(name):
    lay = QgsVectorLayer(f"{GPKG}|layername={name}", name, "ogr")
    assert lay.isValid(), name
    P.addMapLayer(lay)
    return lay


def count(lay, expr):
    return sum(1 for _ in lay.getFeatures(QgsFeatureRequest(QgsExpression(expr)).setNoAttributes()
                                         .setFlags(QgsFeatureRequest.Flag.NoGeometry)))


snpp = layer("hotspots_snpp")
KAL = '"kabupaten" IS NOT NULL'
SEASON = f'{KAL} AND "date_wib" >= to_date(@season_start) AND "date_wib" <= to_date(@season_end)'

# --- 1. temporal properties and the controller ------------------------------------------------------------------
tp = snpp.temporalProperties()
tp.setIsActive(True)
tp.setMode(Qgis.VectorTemporalMode.FeatureDateTimeInstantFromField)
tp.setStartField("date_wib")
tp.setFixedDuration(1)
tp.setDurationUnits(Qgis.TemporalUnit.Days)
snpp.updateExtents()
te = tp.allTemporalRanges(snpp) if hasattr(tp, "allTemporalRanges") else []
print("layer temporal ranges (first, last):", [(r.begin().toString("yyyy-MM-dd hh:mm t"), r.end().toString("yyyy-MM-dd hh:mm t")) for r in te[:1] + te[-1:]], len(te))

nav = QgsTemporalNavigationObject()
start = QDateTime(QDate(2019, 7, 1), QTime(0, 0))
end = QDateTime(QDate(2019, 12, 1), QTime(0, 0))
nav.setTemporalExtents(QgsDateTimeRange(start, end))
nav.setFrameDuration(QgsInterval(1, Qgis.TemporalUnit.Days))
nav.setNavigationMode(Qgis.TemporalNavigationMode.Animated)
print("frames from 2019-07-01 00:00 to 2019-12-01 00:00, 1 day:", nav.totalFrameCount())
ctx = QgsVectorLayerTemporalContext()
ctx.setLayer(snpp)
mem = processing.run("native:extractbyexpression", {"INPUT": snpp, "EXPRESSION": KAL, "OUTPUT": "memory:"})["OUTPUT"]
print("province points copied to memory:", mem.featureCount())
by_day = {}
for f in snpp.getFeatures(QgsFeatureRequest(QgsExpression(KAL))):
    d = f["date_wib"].toString("yyyy-MM-dd")
    by_day[d] = by_day.get(d, 0) + 1
diff, total, shown = [], 0, {}
for i in range(nav.totalFrameCount()):
    r = nav.dateTimeRangeForFrameNumber(i)
    flt = tp.createFilterString(ctx, r)
    n = count(mem, flt)
    d = r.begin().date().toString("yyyy-MM-dd")
    shown[d] = n
    total += n
    if n != by_day.get(d, 0):
        diff.append((d, n, by_day.get(d, 0)))
    if i in (0, 75):
        print(f"frame {i}: {r.begin().toString('yyyy-MM-dd hh:mm')} to {r.end().toString('yyyy-MM-dd hh:mm')}, "
              f"includeBeginning {r.includeBeginning()} includeEnd {r.includeEnd()}; filter: {flt}")
print("sum over frames:", total, "; season by filter:", count(snpp, SEASON), "; days that differ:", diff[:5], len(diff))
print("frame of 2019-09-14:", shown.get("2019-09-14"), "; busiest frames:", sorted(shown.items(), key=lambda kv: -kv[1])[:3])
months = {}
for d, n in shown.items():
    months[d[:7]] = months.get(d[:7], 0) + n
print("per month from the frames:", months)

# accumulate mode: the frame shows everything from the start of the range to the end of the frame
tp.setAccumulateFeatures(True)
r = nav.dateTimeRangeForFrameNumber(75)
acc = count(mem, tp.createFilterString(ctx, r))
print("  accumulate filter:", tp.createFilterString(ctx, r))
print(f"accumulate, frame 75 ({r.begin().toString('yyyy-MM-dd')}):", acc, "; by filter up to that day:",
      count(snpp, f"{KAL} AND \"date_wib\" <= to_date('{r.begin().toString('yyyy-MM-dd')}')"))
tp.setAccumulateFeatures(False)

# --- 2. kernel density ------------------------------------------------------------------------------------------
season = processing.run("native:extractbyexpression", {"INPUT": snpp, "EXPRESSION": SEASON, "OUTPUT": "memory:"})["OUTPUT"]
print("season points in the province:", season.featureCount())
# can the season filter with project variables be a provider filter (Query Builder) on the GeoPackage?
probe = layer("hotspots_snpp")
for flt in (SEASON, KAL + " AND \"date_wib\" >= '2019-07-01' AND \"date_wib\" <= '2019-11-30'"):
    ok = probe.setSubsetString(flt)
    print(f"provider filter accepted {ok}; features read {sum(1 for _ in probe.getFeatures())}: {flt}")
probe.setSubsetString("")
import numpy as np  # noqa: E402
from osgeo import gdal  # noqa: E402
for scaling in (0, 1):
    for radius, pixel in ((5000, 500), (10000, 500), (5000, 250)):
        path = OUT / f"kde_{scaling}_{radius}_{pixel}.tif"
        t = time.perf_counter()
        processing.run("native:heatmapkerneldensityestimation", {"INPUT": season, "RADIUS": radius, "PIXEL_SIZE": pixel,
                                                                 "KERNEL": 0, "OUTPUT_VALUE": scaling, "OUTPUT": str(path)})
        dt = time.perf_counter() - t
        ds = gdal.Open(str(path))
        a = ds.GetRasterBand(1).ReadAsArray().astype("float64")
        nod = ds.GetRasterBand(1).GetNoDataValue()
        if nod is not None:
            a[a == nod] = 0
        gt = ds.GetGeoTransform()
        cell = abs(gt[1] * gt[5])
        print(f"KDE {'scaled' if scaling else 'raw'} radius {radius} m pixel {pixel} m: {ds.RasterXSize} x {ds.RasterYSize} cells, "
              f"{dt:.1f} s; max {a.max():.6g} (x 1e6: {a.max() * 1e6:.1f}); sum {a.sum():.6g}; sum x cell area {a.sum() * cell:.1f}; "
              f"cells above 0: {(a > 0).mean():.1%}; n x pi r2 / 3 = {season.featureCount() * 3.141592653589793 * radius ** 2 / 3:.1f}")
        ds = None

# --- 3. hexagons --------------------------------------------------------------------------------------------------
kab = layer("kabupaten")
ext = kab.extent()
for spacing in (5000, 10000):
    t = time.perf_counter()
    grid = processing.run("native:creategrid", {"TYPE": 4, "EXTENT": ext, "HSPACING": spacing, "VSPACING": spacing,
                                                "CRS": "EPSG:9489", "OUTPUT": "memory:"})["OUTPUT"]
    g = next(grid.getFeatures())
    print(f"hexagons {spacing} m: {grid.featureCount()} over the extent, {time.perf_counter() - t:.1f} s; one has area "
          f"{g.geometry().area() / 1e6:.3f} km2, width {g.geometry().boundingBox().width():.0f} m, height "
          f"{g.geometry().boundingBox().height():.0f} m; fields {grid.fields().names()}")
    t = time.perf_counter()
    inprov = processing.run("native:extractbylocation", {"INPUT": grid, "PREDICATE": [0], "INTERSECT": kab,
                                                         "OUTPUT": "memory:"})["OUTPUT"]
    print(f"  touching the province (extract by location, intersect): {inprov.featureCount()} ({time.perf_counter() - t:.1f} s)")
    t = time.perf_counter()
    j = processing.run("native:joinattributesbylocation", {"INPUT": season, "PREDICATE": [5], "JOIN": inprov,
                                                            "JOIN_FIELDS": ["id"], "METHOD": 1, "PREFIX": "hex_",
                                                            "DISCARD_NONMATCHING": False, "OUTPUT": "memory:"})["OUTPUT"]
    nohex = count(j, '"hex_id" IS NULL')
    print(f"  points given a hexagon: {j.featureCount() - nohex} of {j.featureCount()} ({time.perf_counter() - t:.1f} s)")
    if spacing == 5000:
        t = time.perf_counter()
        st = processing.run("qgis:statisticsbycategories", {"INPUT": j, "VALUES_FIELD_NAME": None,
                                                             "CATEGORIES_FIELD_NAME": ["hex_id", "date_wib"], "OUTPUT": "memory:"})["OUTPUT"]
        print(f"  statistics by categories (hex_id, date_wib): {st.featureCount()} rows, fields {st.fields().names()}, "
              f"sum {sum(f['count'] for f in st.getFeatures())}, {time.perf_counter() - t:.1f} s")
        t = time.perf_counter()
        hd = processing.run("native:joinattributestable", {"INPUT": inprov, "FIELD": "id", "INPUT_2": st, "FIELD_2": "hex_id",
                                                            "FIELDS_TO_COPY": ["date_wib", "count"], "METHOD": 0,
                                                            "DISCARD_NONMATCHING": True, "PREFIX": "", "OUTPUT": "memory:"})["OUTPUT"]
        rows = [(f["id"], f["date_wib"], f["count"]) for f in hd.getFeatures()]
        print(f"  join attributes by field value, one-to-many: {hd.featureCount()} hexagon-days, {time.perf_counter() - t:.1f} s; "
              f"fields {hd.fields().names()}; sum {sum(r[2] for r in rows)}; type of date_wib {hd.fields().field('date_wib').typeName()}")
        top = max(rows, key=lambda r: r[2])
        print(f"  busiest hexagon-day: hexagon {top[0]} on {top[1].toString('yyyy-MM-dd')} with {top[2]}")
        hexes = {}
        for r in rows:
            hexes[r[0]] = hexes.get(r[0], 0) + r[2]
        print(f"  hexagons with any detection in the season: {len(hexes)} of {inprov.featureCount()}; busiest season total {max(hexes.values())}")
        d14 = [r for r in rows if r[1].toString("yyyy-MM-dd") == "2019-09-14"]
        print(f"  on 2019-09-14: {len(d14)} hexagons, sum {sum(r[2] for r in d14)}, most {max(r[2] for r in d14)}")
