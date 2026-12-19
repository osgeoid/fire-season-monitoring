"""Measure what Chapter 18 says about the season in review.

1. The burned mask of Chapter 9 (two Sentinel-2 tiles, 25 July and 23 October 2019, dNBR >= 0.27, sieved) inside the
   province: kept area, burned area, the share of the province.
2. The VIIRS detections between the two images inside the province, and how many fall on kept pixels of the tiles.
3. Detections per km2 burned: in the tiles (scars) and in the province (SiPongi).
4. Peat: the share of the kept area, of the burned area and of the detections that is on peat.
5. Detections per km2 burned for the six provinces with the most S-NPP detections in 2019 (ledger L23), against the
   SiPongi areas of `sipongi_luas_kebakaran.csv`.

Plain Python with PyQGIS: python-qgis.bat -u qgis/check_ch18.py. Needs FIRE_WORK with ch09/ (from check_ch09.py) and
ch13/ (from check_ch13.py).
"""
import csv
import os
import sys
import time
import tempfile
from pathlib import Path

import numpy as np
from osgeo import gdal, ogr, osr

gdal.UseExceptions()
HERE = Path(sys.argv[0]).resolve().parent
ROOT = HERE.parent
DATA = ROOT / "sample-data"
WORK = Path(os.environ.get("FIRE_WORK", Path(tempfile.gettempdir()) / "fire-season-monitoring"))
CH09 = WORK / "ch09"
CH13 = WORK / "ch13"
PIX_KM2 = 20 * 20 / 1e6

# --- 1. the burned mask inside the province ------------------------------------------------------------------------
ds = gdal.Open(str(CH09 / "burned_sieved.tif"))
gt, wkt = ds.GetGeoTransform(), ds.GetProjection()
W, H = ds.RasterXSize, ds.RasterYSize
b = ds.GetRasterBand(1).ReadAsArray()
mem = gdal.GetDriverByName("MEM")


def rasterize(src, layer, where=None):
    """A vector layer burned onto the grid of the burned mask, reprojected first."""
    v = gdal.VectorTranslate("/vsimem/v.gpkg", str(src), layerName="v", dstSRS=wkt, where=where,
                             layers=[layer])
    r = mem.Create("", W, H, 1, gdal.GDT_Byte)
    r.SetGeoTransform(gt)
    r.SetProjection(wkt)
    gdal.Rasterize(r, v, burnValues=[1], layers=["v"])
    a = r.GetRasterBand(1).ReadAsArray().astype(bool)
    v = None
    gdal.Unlink("/vsimem/v.gpkg")
    return a


prov = rasterize(DATA / "kalteng_boundaries.gpkg", "kabupaten")
kept = b != 255
burned = b == 1
print(f"grid {W} x {H}, 20 m; pixels in the province {prov.sum():,} ({prov.sum() * PIX_KM2:,.1f} km2)")
print(f"kept (not masked) {kept.sum() * PIX_KM2:,.1f} km2, of it in the province {(kept & prov).sum() * PIX_KM2:,.1f} km2")
print(f"burned (sieved) {burned.sum() * PIX_KM2:,.1f} km2, of it in the province {(burned & prov).sum() * PIX_KM2:,.1f} km2"
      f" ({(burned & prov).sum() / (kept & prov).sum():.1%} of the kept area in the province)")
PROV_KM2 = 153545.74  # Chapter 1, zone 49S (ledger L21)
print(f"kept area in the province as a share of the province (153,545.74 km2, L21): "
      f"{(kept & prov).sum() * PIX_KM2 / PROV_KM2:.1%}")

# --- 2. detections between the images ------------------------------------------------------------------------------
src = ogr.Open(str(CH13 / "detections_with_peat_province.gpkg"))
lyr = src.GetLayer(0)
to_grid_srs = osr.SpatialReference(wkt=wkt)
lyr.GetSpatialRef().SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
to_grid_srs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
to_grid = osr.CoordinateTransformation(lyr.GetSpatialRef(), to_grid_srs)
rows = []
for f in lyr:
    d = f.GetField("date_wib")
    g = f.GetGeometryRef()
    x, y, _ = to_grid.TransformPoint(g.GetX(), g.GetY())
    c, r = int((x - gt[0]) / gt[1]), int((y - gt[3]) / gt[5])
    inside = 0 <= c < W and 0 <= r < H
    rows.append((d, f.GetField("satellite"), f.GetField("peat_1"), b[r, c] if inside else 255))
