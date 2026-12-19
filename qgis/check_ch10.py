"""Measure what Chapter 10 says about the ERA5 wind and rain opened as mesh layers in QGIS 4.4.

1. The two netCDF files as mesh layers: vertices, faces, dataset groups, times, value ranges.
2. A mesh value at a point against the netCDF read with GDAL: at a grid node, and between nodes.
3. Wind over Kalimantan Tengah: mean speed, the direction the wind blows to, by month.
4. Rain by dasarian (days 1-10, 11-20, 21 to the end of the month) at each kabupaten's point on surface, and the start
   of the rainy season by BMKG's rule (three dasarian in a row of 50 mm or more, dated to the first of them).
5. The Mesh Calculator: a dasarian sum with sum_aggr against numpy; Export time series values from points.

Run with: python-qgis.bat -u qgis/check_ch10.py
"""
import csv
import datetime as dt
import math
import os
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
from osgeo import gdal
from qgis.core import (QgsApplication, QgsMeshCalculator, QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsMeshDatasetIndex,
                       QgsMeshLayer, QgsPointXY, QgsProject, QgsRectangle, QgsVectorLayer)

gdal.UseExceptions()
app = QgsApplication([], False)
app.initQgis()
sys.path.append(str(Path(QgsApplication.prefixPath()) / "python" / "plugins"))
from processing.core.Processing import Processing  # noqa: E402
import processing  # noqa: E402

Processing.initialize()
ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "sample-data"
WORK = Path(os.environ.get("FIRE_WORK", Path(tempfile.gettempdir()) / "fire-season-monitoring"))
OUT = WORK / "ch10"
OUT.mkdir(parents=True, exist_ok=True)
WIND, RAIN = DATA / "kalteng_era5_wind_2019.nc", DATA / "kalteng_era5_rain_2019.nc"
T0 = dt.datetime(1900, 1, 1)

# --- 1. The mesh layers ---------------------------------------------------------------------------------------------
mesh = {}
for path in (WIND, RAIN):
    m = QgsMeshLayer(str(path), path.stem, "mdal")
    m.updateTriangularMesh(QgsCoordinateTransform())      # a drawn layer has it; headless, values at points need it
    mesh[path] = m
    dp = m.dataProvider()
    tr = m.temporalProperties().timeExtent()
    print(f"{path.name}: valid {m.isValid()}, {m.crs().authid()}, extent {m.extent().toString(2)}; "
          f"{dp.vertexCount()} vertices, {dp.faceCount()} faces")
    for g in range(dp.datasetGroupCount()):
        md = dp.datasetGroupMetadata(g)
        print(f"  group {g} '{md.name()}': vector {md.isVector()}, data on vertices {md.dataType() == md.DataType.DataOnVertices}, "
              f"{dp.datasetCount(g)} datasets, min {md.minimum():.4f}, max {md.maximum():.4f}")
    print(f"  time extent {tr.begin().toString('yyyy-MM-dd hh:mm')} to {tr.end().toString('yyyy-MM-dd hh:mm')} UTC")

# netCDF read with GDAL (numpy), for the comparisons
def nc(path, var):
    ds = gdal.Open(f'NETCDF:"{path}":{var}')
    a = ds.ReadAsArray().astype(np.float64)
    b = ds.GetRasterBand(1)
    sc, of = b.GetScale() or 1.0, b.GetOffset() or 0.0
    gt = ds.GetGeoTransform()
    md = ds.GetMetadata()
    return a * sc + of, gt, md

u, gt, md = nc(WIND, "u10")
v, _, _ = nc(WIND, "v10")
tp, gtr, _ = nc(RAIN, "tp")
print(f"GDAL: u10 {u.shape}, geotransform {gt}; tp {tp.shape}")
# GDAL rows run north to south from the geotransform; node (row, col) sits at the cell centre
lon = gt[0] + gt[1] * (np.arange(u.shape[2]) + 0.5)
lat = gt[3] + gt[5] * (np.arange(u.shape[1]) + 0.5)
print(f"  node longitudes {lon[0]:.2f} to {lon[-1]:.2f}, latitudes {lat[0]:.2f} to {lat[-1]:.2f}")

