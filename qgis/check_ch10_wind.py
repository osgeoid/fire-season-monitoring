"""Chapter 10, sections 3 and 4, and Chapter 11, section 2: the wind of the mesh against the netCDF read with GDAL at
the times the chapters show, the direction over the province at 2019-09-14 06:00 UTC, and the magnitude that Export
time series values writes for the wind (the CSV of qgis/shots_ch10.py, SHOT_ONLY=crash).

The Identify Features values themselves are in figures/raw/ch10-checks.txt (qgis/shots_ch10.py).
Run with: python-qgis.bat -u qgis/check_ch10_wind.py
"""
import math
import os
import tempfile
from pathlib import Path

from osgeo import gdal
from qgis.core import QgsApplication, QgsCoordinateTransform, QgsMeshDatasetIndex, QgsMeshLayer, QgsPointXY

app = QgsApplication([], False)
app.initQgis()
ROOT = Path(__file__).resolve().parents[1]
WIND = ROOT / "sample-data" / "kalteng_era5_wind_2019.nc"
WORK = Path(os.environ.get("FIRE_WORK", Path(tempfile.gettempdir()) / "fire-season-monitoring"))

mesh = QgsMeshLayer(str(WIND), "wind", "mdal")
mesh.updateTriangularMesh(QgsCoordinateTransform())
uds, vds = gdal.Open(f'NETCDF:"{WIND.as_posix()}":u10'), gdal.Open(f'NETCDF:"{WIND.as_posix()}":v10')   # keep the datasets


def gdal_uv(t, lon, lat):
    col, row = int(round((lon - 108) / 0.25)), int(round((4 - lat) / 0.25))
    u = float(uds.GetRasterBand(t + 1).ReadAsArray(col, row, 1, 1)[0, 0])
    v = float(vds.GetRasterBand(t + 1).ReadAsArray(col, row, 1, 1)[0, 0])
    return u, v


for t in (0, 1, 300, 301, 302):
    m = mesh.datasetValue(QgsMeshDatasetIndex(0, t), QgsPointXY(114.0, -2.25))
    u, v = gdal_uv(t, 114.0, -2.25)
    print(f"node 114.00 E 2.25 S, time {t} ({uds.GetRasterBand(t + 1).GetMetadata().get('NETCDF_DIM_time')} h): mesh x {m.x():.4f} "
          f"y {m.y():.4f} magnitude {m.scalar():.4f}; GDAL u10 {u:.4f} v10 {v:.4f}")

print("toward (degrees clockwise from north) / speed m/s at 2019-09-14 06:00 UTC (time 301):")
for lat in (0.0, -1.0, -2.0, -2.25, -3.0):
    cells = []
    for lon in (111.5, 112.5, 113.5, 114.0, 114.5, 115.0):
        u, v = gdal_uv(301, lon, lat)
        cells.append(f"{lon:.1f} E: {math.degrees(math.atan2(u, v)) % 360:.0f}/{math.hypot(u, v):.1f}")
    print(f"  {lat:+.2f}: " + "; ".join(cells))

for t in (0, 1):
    m = mesh.datasetValue(QgsMeshDatasetIndex(0, t), QgsPointXY(111.652, -2.504))
    print(f"mesh at the Kotawaringin Barat point (111.652 E, 2.504 S), time {t}: x {m.x():.3f} y {m.y():.3f} magnitude {m.scalar():.3f}")
csv = WORK / "ch10" / "wind_points_gui.csv"
if csv.exists():
    print(f"{csv.name}, written by Export time series values in the QGIS window: {csv.read_text(encoding='utf-8').splitlines()[:3]}")

# the Mesh Calculator on the wind: is the result a vector group?
from qgis.core import QgsMeshCalculator  # noqa: E402
out = WORK / "ch10" / "wind_mean.dat"
out.parent.mkdir(parents=True, exist_ok=True)
calc = QgsMeshCalculator('average_aggr("10 metre wind")', "ASCII_DAT", "wind_mean", str(out), mesh.extent(),
                         1047480.0, 1051146.0, mesh)
res = calc.processCalculation()
gi = mesh.dataProvider().datasetGroupCount() - 1
meta = mesh.datasetGroupMetadata(QgsMeshDatasetIndex(gi))
print(f"Mesh Calculator average_aggr(\"10 metre wind\") over the season: result {res}; new group '{meta.name()}', "
      f"vector {meta.isVector()}, range {meta.minimum():.3f} to {meta.maximum():.3f}")
