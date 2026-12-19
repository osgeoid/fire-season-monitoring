"""Check sample-data/kalteng_era5_*.nc against fresh reads from ARCO-ERA5 (not the build's cache).

  python-qgis.bat sample-data/check_era5.py

Picks 6 wind times and 2 rain days at random (fixed seed), reads them again from the store, and compares every cell.
Also opens both files as QGIS mesh layers and reports groups, times and the first and last time.
"""
import datetime as dt
import os
import random
from pathlib import Path

import numpy as np

os.environ["GS_NO_SIGN_REQUEST"] = "YES"
from osgeo import gdal  # noqa: E402
from qgis.core import QgsApplication, QgsMeshLayer  # noqa: E402

gdal.UseExceptions()
ROOT = Path(__file__).resolve().parent
STORE = "/vsigs/gcp-public-data-arco-era5/ar/full_37-1h-0p25deg-chunk-1.zarr-v3"
ROW0, ROW1, COL0, COL1 = 344, 389, 432, 477
EPOCH = dt.datetime(1900, 1, 1)
src = gdal.OpenEx(STORE, gdal.OF_MULTIDIM_RASTER).GetRootGroup()


def store(name, h):
    return src.OpenMDArray(name).ReadAsArray(array_start_idx=[h, ROW0, COL0], count=[1, ROW1 - ROW0, COL1 - COL0])[0]


def nc(path):
    g = gdal.OpenEx(str(path), gdal.OF_MULTIDIM_RASTER).GetRootGroup()
    return g, g.OpenMDArray("time").ReadAsArray().astype(int)


rnd = random.Random(2019)
w, wt = nc(ROOT / "kalteng_era5_wind_2019.nc")
lat, lon = w.OpenMDArray("latitude").ReadAsArray(), w.OpenMDArray("longitude").ReadAsArray()
assert np.allclose(lat, 90 - 0.25 * np.arange(ROW0, ROW1)) and np.allclose(lon, 0.25 * np.arange(COL0, COL1))
print(f"wind: {len(wt)} times, {EPOCH + dt.timedelta(hours=int(wt[0]))} to {EPOCH + dt.timedelta(hours=int(wt[-1]))}")
for k in sorted(rnd.sample(range(len(wt)), 6)):
    for var, name in (("u10", "10m_u_component_of_wind"), ("v10", "10m_v_component_of_wind")):
        a = w.OpenMDArray(var).ReadAsArray()[k]
        d = np.abs(a - store(name, int(wt[k]))).max()
        print(f"  {var} {EPOCH + dt.timedelta(hours=int(wt[k]))}: max difference {d:.2e} m/s")
r, rt = nc(ROOT / "kalteng_era5_rain_2019.nc")
print(f"rain: {len(rt)} days, {EPOCH + dt.timedelta(hours=int(rt[0]))} to {EPOCH + dt.timedelta(hours=int(rt[-1]))}")
for k in sorted(rnd.sample(range(len(rt)), 2)):
    day = sum(store("total_precipitation", int(rt[k]) + h) for h in range(1, 25)) * 1000.0
    a = r.OpenMDArray("tp").ReadAsArray()[k]
    print(f"  tp {EPOCH + dt.timedelta(hours=int(rt[k]))}: max difference {np.abs(a - np.maximum(day, 0)).max():.2e} mm,"
          f" box mean {a.mean():.2f} mm")
app = QgsApplication([], False)
app.initQgis()
for f in ("kalteng_era5_wind_2019.nc", "kalteng_era5_rain_2019.nc"):
    m = QgsMeshLayer(str(ROOT / f), f, "mdal")
    dp = m.dataProvider()
    md = dp.datasetGroupMetadata(0)
    rng = m.temporalProperties().timeExtent()
    print(f"{f}: valid {m.isValid()}, {m.crs().authid()}, group '{md.name()}' "
          f"{'vector' if md.isVector() else 'scalar'}, {dp.datasetCount(0)} times, "
          f"{rng.begin().toString('yyyy-MM-dd HH:mm')} to {rng.end().toString('yyyy-MM-dd HH:mm')}")
app.exitQgis()