print(f"detections of the season in the province (Chapter 13): {len(rows):,}")
between = [x for x in rows if "2019/07/25" <= x[0].replace("-", "/") <= "2019/10/22"]
on_kept = [x for x in between if x[3] != 255]
on_burn = [x for x in on_kept if x[3] == 1]
print(f"between the images (25 July to 22 October): {len(between):,}; on kept pixels {len(on_kept):,} "
      f"({len(on_kept) / len(between):.1%}); of those on burned (sieved) pixels {len(on_burn):,} "
      f"({len(on_burn) / len(on_kept):.1%})")
sats = {}
for x in between:
    sats.setdefault(x[1], [0, 0])
    sats[x[1]][0] += 1
    sats[x[1]][1] += x[3] != 255
print(f"  by satellite (between, on kept): {sats}")

# --- 3. detections per km2 burned -------------------------------------------------------------------------------
sip = {}
for row in csv.DictReader(open(DATA / "sipongi_luas_kebakaran.csv", encoding="utf-8"), delimiter=";"):
    if row["tahun"] == "2019" and row["luas_ha"]:
        sip[row["provinsi"]] = float(row["luas_ha"].replace(".", "").replace(",", "."))
burn_km2 = (burned & prov).sum() * PIX_KM2
kept_km2 = (kept & prov).sum() * PIX_KM2
kt = sip["Kalimantan Tengah"] / 100
print(f"SiPongi Kalimantan Tengah 2019: {kt:,.2f} km2 ({kt / PROV_KM2:.2%} of the province)")
print(f"in the tiles: {len(on_kept):,} detections on {burn_km2:,.1f} km2 burned: {len(on_kept) / burn_km2:.1f} per km2; "
      f"S-NPP only {sats['N'][1]:,}: {sats['N'][1] / burn_km2:.1f} per km2")
print(f"burned share of the kept area {burn_km2 / kept_km2:.2%}; if the rest of the province burned at that share: "
      f"{burn_km2 / kept_km2 * PROV_KM2:,.0f} km2")
print(f"if burned area followed the detections between the images: {burn_km2 / (len(on_kept) / len(between)):,.0f} km2")

# --- 4. peat --------------------------------------------------------------------------------------------------------
peat_ds = gdal.Warp("", str(DATA / "kalteng_peat_cifor.tif"), format="MEM", dstSRS=wkt, outputBounds=(
    gt[0], gt[3] + gt[5] * H, gt[0] + gt[1] * W, gt[3]), width=W, height=H, resampleAlg="near")
peat = peat_ds.GetRasterBand(1).ReadAsArray() == 1
print(f"peat (CIFOR, nearest to the 20 m grid): share of the kept area in the province "
      f"{(peat & kept & prov).sum() / (kept & prov).sum():.1%}; of the burned area {(peat & burned & prov).sum() / (burned & prov).sum():.1%} "
      f"({(peat & burned & prov).sum() * PIX_KM2:,.1f} km2)")
print(f"  share of the detections on kept pixels that are on peat (peat_1): "
      f"{sum(x[2] == 1 for x in on_kept) / len(on_kept):.1%}; of all detections between the images "
      f"{sum(x[2] == 1 for x in between) / len(between):.1%}; of the season {sum(x[2] == 1 for x in rows) / len(rows):.1%}")
print(f"  burned share of the kept area: on peat {(peat & burned & prov).sum() / (peat & kept & prov).sum():.1%}, off peat "
      f"{(~peat & burned & prov).sum() / (~peat & kept & prov).sum():.1%}")

# --- 5. six provinces ----------------------------------------------------------------------------------------------
L23 = {"Kalimantan Tengah": 91746, "Sumatera Selatan": 51595, "Kalimantan Barat": 43779, "Riau": 32359,
       "Jambi": 30731, "Nusa Tenggara Timur": 23516}
print("S-NPP detections 2019 (type 0, L23) per km2 burned (SiPongi 2019):")
for p, n in sorted(L23.items(), key=lambda kv: -kv[1] / sip[kv[0]]):
    print(f"  {p:20s} {n:7,d} detections, {sip[p]:11,.2f} ha = {sip[p] / 100:8,.2f} km2, {n / (sip[p] / 100):5.1f} per km2")
