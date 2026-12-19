"""Make the population and land cover rasters of sample-data/, on one grid over Kalimantan Tengah.

  python-qgis.bat sample-data/make_rasters.py <folder with the downloads>     (the Python of QGIS, for GDAL)

The downloads (2026-12-19, no account needed), under the names this script expects:
  idn_pop_2019_CN_100m_R2025A_v1.tif   WorldPop R2025A v1, Indonesia 2019, constrained, 100 m (3 arc seconds),
      people per cell, https://data.worldpop.org/GIS/Population/Global_2015_2030/R2025A/2019/IDN/v1/100m/constrained/
      idn_pop_2019_CN_100m_R2025A_v1.tif (167,352,291 bytes)
  ESA_WorldCover_10m_2020_v100_<tile>_Map.tif for the tiles S06E108, S06E111, S06E114, S03E108, S03E111, S03E114,
      N00E108, N00E111, N00E114: https://esa-worldcover.s3.eu-central-1.amazonaws.com/v100/2020/map/<name>
      (210,673,780 bytes in all)
2019 for the people, the year of the fire season; WorldCover 2020, the map nearest to it (the 2021 map is made with
another algorithm version, so the two are not mixed).

Box: 109.50 to 117.00 E, 5.00 S to 2.00 N: Kalimantan Tengah (110.73 to 115.85 E, 3.54 S to 0.79 N) and its
neighbours as far as the smoke chapter needs (Banjarmasin and the coast of Kalimantan Selatan are inside). Smaller
than the ERA5 and hotspot box (108 to 119 E, 7 S to 4 N), which would make the population file several times larger.

Results, EPSG:4326:
  kalteng_population_2019.tif  WorldPop cut to the box, values unchanged; its grid (3 arc seconds) is the grid of
                               the next file
  kalteng_landcover_2020.tif   ESA WorldCover 2020, the most common class of the 10 x 10 cells of 10 m (1/12,000
                               degree) inside each cell of the grid
Compressed with DEFLATE.
"""
import hashlib
import sys
from pathlib import Path

import numpy as np
from osgeo import gdal

gdal.UseExceptions()
HERE = Path(__file__).resolve().parent
BOX = [109.50, 2.00, 117.00, -5.00]                               # ulx, uly, lrx, lry
WC = ["S06E108", "S06E111", "S06E114", "S03E108", "S03E111", "S03E114", "N00E108", "N00E111", "N00E114"]


def report(path: Path) -> None:
    ds = gdal.Open(str(path)); b = ds.GetRasterBand(1); a = b.ReadAsArray().astype("float64"); nd = b.GetNoDataValue()
    v = a[a != nd] if nd is not None else a.ravel()
    gt = ds.GetGeoTransform()
    print(f"{path.name}: {ds.RasterXSize} x {ds.RasterYSize}, cell {gt[1]:.10f} deg, origin {gt[0]:.6f} {gt[3]:.6f}, "
          f"{gdal.GetDataTypeName(b.DataType)}, nodata {nd}, cells with data {v.size:,}, min {v.min():g}, "
          f"max {v.max():g}, sum {v.sum():,.1f}; {path.stat().st_size / 1e6:.2f} MB, "
          f"SHA-1 {hashlib.sha1(path.read_bytes()).hexdigest()}")


def main() -> None:
    src = Path(sys.argv[1])
    pop = HERE / "kalteng_population_2019.tif"
    gdal.Translate(str(pop), str(src / "idn_pop_2019_CN_100m_R2025A_v1.tif"), projWin=BOX,
                   creationOptions=["COMPRESS=DEFLATE", "PREDICTOR=3", "TILED=YES"])
    ref = gdal.Open(str(pop)); gt = ref.GetGeoTransform()
    bounds = [gt[0], gt[3] + gt[5] * ref.RasterYSize, gt[0] + gt[1] * ref.RasterXSize, gt[3]]
    grid = dict(outputBounds=bounds, width=ref.RasterXSize, height=ref.RasterYSize, dstSRS="EPSG:4326")
    tiles = [str(src / f"ESA_WorldCover_10m_2020_v100_{t}_Map.tif") for t in WC]
    gdal.Warp(str(HERE / "kalteng_landcover_2020.tif"), tiles, resampleAlg="mode", outputType=gdal.GDT_Byte,
              creationOptions=["COMPRESS=DEFLATE", "PREDICTOR=2", "TILED=YES"], multithread=True, **grid)
    for name in ("kalteng_population_2019.tif", "kalteng_landcover_2020.tif"):
        report(HERE / name)
    lc = gdal.Open(str(HERE / "kalteng_landcover_2020.tif")).ReadAsArray()
    classes, counts = np.unique(lc, return_counts=True)
    print("land cover classes (code: share of cells):", {int(c): f"{100 * n / lc.size:.1f}%" for c, n in zip(classes, counts)})


if __name__ == "__main__":
    main()