# --- 2. A value at a point ------------------------------------------------------------------------------------------
W = mesh[WIND]
wdp = W.dataProvider()
def mesh_speed(pt, i):
    val = W.datasetValue(QgsMeshDatasetIndex(0, i), pt, 0.0)
    return val.x(), val.y(), val.scalar()

def node(lo, la):
    return int(round((la - lat[0]) / gt[5])), int(round((lo - lon[0]) / gt[1]))

for name, (lo, la) in {"node 114.00 E, 2.25 S": (114.0, -2.25)}.items():
    r, c = node(lo, la)
    diffs = []
    for i in range(0, u.shape[0], 1):
        x, y, s = mesh_speed(QgsPointXY(lo, la), i)
        diffs.append(max(abs(x - u[i, r, c]), abs(y - v[i, r, c])))
    print(f"mesh against GDAL at {name}: all {u.shape[0]} times, max |difference| of u and v {max(diffs):.2e}")
    i = 300
    x, y, s = mesh_speed(QgsPointXY(lo, la), i)
    print(f"  time {i} ({(T0 + dt.timedelta(hours=wdp.datasetMetadata(QgsMeshDatasetIndex(0, i)).time())):%Y-%m-%d %H:%M}): "
          f"mesh u {x:.4f} v {y:.4f} speed {s:.4f}; GDAL u {u[i, r, c]:.4f} v {v[i, r, c]:.4f}")

# between nodes: Palangkaraya's kabupaten point on surface is computed below; use a point at the middle of a face
lo, la = 114.125, -2.125
r0, c0 = node(114.0, -2.0)
i = 300
x, y, s = mesh_speed(QgsPointXY(lo, la), i)
corners = [u[i, r0 + dr, c0 + dc] for dr in (0, 1) for dc in (0, 1)]
print(f"middle of a face (114.125 E, 2.125 S), time {i}: mesh u {x:.4f}; mean of the 4 corner nodes {np.mean(corners):.4f}; "
      f"corners {[round(float(k), 4) for k in corners]}")
for fx, fy in ((0.25, 0.25), (0.75, 0.25), (0.25, 0.75), (0.75, 0.75)):
    plo, pla = 114.0 + 0.25 * fx, -2.0 - 0.25 * fy
    xm, _, _ = mesh_speed(QgsPointXY(plo, pla), i)
    a, b_, c_, d_ = u[i, r0, c0], u[i, r0, c0 + 1], u[i, r0 + 1, c0], u[i, r0 + 1, c0 + 1]
    bil = a * (1 - fx) * (1 - fy) + b_ * fx * (1 - fy) + c_ * (1 - fx) * fy + d_ * fx * fy
    print(f"  at {plo:.4f} E {pla:.4f}: mesh {xm:.4f}, bilinear {bil:.4f}")

# --- 3. Wind over the province ----------------------------------------------------------------------------------------
kab = QgsVectorLayer(str(DATA / "kalteng_boundaries.gpkg") + "|layername=kabupaten", "kabupaten", "ogr")
print(f"kabupaten layer: {kab.featureCount()} features, {kab.crs().authid()}")
to4326 = QgsCoordinateTransform(kab.crs(), QgsCoordinateReferenceSystem("EPSG:4326"), QgsProject.instance())
from qgis.core import QgsGeometry  # noqa: E402
prov = QgsGeometry.unaryUnion([f.geometry() for f in kab.getFeatures()])
prov.transform(to4326)
inside = np.zeros(u.shape[1:], bool)
for rr in range(u.shape[1]):
    for cc in range(u.shape[2]):
        inside[rr, cc] = prov.contains(QgsGeometry.fromPointXY(QgsPointXY(lon[cc], lat[rr])))
print(f"nodes inside the province: {inside.sum()} of {inside.size}")
times = [T0 + dt.timedelta(hours=wdp.datasetMetadata(QgsMeshDatasetIndex(0, i)).time()) for i in range(u.shape[0])]
spd = np.hypot(u, v)
print(f"speed over the province nodes, all times: mean {spd[:, inside].mean():.2f}, median {np.median(spd[:, inside]):.2f}, "
      f"p95 {np.percentile(spd[:, inside], 95):.2f}, max {spd[:, inside].max():.2f} m/s")