tot_n, tot_a = sum(L23.values()), sum(sip[p] for p in L23) / 100
print(f"  six together: {tot_n:,} on {tot_a:,.2f} km2, {tot_n / tot_a:.1f} per km2; Indonesia S-NPP 424,533 (L23) on "
      f"{sum(sip.values()) / 100:,.2f} km2: {424533 / (sum(sip.values()) / 100):.1f} per km2")

# --- 4b. detections per km2 burned, on and off peat ------------------------------------------------------------------
on_peat_burn = (peat & burned & prov).sum() * PIX_KM2
off_peat_burn = (~peat & burned & prov).sum() * PIX_KM2
n_on = sum(x[2] == 1 for x in on_kept)
print(f"detections on kept pixels per km2 burned: on peat {n_on:,} / {on_peat_burn:,.1f} = {n_on / on_peat_burn:.1f}; "
      f"off peat {len(on_kept) - n_on:,} / {off_peat_burn:,.1f} = {(len(on_kept) - n_on) / off_peat_burn:.1f}")

# --- 6. the same by the QGIS route: Zonal statistics and Sample raster values --------------------------------------
from qgis.core import (QgsApplication, QgsProcessingContext, QgsProcessingFeedback, QgsProject,  # noqa: E402
                       QgsProcessingUtils, QgsRasterLayer, QgsVectorLayer)
app = QgsApplication([], False)
app.initQgis()
sys.path.append(str(Path(QgsApplication.prefixPath()) / "python" / "plugins"))
from processing.core.Processing import Processing  # noqa: E402
import processing  # noqa: E402
Processing.initialize()
ctx = QgsProcessingContext()
ctx.setProject(QgsProject.instance())
fb = QgsProcessingFeedback()


def lay(out):
    """processing.run outside a model gives the layer itself for a temporary output."""
    return out if isinstance(out, QgsVectorLayer) else QgsProcessingUtils.mapLayerFromString(out, ctx)


kab = QgsVectorLayer(str(DATA / "kalteng_boundaries.gpkg") + "|layername=kabupaten", "kabupaten", "ogr")
burn_l = QgsRasterLayer(str(CH09 / "burned_sieved.tif"), "burned_sieved")
province = processing.run("native:dissolve", {"INPUT": kab, "OUTPUT": "TEMPORARY_OUTPUT"}, context=ctx, feedback=fb)["OUTPUT"]
t0 = time.perf_counter()
zs = processing.run("native:zonalstatisticsfb", {"INPUT": province, "INPUT_RASTER": burn_l, "RASTER_BAND": 1,
                                                 "COLUMN_PREFIX": "b_", "STATISTICS": [0, 1], "OUTPUT": "TEMPORARY_OUTPUT"},
                    context=ctx, feedback=fb)["OUTPUT"]
t_zs = time.perf_counter() - t0
f = next(lay(zs).getFeatures())
print(f"Zonal statistics of burned_sieved on the dissolved kabupaten ({t_zs:.1f} s): count {f['b_count']:,.0f} "
      f"({f['b_count'] * PIX_KM2:,.1f} km2 kept), sum {f['b_sum']:,.0f} ({f['b_sum'] * PIX_KM2:,.1f} km2 burned); "
      f"grid route {(kept & prov).sum():,} and {(burned & prov).sum():,}")
det_l = QgsVectorLayer(str(CH13 / "detections_with_peat_province.gpkg"), "det", "ogr")
win = processing.run("native:extractbyexpression", {"INPUT": det_l, "EXPRESSION":
                     "\"date_wib\" >= to_date('2019-07-25') AND \"date_wib\" <= to_date('2019-10-22')",
                     "OUTPUT": "TEMPORARY_OUTPUT"}, context=ctx, feedback=fb)["OUTPUT"]
t0 = time.perf_counter()
smp = processing.run("native:rastersampling", {"INPUT": win, "RASTERCOPY": burn_l, "COLUMN_PREFIX": "burned_",
                                               "OUTPUT": "TEMPORARY_OUTPUT"}, context=ctx, feedback=fb)["OUTPUT"]
t_smp = time.perf_counter() - t0
vals = {}
for g in lay(smp).getFeatures():
    v = g["burned_1"]
    vals[v] = vals.get(v, 0) + 1
print(f"Sample raster values ({t_smp:.1f} s) of burned_sieved at the {sum(vals.values()):,} detections between the images: {vals}; "
      f"grid route: kept {len(on_kept):,}, burned {len(on_burn):,}")
