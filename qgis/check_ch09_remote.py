"""Measure the streaming route of Chapter 9: Build virtual raster over the two remote band files of one date, how
long it takes, and how much a window read through it downloads.

Needs the internet. Writes FIRE_WORK/ch09/B12_post_remote.vrt.
Run with: python-qgis.bat -u qgis/check_ch09_remote.py
"""
import os
import json, sys, time
from pathlib import Path
from osgeo import gdal
from qgis.core import QgsApplication, QgsRasterLayer
app = QgsApplication([], False); app.initQgis()
sys.path.append(str(Path(QgsApplication.prefixPath()) / "python" / "plugins"))
from processing.core.Processing import Processing
import processing
Processing.initialize()
gdal.SetConfigOption("CPL_VSIL_NETWORK_STATS_ENABLED", "YES")
base = "https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/49/M/{t}/2019/10/S2A_49M{t}_20191023_1_L2A/B12.tif"
lays = [QgsRasterLayer("/vsicurl/" + base.format(t=t), t) for t in ("HS", "HT")]
print("valid", [l.isValid() for l in lays])
gdal.NetworkStatsReset()
t0 = time.perf_counter()
out = str(Path(os.environ["FIRE_WORK"]) / "ch09" / "B12_post_remote.vrt")
processing.run("gdal:buildvirtualraster", {"INPUT": lays, "RESOLUTION": 0, "SEPARATE": False, "PROJ_DIFFERENCE": False,
                                           "SRC_NODATA": "0", "OUTPUT": out})
st = json.loads(gdal.NetworkStatsGetAsSerializedJSON())
print(f"build: {time.perf_counter() - t0:.1f} s")
ds = gdal.Open(out)
print("vrt", ds.RasterXSize, ds.RasterYSize, ds.RasterCount, Path(out).read_text().count("/vsicurl/"), "remote sources")
gdal.NetworkStatsReset()
b = ds.GetRasterBand(1)
a = b.ReadAsArray(1000, 5000, 512, 512)
st = json.loads(gdal.NetworkStatsGetAsSerializedJSON())
print("a 512 x 512 window through the VRT: downloaded", st.get("methods", {}).get("GET", {}).get("downloaded_bytes"), "bytes; median DN", int(sorted(a.ravel())[a.size // 2]))