def toward(uu, vv):
    return (math.degrees(math.atan2(uu, vv)) + 360) % 360
for month in (7, 8, 9, 10, 11):
    sel = [i for i, t in enumerate(times) if t.month == month]
    mu, mv = u[sel][:, inside].mean(), v[sel][:, inside].mean()
    ms = spd[sel][:, inside].mean()
    dirs = np.degrees(np.arctan2(u[sel][:, inside], v[sel][:, inside])) % 360
    sector = ((dirs + 22.5) // 45 % 8).astype(int)
    names = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
    share = np.bincount(sector.ravel(), minlength=8) / sector.size
    top = np.argsort(share)[::-1][:2]
    print(f"  month {month}: mean vector u {mu:.2f} v {mv:.2f}, blowing toward {toward(mu, mv):.0f} deg, mean speed {ms:.2f} m/s; "
          f"steadiness |mean vector| / mean speed {math.hypot(mu, mv) / ms:.2f}; most common toward "
          f"{names[top[0]]} {share[top[0]]:.0%}, {names[top[1]]} {share[top[1]]:.0%}")
for hour in (0, 6, 12, 18):
    sel = [i for i, t in enumerate(times) if t.hour == hour and t.month in (8, 9, 10)]
    print(f"  Aug-Oct at {hour:02d} UTC ({(hour + 7) % 24:02d} WIB): mean speed {spd[sel][:, inside].mean():.2f} m/s, "
          f"toward {toward(u[sel][:, inside].mean(), v[sel][:, inside].mean()):.0f} deg")

# --- 4. Rain by dasarian ----------------------------------------------------------------------------------------------
R = mesh[RAIN]
rdp = R.dataProvider()
days = [T0 + dt.timedelta(hours=rdp.datasetMetadata(QgsMeshDatasetIndex(0, i)).time()) for i in range(tp.shape[0])]
print(f"rain days {days[0]:%Y-%m-%d} to {days[-1]:%Y-%m-%d}, {len(days)}")
def dasarian(d):
    return (d.month, 1 if d.day <= 10 else 2 if d.day <= 20 else 3)
keys = sorted(set(dasarian(d) for d in days))
idx = {k: [i for i, d in enumerate(days) if dasarian(d) == k] for k in keys}
D = np.stack([tp[idx[k]].sum(axis=0) for k in keys])            # dasarian x rows x cols
prov_mean = [D[j][inside].mean() for j in range(len(keys))]
print("province mean rain per dasarian (mm): " + ", ".join(f"{m:02d}-{k}: {x:.1f}" for (m, k), x in zip(keys, prov_mean)))
print(f"province mean rain July to November: {tp[:, inside].sum(axis=0).mean():.0f} mm; by month " +
      ", ".join(f"{mo}: {tp[[i for i, d in enumerate(days) if d.month == mo]][:, inside].sum(axis=0).mean():.0f}" for mo in range(7, 12)))
def onset(series):
    for j in range(len(series) - 2):
        if all(series[j + k] >= 50 for k in range(3)):
            return j
    return None
def label(j):
    m, k = keys[j]
    return f"{['', '', '', '', '', '', '', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov'][m]} {['', 'I', 'II', 'III'][k]}"
j = onset(prov_mean)
print(f"BMKG rule on the province mean: rainy season starts {label(j) if j is not None else 'not within the data'}")
first_dry = [j for j in range(len(keys)) if prov_mean[j] < 50]
print(f"  province mean below 50 mm from the first dasarian: {prov_mean[0] < 50} (Jul I {prov_mean[0]:.1f} mm)")
on = np.full(u.shape[1:], -1)
for rr in range(u.shape[1]):
    for cc in range(u.shape[2]):
        if inside[rr, cc]:
            o = onset(D[:, rr, cc])
            on[rr, cc] = -2 if o is None else o
vals, cnt = np.unique(on[inside], return_counts=True)
print("onset per province node: " + ", ".join(f"{label(x) if x >= 0 else 'none by 30 Nov'}: {n}" for x, n in zip(vals, cnt)))
started_jul = [(rr, cc) for rr in range(u.shape[1]) for cc in range(u.shape[2]) if inside[rr, cc] and on[rr, cc] == 0]
print(f"  nodes wet already in Jul I (onset at the first dasarian, so before the data starts): {len(started_jul)}")
# per kabupaten point on surface, read from the mesh
pts = []
for f in kab.getFeatures():
    g = f.geometry().pointOnSurface()
    g.transform(to4326)
    pts.append((f["kabupaten"], g.asPoint()))
print("per kabupaten (point on surface; rain read from the mesh):")
for name, p in sorted(pts, key=lambda t: t[0]):
    daily = [R.datasetValue(QgsMeshDatasetIndex(0, i), p, 0.0).scalar() for i in range(len(days))]
    das = [sum(daily[i] for i in idx[k]) for k in keys]
    o = onset(das)
    print(f"  {name}: {p.x():.3f} E {p.y():.3f}; Jul-Nov {sum(daily):.0f} mm; driest dasarian {label(int(np.argmin(das)))} "
          f"{min(das):.1f} mm; dasarian < 50 mm: {sum(x < 50 for x in das)}; onset {label(o) if o is not None else 'none'}")

# --- 5. Mesh Calculator and time series export ------------------------------------------------------------------------
QgsProject.instance().addMapLayer(R)
grp = rdp.datasetGroupMetadata(0).name()
k = (10, 3)
d0, d1 = days[idx[k][0]], days[idx[k][-1]]
t0h = (d0 - T0).total_seconds() / 3600
t1h = (d1 - T0).total_seconds() / 3600
outnc = str(OUT / "rain_oct3.dat")
t = time.perf_counter()
calc = QgsMeshCalculator(f'sum_aggr("{grp}")', "ASCII_DAT", "rain_oct3", outnc, R.extent(), t0h, t1h, R)
res = calc.processCalculation()
print(f"Mesh Calculator sum_aggr over Oct III ({d0:%d}-{d1:%d %b}), time {t0h:.0f} to {t1h:.0f} h: result {res}, "
      f"{time.perf_counter() - t:.1f} s")
rdp2 = R.dataProvider()
print(f"  groups now: {[rdp2.datasetGroupMetadata(g).name() for g in range(rdp2.datasetGroupCount())]}")
g2 = rdp2.datasetGroupCount() - 1
want = D[keys.index(k)]
mx = 0.0
for rr in range(0, u.shape[1], 4):
    for cc in range(0, u.shape[2], 4):
        val = R.datasetValue(QgsMeshDatasetIndex(g2, 0), QgsPointXY(lon[cc], lat[rr]), 0.0).scalar()
        mx = max(mx, abs(val - want[rr, cc]))
print(f"  against numpy at 144 nodes: max |difference| {mx:.2e} mm; province mean of numpy Oct III {want[inside].mean():.1f} mm")

pl = QgsVectorLayer("Point?crs=EPSG:4326&field=kabupaten:string", "points", "memory")
from qgis.core import QgsFeature  # noqa: E402
feats = []
for name, p in pts:
    f = QgsFeature(pl.fields()); f["kabupaten"] = name; f.setGeometry(QgsGeometry.fromPointXY(p)); feats.append(f)
pl.dataProvider().addFeatures(feats)
alg = QgsApplication.processingRegistry().algorithmById("native:meshexporttimeseries")
print(f"{alg.displayName()}: " + "; ".join(f"{p.name()}='{p.description()}'" for p in alg.parameterDefinitions()))
csvp = str(OUT / "rain_points.csv")
t = time.perf_counter()
try:
    r = processing.run("native:meshexporttimeseries", {"INPUT": R, "DATASET_GROUPS": [0], "STARTING_TIME": {"type": "dataset-time-step", "value": [0, 0]},
                                                      "FINISHING_TIME": {"type": "dataset-time-step", "value": [0, len(days) - 1]},
                                                      "TIME_STEP": 0, "INPUT_POINTS": pl,
                                                      "COORDINATES_DIGITS": 3, "DATASET_DIGITS": 2, "OUTPUT": csvp})
    print(f"  export {time.perf_counter() - t:.1f} s -> {r}")
    with open(csvp, encoding="utf-8") as fh:
        rows = list(csv.reader(fh))
    print(f"  {len(rows) - 1} rows, header {rows[0]}; first {rows[1]}")
except Exception as e:
    print(f"  export failed: {e}")
